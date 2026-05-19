import pyautogui
import numpy as np

# PyAutoGUI安全設定
pyautogui.FAILSAFE = True   # 画面端にカーソルを移動させると停止
pyautogui.PAUSE = 0         # 操作間のウェイトをゼロにしてリアルタイム性を確保

# スクロール量の上下限
SCROLL_MIN = 1
SCROLL_MAX = 10

# スクロール量の速度係数（動作確認時に調整する）
SCROLL_SPEED_FACTOR = 10

# カーソル移動フラグ（stop()で停止させる）
_active = True

# ラズパイカメラ設定（server.pyと共通のコメントとして記載）
# CAMERA_ID = 0
# ラズパイカメラモジュール使用時は以下を参考に変更すること
# - 通常のUSBカメラ：CAMERA_ID = 0 のまま
# - ラズパイ公式カメラモジュール（libcamera使用時）：CAMERA_ID = 0 または "/dev/video0"
# - 複数カメラ接続時：CAMERA_ID = 1 や 2 に変更して試す
# - 確認コマンド（ラズパイターミナル）：ls /dev/video*


def move_cursor(dx: float, dy: float, sensitivity: float = 1.0) -> None:
    """
    カーソルを相対移動させる（FPS型・相対移動方式）。

    Args:
        dx         : 頭の横方向変化量（右=正・左=負）
        dy         : 頭の縦方向変化量（下=正・上=負）
        sensitivity: 感度係数（キャリブレーションで算出した値を渡す）
    """
    if not _active:
        return

    pixel_dx = int(np.round(dx * sensitivity))
    pixel_dy = int(np.round(dy * sensitivity))

    if pixel_dx == 0 and pixel_dy == 0:
        return

    pyautogui.moveRel(pixel_dx, pixel_dy, duration=0)


def scroll(direction: str, speed: float) -> None:
    """
    スクロールを実行する。スクロール量は速度に比例し上下限でクランプする。

    Args:
        direction: "up" / "down" / "left" / "right"
        speed    : 頭の角速度（0.0〜1.0程度を想定）
    """
    if not _active:
        return

    amount = int(
        min(max(speed * SCROLL_SPEED_FACTOR, SCROLL_MIN), SCROLL_MAX)
    )

    if direction == "up":
        pyautogui.scroll(amount)
    elif direction == "down":
        pyautogui.scroll(-amount)
    elif direction == "left":
        pyautogui.hscroll(-amount)
    elif direction == "right":
        pyautogui.hscroll(amount)
    else:
        print(f"[警告] 未知のスクロール方向: {direction}")


def click() -> None:
    """
    現在のカーソル位置でクリックを実行する。
    """
    if not _active:
        return

    pyautogui.click()


def stop() -> None:
    """
    カーソル操作を停止する。WebSocket切断時・顔がカメラから外れたときに呼ぶ。
    再開するにはstart()を呼ぶ。
    """
    global _active
    _active = False
    print("[cursor_control] カーソル操作を停止しました")


def start() -> None:
    """
    カーソル操作を再開する。顔を再検出したときに呼ぶ。
    """
    global _active
    _active = True
    print("[cursor_control] カーソル操作を再開しました")
