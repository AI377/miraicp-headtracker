/**
 * gesture_model.js
 * ジェスチャーの登録・読み込み・判定・削除を行うグローバル関数群。
 *
 * 読み込み方法（全HTMLから共通）：
 *   <script src="../gesture_model.js"></script>
 *
 * 依存：head_angle.js（ha_calcAngle を使用）
 */

"use strict";

// LocalStorageのキー
const _GM_STORAGE_KEY = "miraicp_gesture";

// 判定時の一致閾値（ラジアン）
// この値より差分が小さければ「一致」と判定する
const _GM_MATCH_THRESHOLD = 0.15;

// ─────────────────────────────────────────────
// 内部ユーティリティ（グローバル非公開）
// ─────────────────────────────────────────────

/**
 * ランドマーク配列からangle({ yaw, pitch })を返す。
 * head_angle.jsのha_calcAngleに委譲する。
 */
function _gm_toAngle(landmarks) {
  return ha_calcAngle(landmarks);
}

/**
 * angle配列（{ yaw, pitch }[]）の平均を返す。
 */
function _gm_averageAngles(angles) {
  const len = angles.length;
  if (len === 0) return { yaw: 0, pitch: 0 };
  const sum = angles.reduce(
    (acc, a) => ({ yaw: acc.yaw + a.yaw, pitch: acc.pitch + a.pitch }),
    { yaw: 0, pitch: 0 }
  );
  return { yaw: sum.yaw / len, pitch: sum.pitch / len };
}

/**
 * 2つのangleの差分（ユークリッド距離）を返す。
 */
function _gm_angleDiff(a, b) {
  const dYaw   = a.yaw   - b.yaw;
  const dPitch = a.pitch - b.pitch;
  return Math.sqrt(dYaw * dYaw + dPitch * dPitch);
}

// ─────────────────────────────────────────────
// グローバル公開関数
// ─────────────────────────────────────────────

/**
 * gm_register
 * 5回分のランドマーク変化パターンの平均を算出し、LocalStorageに保存する。
 *
 * @param {Array[]} patterns - 5回分のランドマーク配列の配列
 *                             例: [ landmarks1, landmarks2, ..., landmarks5 ]
 * @returns {boolean} 保存成功でtrue、失敗でfalse
 */
/**
 * gm_register
 * ジェスチャーをLocalStorageに保存する。
 *
 * @param {Array[]} patterns - ランドマーク配列の配列（type="head"のとき使用、他は空配列でよい）
 * @param {string}  type     - "head" | "wink_left" | "wink_right"（省略時は"head"）
 * @returns {boolean} 保存成功でtrue
 */
function gm_register(patterns, type = "head") {
  try {
    let data;

    if (type === "wink_left" || type === "wink_right") {
      data = { type, registeredAt: new Date().toISOString() };
    } else {
      if (!patterns || patterns.length === 0) {
        console.warn("[gesture_model] パターンが空です");
        return false;
      }
      const angles   = patterns.map((lm) => _gm_toAngle(lm));
      const avgAngle = _gm_averageAngles(angles);
      data = { type: "head", avgAngle, registeredAt: new Date().toISOString(), sampleCount: patterns.length };
    }

    localStorage.setItem(_GM_STORAGE_KEY, JSON.stringify(data));
    console.log("[gesture_model] ジェスチャー登録完了:", data);
    return true;
  } catch (e) {
    console.error("[gesture_model] 登録失敗:", e);
    return false;
  }
}

/**
 * gm_load
 * LocalStorageからジェスチャーデータを読み込んで返す。
 * データがない場合はnullを返す。
 *
 * @returns {{ avgAngle: { yaw: number, pitch: number }, registeredAt: string, sampleCount: number } | null}
 */
function gm_load() {
  try {
    const raw = localStorage.getItem(_GM_STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch (e) {
    console.error("[gesture_model] 読み込み失敗:", e);
    return null;
  }
}

/**
 * gm_detect
 * 現在のランドマークが登録済みジェスチャーと一致するか判定する。
 * 登録データがない場合はfalseを返す。
 *
 * @param {Array} landmarks - FaceMeshの現フレームのランドマーク配列（468点）
 * @returns {boolean} 一致した場合true
 */
function gm_detect(landmarks) {
  const saved = gm_load();
  if (!saved) {
    console.warn("[gesture_model] 登録済みジェスチャーがありません");
    return false;
  }

  try {
    if (saved.type === "wink_left" || saved.type === "wink_right") {
      const side = saved.type === "wink_left" ? "left" : "right";
      return gm_detectWink(landmarks) === side;
    }
    const currAngle = _gm_toAngle(landmarks);
    const diff = _gm_angleDiff(currAngle, saved.avgAngle);
    return diff < _GM_MATCH_THRESHOLD;
  } catch (e) {
    console.error("[gesture_model] 判定失敗:", e);
    return false;
  }
}

/**
 * gm_detectWink
 * 現在のランドマークからウインクしている目を判定する。
 * 対象の目のEARが閾値を下回り、反対目が開いている場合のみ検出。
 *
 * @param {Array} landmarks - FaceMeshのlandmarks配列（468点）
 * @returns {"left" | "right" | null} ウインクしている目、検出なしはnull
 */
function gm_detectWink(landmarks) {
  const CLOSED = 0.15;
  const OPEN   = 0.20;
  try {
    const { leftEAR, rightEAR } = ha_calcEAR(landmarks);
    if (leftEAR  < CLOSED && rightEAR > OPEN) return "left";
    if (rightEAR < CLOSED && leftEAR  > OPEN) return "right";
    return null;
  } catch (e) {
    console.error("[gesture_model] ウインク判定失敗:", e);
    return null;
  }
}

/**
 * gm_clear
 * LocalStorageのジェスチャーデータを削除する。
 * 設定画面の「ジェスチャーを消去」ボタンから呼び出す。
 */
function gm_clear() {
  localStorage.removeItem(_GM_STORAGE_KEY);
  console.log("[gesture_model] ジェスチャーデータを削除しました");
}
