"""
picamera2 の映像を v4l2loopback (/dev/video10) に流す橋渡しスクリプト。
ffmpeg 経由で YUYV 形式に変換して書き込む。
システム Python 3 で実行する（conda不要）:
  python3 cam_bridge.py
"""

import subprocess
import sys

WIDTH   = 640
HEIGHT  = 480
FPS     = 30
DEVICE  = '/dev/video10'

def main():
    rpicam_cmd = [
        'rpicam-vid',
        '--width',  str(WIDTH),
        '--height', str(HEIGHT),
        '--framerate', str(FPS),
        '-t', '0',          # 無限に録画
        '-n',               # プレビューなし
        '--codec', 'yuv420',
        '-o', '-',          # stdout に出力
    ]

    ffmpeg_cmd = [
        'ffmpeg',
        '-f', 'rawvideo',
        '-pix_fmt', 'yuv420p',
        '-s', f'{WIDTH}x{HEIGHT}',
        '-r', str(FPS),
        '-i', 'pipe:0',
        '-vf', 'format=yuyv422',
        '-f', 'v4l2',
        DEVICE,
    ]

    print(f'[bridge] 起動中: rpicam-vid → ffmpeg → {DEVICE}')
    rpicam = None
    ffmpeg = None
    try:
        rpicam = subprocess.Popen(rpicam_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        ffmpeg = subprocess.Popen(ffmpeg_cmd, stdin=rpicam.stdout, stderr=subprocess.DEVNULL)
        rpicam.stdout.close()
        print(f'[bridge] 映像送信中 (Ctrl+C で停止)')
        ffmpeg.wait()
    except KeyboardInterrupt:
        print('[bridge] 停止')
    except FileNotFoundError as e:
        print(f'[bridge] エラー: {e}')
        sys.exit(1)
    finally:
        if ffmpeg:
            ffmpeg.terminate()
        if rpicam:
            rpicam.terminate()

if __name__ == '__main__':
    main()
