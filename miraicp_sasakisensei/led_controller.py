#!/usr/bin/env python3
"""
RGB LED カメラ状態インジケーター
  緑: カメラ起動・接続中
  青: 顔を認識中
  赤: 顔が検出されていない
"""
import time
import urllib.request
import numpy as np
import cv2
import mediapipe as mp
from gpiozero import RGBLED

MJPEG_URL   = "http://localhost:8081/video"
RETRY_WAIT  = 3.0   # カメラ再接続待機（秒）

RED   = (1, 0, 0)
GREEN = (0, 1, 0)
BLUE  = (0.2, 0.1, 1)

led = RGBLED(red=17, green=18, blue=27)


def _set(color, label):
    led.color = color
    print(f"[LED] {label}")


class _MJPEGCap:
    def __init__(self, url, timeout=5):
        self._buf = b""
        self._req = None
        self._ok  = False
        try:
            self._req = urllib.request.urlopen(url, timeout=timeout)
            self._ok  = True
        except Exception as e:
            print(f"[カメラ] 接続失敗: {e}")

    def isOpened(self):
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
                s = self._buf.find(b"\xff\xd8")
                e = self._buf.find(b"\xff\xd9", max(s, 0))
                if s >= 0 and e > s:
                    jpeg = self._buf[s:e + 2]
                    self._buf = self._buf[e + 2:]
                    arr   = np.frombuffer(jpeg, dtype=np.uint8)
                    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    if frame is not None:
                        return True, frame
        except Exception as e:
            print(f"[カメラ] 読み取りエラー: {e}")
            self._ok = False
            return False, None

    def release(self):
        self._ok = False
        if self._req:
            try:
                self._req.close()
            except Exception:
                pass


def main():
    fm = mp.solutions.face_mesh.FaceMesh(
        max_num_faces=1,
        refine_landmarks=False,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    try:
        while True:
            _set(GREEN, "緑 — カメラ接続待機中")
            cap = _MJPEGCap(MJPEG_URL, timeout=5)
            if not cap.isOpened():
                time.sleep(RETRY_WAIT)
                continue

            _set(GREEN, "緑 — カメラ接続完了")
            last_detected = None

            while True:
                ret, frame = cap.read()
                if not ret:
                    print("[カメラ] 切断 — 再接続を試みます")
                    cap.release()
                    break

                rgb      = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res      = fm.process(rgb)
                detected = bool(
                    res.multi_face_landmarks and len(res.multi_face_landmarks) > 0
                )

                if detected != last_detected:
                    last_detected = detected
                    if detected:
                        _set(BLUE, "青 — 顔を認識中")
                    else:
                        _set(RED, "赤 — 顔が検出されていない")

    except KeyboardInterrupt:
        print("[終了] Ctrl+C で停止")
    finally:
        led.off()
        fm.close()


if __name__ == "__main__":
    main()
