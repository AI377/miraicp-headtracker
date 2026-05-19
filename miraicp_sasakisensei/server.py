import asyncio
import json
import threading
import time
import traceback
import numpy as np
import websockets
import cv2
import mediapipe as mp

PORT = 8765
SMOOTH_ALPHA = 0.30
MIN_MOVE_RAD = 0.003

# ── 入力バックエンド：evdev(uinput) 優先、なければ pyautogui ──
try:
    from evdev import UInput, ecodes as ec
    _vmouse = UInput({
        ec.EV_KEY: [ec.BTN_LEFT, ec.BTN_RIGHT, ec.BTN_MIDDLE],
        ec.EV_REL: [ec.REL_X, ec.REL_Y, ec.REL_WHEEL, ec.REL_HWHEEL],
    }, name='miraicp-vmouse')
    _USE_EVDEV = True
    print("[入力] evdev仮想マウス作成成功（Wayland対応）")
except Exception as _evdev_err:
    _USE_EVDEV = False
    print(f"[入力] evdev失敗({_evdev_err})、pyautoguiを使用")
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE    = 0


def _calc_angle(landmarks):
    """head_angle.js と同じロジックで yaw / pitch を計算"""
    def lm(idx):
        p = landmarks[idx]
        return np.array([p.x, p.y, p.z], dtype=np.float64)

    nose      = lm(1)
    chin      = lm(152)
    left_ear  = lm(234)
    right_ear = lm(454)

    ear_vec = right_ear - left_ear
    n = float(np.linalg.norm(ear_vec))
    if n > 1e-9:
        cos_v = float(np.clip(np.dot(ear_vec / n, [1.0, 0.0, 0.0]), -1.0, 1.0))
        yaw   = float(1 if ear_vec[2] <= 0 else -1) * float(np.arccos(cos_v))
    else:
        yaw = 0.0

    face_vec = chin - nose
    n2 = float(np.linalg.norm(face_vec))
    if n2 > 1e-9:
        cos_v = float(np.clip(np.dot(face_vec / n2, [0.0, 1.0, 0.0]), -1.0, 1.0))
        pitch  = float(1 if face_vec[2] >= 0 else -1) * float(np.arccos(cos_v))
    else:
        pitch = 0.0

    return float(yaw), float(pitch)


_EAR_CLOSED     = 0.15
_EAR_OPEN       = 0.20
_CLICK_DEBOUNCE = 1.5
_HEAD_THRESH    = 0.15


def _calc_ear(landmarks, p1i, p2i, p3i, p4i, p5i, p6i) -> float:
    def lm(i):
        p = landmarks[i]
        return np.array([p.x, p.y, p.z], dtype=np.float64)
    v1 = np.linalg.norm(lm(p2i) - lm(p6i))
    v2 = np.linalg.norm(lm(p3i) - lm(p5i))
    h  = np.linalg.norm(lm(p1i) - lm(p4i))
    return float((v1 + v2) / (2 * h)) if h > 1e-9 else 0.0


def _calc_both_ear(landmarks):
    right = _calc_ear(landmarks, 33,  160, 158, 133, 153, 144)
    left  = _calc_ear(landmarks, 362, 385, 387, 263, 373, 380)
    return left, right


def _do_move_rel(px: int, py: int):
    try:
        if _USE_EVDEV:
            if px != 0:
                _vmouse.write(ec.EV_REL, ec.REL_X, px)
            if py != 0:
                _vmouse.write(ec.EV_REL, ec.REL_Y, py)
            _vmouse.syn()
        else:
            pyautogui.moveRel(px, py, duration=0)
    except Exception as e:
        print(f"[入力] moveRel エラー: {e}")


def _do_scroll(direction: str, amount: int):
    clicks = max(1, amount // 20)
    try:
        if _USE_EVDEV:
            if   direction == "up":    _vmouse.write(ec.EV_REL, ec.REL_WHEEL,  clicks)
            elif direction == "down":  _vmouse.write(ec.EV_REL, ec.REL_WHEEL, -clicks)
            elif direction == "left":  _vmouse.write(ec.EV_REL, ec.REL_HWHEEL, -clicks)
            elif direction == "right": _vmouse.write(ec.EV_REL, ec.REL_HWHEEL,  clicks)
            _vmouse.syn()
        else:
            if   direction == "up":    pyautogui.scroll(amount)
            elif direction == "down":  pyautogui.scroll(-amount)
            elif direction == "left":  pyautogui.hscroll(-amount)
            elif direction == "right": pyautogui.hscroll(amount)
    except Exception:
        pass


def _do_double_click():
    try:
        if _USE_EVDEV:
            for _ in range(2):
                _vmouse.write(ec.EV_KEY, ec.BTN_LEFT, 1)
                _vmouse.syn()
                _vmouse.write(ec.EV_KEY, ec.BTN_LEFT, 0)
                _vmouse.syn()
                time.sleep(0.05)
        else:
            pyautogui.doubleClick()
    except Exception as e:
        print(f"[入力] doubleClick エラー: {e}")


class _MJPEGCap:
    """cv2.VideoCapture の代替。HTTP MJPEGストリームを直接読む。"""
    def __init__(self, url: str, timeout: int = 5):
        import urllib.request
        self._buf = b''
        self._req = None
        self._ok  = False
        try:
            self._req = urllib.request.urlopen(url, timeout=timeout)
            self._ok  = True
        except Exception as e:
            print(f"[MJPEG] 接続失敗: {e}")

    def isOpened(self) -> bool:
        return self._ok

    def read(self):
        if not self._ok:
            return False, None
        try:
            while True:
                chunk = self._req.read(4096)
                if not chunk:
                    self._ok = False
                    return False, None
                self._buf += chunk
                s = self._buf.find(b'\xff\xd8')
                e = self._buf.find(b'\xff\xd9', max(s, 0))
                if s >= 0 and e > s:
                    jpeg = self._buf[s:e + 2]
                    self._buf = self._buf[e + 2:]
                    arr   = np.frombuffer(jpeg, dtype=np.uint8)
                    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    if frame is not None:
                        return True, frame
        except Exception as e:
            print(f"[MJPEG] 読み取りエラー: {e}")
            self._ok = False
            return False, None

    def release(self):
        self._ok = False
        if self._req:
            try:
                self._req.close()
            except Exception:
                pass


class HeadTracker:
    def __init__(self):
        self._thread = None
        self._stop   = threading.Event()
        self.sens_x        = 300.0 * 7
        self.sens_y        = 300.0 * 7
        self.scroll_thresh = 1.5
        self.gesture_type      = None
        self.gesture_avg_yaw   = 0.0
        self.gesture_avg_pitch = 0.0
        self._last_click       = 0.0
        self._ws   = None
        self._loop = None

    def start(self, sens_x: float, sens_y: float, scroll_thresh: float,
              gesture_type, gesture_avg_yaw, gesture_avg_pitch, ws, loop):
        if self._thread and self._thread.is_alive():
            self._stop.set()
            self._thread.join(timeout=3)

        self.sens_x            = float(sens_x)
        self.sens_y            = float(sens_y)
        self.scroll_thresh     = min(float(scroll_thresh), 1.0)
        self.gesture_type      = gesture_type
        self.gesture_avg_yaw   = float(gesture_avg_yaw)   if gesture_avg_yaw   is not None else 0.0
        self.gesture_avg_pitch = float(gesture_avg_pitch) if gesture_avg_pitch is not None else 0.0
        self._last_click       = 0.0
        self._ws               = ws
        self._loop             = loop

        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="HeadTracker")
        self._thread.start()
        print(f"[追跡] 開始  sens_x={sens_x:.0f}  sens_y={sens_y:.0f}  "
              f"scroll_thresh={scroll_thresh:.2f}  gesture={gesture_type}")

    def stop(self):
        self._stop.set()
        print("[追跡] 停止要求")

    def _notify(self, detected: bool):
        if self._ws is None or self._loop is None:
            return
        try:
            msg = json.dumps({"type": "face_status", "detected": detected})
            asyncio.run_coroutine_threadsafe(self._ws.send(msg), self._loop)
        except Exception:
            pass

    def _run(self):
        # ── カメラ起動（カスタムMJPEGリーダーで直接接続） ──
        cap = None
        for attempt in range(1, 4):
            cap = _MJPEGCap('http://localhost:8081/video', timeout=5)
            if cap.isOpened():
                print(f"[追跡] カメラ接続成功: MJPEG (試行 {attempt})")
                break
            print(f"[追跡] カメラ接続失敗: MJPEG (試行 {attempt}/3)")
            cap.release()
            time.sleep(1.0)

        if cap is None or not cap.isOpened():
            print("[追跡] エラー: カメラを開けませんでした。追跡を中止します。")
            return

        # ── MediaPipe FaceMesh 初期化 ────────────────────────────
        try:
            fm = mp.solutions.face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
        except Exception as e:
            print(f"[追跡] MediaPipe初期化エラー: {e}")
            traceback.print_exc()
            cap.release()
            return
        print("[追跡] MediaPipe FaceMesh 初期化完了")

        smooth_yaw = smooth_pitch = None
        prev_yaw = prev_pitch = None
        prev_time = None
        last_face_detected = None
        move_count = 0
        wink_state = "open"   # "open" | "closing"

        while not self._stop.is_set():
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.01)
                continue

            # フレーム処理全体を try-except で保護（例外でスレッドが死なないように）
            try:
                now = time.perf_counter()
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = fm.process(rgb)

                face_detected = bool(
                    res.multi_face_landmarks and len(res.multi_face_landmarks) > 0
                )

                if face_detected != last_face_detected:
                    last_face_detected = face_detected
                    self._notify(face_detected)
                    print(f"[追跡] 顔{'検出' if face_detected else '未検出'}")

                if face_detected:
                    lms = res.multi_face_landmarks[0].landmark
                    raw_yaw, raw_pitch = _calc_angle(lms)

                    # EMA スムージング
                    if smooth_yaw is None:
                        smooth_yaw, smooth_pitch = raw_yaw, raw_pitch
                    else:
                        smooth_yaw   = SMOOTH_ALPHA * raw_yaw   + (1 - SMOOTH_ALPHA) * smooth_yaw
                        smooth_pitch = SMOOTH_ALPHA * raw_pitch + (1 - SMOOTH_ALPHA) * smooth_pitch

                    if prev_yaw is not None and prev_time is not None:
                        dt = now - prev_time
                        if dt > 1e-6:
                            dx = smooth_yaw   - prev_yaw
                            dy = smooth_pitch - prev_pitch
                            speed_total = (((dx / dt) ** 2) + ((dy / dt) ** 2)) ** 0.5

                            if speed_total > self.scroll_thresh:
                                sy = dx / dt
                                sp = dy / dt
                                direction = (
                                    ("left" if sy > 0 else "right")
                                    if abs(sy) >= abs(sp)
                                    else ("up" if sp > 0 else "down")
                                )
                                amount = int(min(max(speed_total / self.scroll_thresh * 60, 20), 200))
                                _do_scroll(direction, amount)

                            elif abs(dx) > MIN_MOVE_RAD or abs(dy) > MIN_MOVE_RAD:
                                px = int(round(dx * self.sens_x))
                                py = int(round(dy * self.sens_y))
                                if px != 0 or py != 0:
                                    _do_move_rel(px, py)
                                    move_count += 1
                                    if move_count % 60 == 1:
                                        print(f"[追跡] moveRel  px={px:+d} py={py:+d}  "
                                              f"speed={speed_total:.3f}  thresh={self.scroll_thresh:.2f}")

                    # ── ジェスチャー検出 → ダブルクリック ─────────
                    if self.gesture_type:
                        try:
                            if self.gesture_type in ("wink_left", "wink_right"):
                                l_ear, r_ear = _calc_both_ear(lms)
                                target = r_ear if self.gesture_type == "wink_right" else l_ear
                                other  = l_ear if self.gesture_type == "wink_right" else r_ear
                                if wink_state == "open":
                                    if target < _EAR_CLOSED and other > _EAR_OPEN:
                                        wink_state = "closing"
                                elif wink_state == "closing":
                                    if other < _EAR_CLOSED:
                                        wink_state = "open"   # 両目つぶり→リセット
                                    elif target > _EAR_OPEN:
                                        wink_state = "open"
                                        if (now - self._last_click) > _CLICK_DEBOUNCE:
                                            self._last_click = now
                                            _do_double_click()
                                            print("[追跡] ダブルクリック（wink）")
                            elif self.gesture_type == "head":
                                if (now - self._last_click) > _CLICK_DEBOUNCE:
                                    diff = ((smooth_yaw - self.gesture_avg_yaw) ** 2 +
                                            (smooth_pitch - self.gesture_avg_pitch) ** 2) ** 0.5
                                    if diff < _HEAD_THRESH:
                                        self._last_click = now
                                        _do_double_click()
                                        print("[追跡] ダブルクリック（head）")
                        except Exception as e:
                            print(f"[追跡] ジェスチャー検出エラー: {e}")
                            traceback.print_exc()

                    prev_yaw, prev_pitch = smooth_yaw, smooth_pitch
                    prev_time = now

                else:
                    smooth_yaw = smooth_pitch = None
                    prev_yaw = prev_pitch = None
                    prev_time = None
                    wink_state = "open"

            except Exception as e:
                # ループを止めず、エラーだけ表示して次フレームへ
                print(f"[追跡] フレーム処理エラー: {e}")
                traceback.print_exc()

        cap.release()
        fm.close()
        print("[追跡] カメラ停止・スレッド終了")


_tracker = HeadTracker()


async def handle(websocket):
    print(f"[接続] クライアント: {websocket.remote_address}")
    loop = asyncio.get_running_loop()
    try:
        async for message in websocket:
            try:
                data     = json.loads(message)
                msg_type = data.get("type")

                if msg_type == "calibrate":
                    sx = float(data.get("sensitivity_x",    _tracker.sens_x))
                    sy = float(data.get("sensitivity_y",    _tracker.sens_y))
                    st = float(data.get("scroll_threshold", _tracker.scroll_thresh))
                    gt  = data.get("gesture_type")
                    gay = data.get("gesture_avg_yaw")
                    gap = data.get("gesture_avg_pitch")
                    _tracker.start(sx, sy, st, gt, gay, gap, websocket, loop)

                elif msg_type == "stop":
                    _tracker.stop()
                    break

            except json.JSONDecodeError:
                print(f"[エラー] JSON解析失敗: {message}")

    except websockets.exceptions.ConnectionClosedOK:
        print("[切断] 正常切断")
    except websockets.exceptions.ConnectionClosedError as e:
        print(f"[切断] 異常切断: {e}")
    finally:
        _tracker.stop()


async def main():
    print(f"[起動] WebSocketサーバー  ポート: {PORT}")
    async with websockets.serve(handle, "0.0.0.0", PORT):
        print(f"[起動] 待機中  ws://0.0.0.0:{PORT}")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
