#!/bin/bash
# MiraiCP Linux 起動スクリプト

ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "== MiraiCP 起動中 =="

# ── v4l2loopback 確認・ロード ──────────────────────────────
if ! ls /dev/video10 &>/dev/null; then
    echo "[setup] v4l2loopback モジュールをロード中..."
    sudo modprobe v4l2loopback devices=1 video_nr=10 card_label="VirtualCam" exclusive_caps=1
fi
echo "[setup] /dev/video10 OK"

# ── 既存プロセスを停止 ─────────────────────────────────────
pkill -f "cam_bridge.py"    2>/dev/null || true
pkill -f "rpicam-vid"      2>/dev/null || true
pkill -f "server.py"       2>/dev/null || true
pkill -f "led_controller"  2>/dev/null || true
fuser -k 8765/tcp          2>/dev/null || true
fuser -k 8080/tcp          2>/dev/null || true
sleep 1

# ── WebSocket サーバー起動（miraicp 環境） ────────────────────
echo "[1/3] WebSocket サーバー起動 (port 8765)"
conda run -n miraicp python3 "$ROOT/server.py" &
WS_PID=$!

# ── HTTP サーバー起動 ─────────────────────────────────────
echo "[2/3] HTTP サーバー起動 (port 8080)"
conda run -n miraicp python3 -m http.server 8080 --directory "$ROOT" &
HTTP_PID=$!
CAM_PID=""  # server.py が子プロセスとして管理する

# ── LED コントローラー起動 ────────────────────────────────
echo "[3/3] LED コントローラー起動"
conda run -n miraicp python3 "$ROOT/led_controller.py" &
LED_PID=$!

sleep 2
echo ""
echo "== 起動完了 =="
echo "  ブラウザで開く: http://localhost:8080/html/step1_face.html"
echo "  停止: Ctrl+C"
echo ""

# Ctrl+C で全プロセスを終了（孫プロセスも含めて kill）
stop_all() {
    echo '停止中...'
    kill $CAM_PID $WS_PID $HTTP_PID $LED_PID 2>/dev/null
    pkill -f "rpicam-vid" 2>/dev/null || true
    pkill -f "ffmpeg.*video10" 2>/dev/null || true
    exit 0
}
trap stop_all INT TERM
wait
