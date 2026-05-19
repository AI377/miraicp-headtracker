/**
 * head_angle.js
 * MediaPipe.js FaceMeshのランドマーク座標から
 * 頭の向き（pitch・yaw）・角速度・dx/dyを計算するグローバル関数群。
 *
 * 読み込み方法（全HTMLから共通）：
 *   <script src="../head_angle.js"></script>
 *
 * 使用するランドマーク番号：
 *   鼻先=1, 顎先=152, 左目尻=263, 右目尻=33, 左耳方向=234, 右耳方向=454
 */

"use strict";

// ─────────────────────────────────────────────
// 内部ユーティリティ（グローバル非公開）
// ─────────────────────────────────────────────

/**
 * ランドマーク配列から指定番号の座標を {x, y, z} で返す。
 * @param {Array} landmarks - FaceMeshのランドマーク配列
 * @param {number} idx      - ランドマーク番号
 * @returns {{x: number, y: number, z: number}}
 */
function _ha_lm(landmarks, idx) {
  const p = landmarks[idx];
  return { x: p.x, y: p.y, z: p.z || 0 };
}

/**
 * 2点間のベクトルを返す（to - from）。
 */
function _ha_vec(from, to) {
  return { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z };
}

/**
 * ベクトルのノルム（長さ）を返す。
 */
function _ha_norm(v) {
  return Math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
}

/**
 * 2つのベクトルの内積を返す。
 */
function _ha_dot(a, b) {
  return a.x * b.x + a.y * b.y + a.z * b.z;
}

/**
 * ベクトルを正規化して返す。ゼロベクトルの場合は {x:0,y:0,z:0} を返す。
 */
function _ha_normalize(v) {
  const n = _ha_norm(v);
  if (n === 0) return { x: 0, y: 0, z: 0 };
  return { x: v.x / n, y: v.y / n, z: v.z / n };
}

/**
 * 内積からアークコサインで角度（ラジアン）を返す。
 * clampで[-1, 1]に収めてacosのNaN対策をする。
 */
function _ha_angleBetween(a, b) {
  const cosTheta = Math.min(1, Math.max(-1, _ha_dot(_ha_normalize(a), _ha_normalize(b))));
  return Math.acos(cosTheta);
}

// ─────────────────────────────────────────────
// グローバル公開関数
// ─────────────────────────────────────────────

/**
 * ha_calcAngle
 * ランドマーク座標からpitch・yawをベクトル内積で算出して返す。
 *
 * yaw（左右）：左右耳方向ランドマーク間ベクトルのx成分の符号付き角度
 * pitch（上下）：鼻先→顎先ベクトルのy成分の符号付き角度
 *
 * @param {Array} landmarks - FaceMeshのlandmarks配列（468点）
 * @returns {{ yaw: number, pitch: number }}
 *          yaw   : 右向き=正、左向き=負（ラジアン）
 *          pitch : 下向き=正、上向き=負（ラジアン）
 */
function ha_calcAngle(landmarks) {
  // ランドマーク取得
  const nose     = _ha_lm(landmarks, 1);
  const chin     = _ha_lm(landmarks, 152);
  const leftEar  = _ha_lm(landmarks, 234);
  const rightEar = _ha_lm(landmarks, 454);

  // ── yaw（左右）────────────────────────────
  // 左耳→右耳ベクトルのx成分で左右の傾きを判定する。
  // 正面向き時は左右対称なのでx成分≒0になる。
  const earVec = _ha_vec(leftEar, rightEar);
  // 正面基準ベクトル（x方向）との内積で角度を算出し、
  // earVec.z の符号で左右を判定する（奥行き方向の成分）。
  const refX = { x: 1, y: 0, z: 0 };
  const yawAngle = _ha_angleBetween(earVec, refX);
  // 正面より右を向くと rightEar.z < leftEar.z（zが縮む）→ earVec.z < 0
  const yawSign = earVec.z <= 0 ? 1 : -1;
  const yaw = yawSign * yawAngle;

  // ── pitch（上下）──────────────────────────
  // 鼻先→顎先ベクトルのy成分で上下の傾きを判定する。
  // 正面向き時は鼻→顎が真下方向（y増加方向）になる。
  const faceVec = _ha_vec(nose, chin);
  const refY = { x: 0, y: 1, z: 0 };
  const pitchAngle = _ha_angleBetween(faceVec, refY);
  // 上を向くとfaceVec.zが負になる（顔が上を向く＝顎が奥へ引っ込む）
  const pitchSign = faceVec.z >= 0 ? 1 : -1;
  const pitch = pitchSign * pitchAngle;

  return { yaw, pitch };
}

/**
 * ha_calcSpeed
 * 前フレームとの角度差分から角速度を算出して返す。
 *
 * @param {{ yaw: number, pitch: number }} prevAngle - 前フレームの角度
 * @param {{ yaw: number, pitch: number }} currAngle - 現フレームの角度
 * @param {number} deltaTime - フレーム間の経過時間（秒）
 * @returns {{ speedYaw: number, speedPitch: number, speedTotal: number }}
 *          speedYaw   : yaw方向の角速度（rad/s）
 *          speedPitch : pitch方向の角速度（rad/s）
 *          speedTotal : 合成角速度（rad/s）
 */
function ha_calcSpeed(prevAngle, currAngle, deltaTime) {
  if (deltaTime <= 0) {
    return { speedYaw: 0, speedPitch: 0, speedTotal: 0 };
  }

  const dYaw   = currAngle.yaw   - prevAngle.yaw;
  const dPitch = currAngle.pitch - prevAngle.pitch;

  const speedYaw   = dYaw   / deltaTime;
  const speedPitch = dPitch / deltaTime;
  const speedTotal = Math.sqrt(speedYaw * speedYaw + speedPitch * speedPitch);

  return { speedYaw, speedPitch, speedTotal };
}

/**
 * ha_calcDxDy
 * 前フレームとの角度差分からカーソル移動用のdx・dyを返す。
 * server.pyへ送るJSONの dx・dy フィールドに使用する。
 *
 * @param {{ yaw: number, pitch: number }} prevAngle - 前フレームの角度
 * @param {{ yaw: number, pitch: number }} currAngle - 現フレームの角度
 * @returns {{ dx: number, dy: number }}
 *          dx : 右方向が正（yaw差分）
 *          dy : 下方向が正（pitch差分）
 */
function ha_calcDxDy(prevAngle, currAngle) {
  const dx = currAngle.yaw   - prevAngle.yaw;
  const dy = currAngle.pitch - prevAngle.pitch;
  return { dx, dy };
}

/**
 * ha_calcEAR
 * 両目のEye Aspect Ratio（EAR）を計算して返す。
 * EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
 * 目が開いている: ~0.25、閉じている: ~0.10以下
 *
 * 使用ランドマーク番号:
 *   右目: 外角=33, 上蓋外=160, 上蓋内=158, 内角=133, 下蓋内=153, 下蓋外=144
 *   左目: 外角=362, 上蓋外=385, 上蓋内=387, 内角=263, 下蓋内=373, 下蓋外=380
 *
 * @param {Array} landmarks - FaceMeshのlandmarks配列（468点）
 * @returns {{ leftEAR: number, rightEAR: number }}
 */
function ha_calcEAR(landmarks) {
  function _ear(p1Idx, p2Idx, p3Idx, p4Idx, p5Idx, p6Idx) {
    const p1 = _ha_lm(landmarks, p1Idx);
    const p2 = _ha_lm(landmarks, p2Idx);
    const p3 = _ha_lm(landmarks, p3Idx);
    const p4 = _ha_lm(landmarks, p4Idx);
    const p5 = _ha_lm(landmarks, p5Idx);
    const p6 = _ha_lm(landmarks, p6Idx);
    const vertical1 = _ha_norm(_ha_vec(p2, p6));
    const vertical2 = _ha_norm(_ha_vec(p3, p5));
    const horizontal = _ha_norm(_ha_vec(p1, p4));
    return horizontal === 0 ? 0 : (vertical1 + vertical2) / (2 * horizontal);
  }

  const rightEAR = _ear(33, 160, 158, 133, 153, 144);
  const leftEAR  = _ear(362, 385, 387, 263, 373, 380);

  return { leftEAR, rightEAR };
}
