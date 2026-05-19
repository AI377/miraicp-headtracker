"""
rpicam-vid の映像を直接 MJPEG HTTP ストリームで配信する。
v4l2loopback / cam_bridge 不要。
miraicp 環境で実行:
  conda activate miraicp && python3 mjpeg_server.py
"""

import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIDTH  = 640
HEIGHT = 480
FPS    = 30
PORT   = 8081

_lock        = threading.Lock()
_latest_jpeg = None


def capture_loop():
    global _latest_jpeg
    while True:
        proc = None
        try:
            proc = subprocess.Popen(
                [
                    'rpicam-vid',
                    '--width',     str(WIDTH),
                    '--height',    str(HEIGHT),
                    '--framerate', str(FPS),
                    '-t', '0',
                    '-n',
                    '--codec', 'mjpeg',
                    '-o', '-',
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            print('[MJPEG] rpicam-vid 起動OK')
            buf = b''
            while True:
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                buf += chunk
                s = buf.find(b'\xff\xd8')
                e = buf.find(b'\xff\xd9', max(s, 0))
                if s >= 0 and e > s:
                    jpeg = buf[s:e + 2]
                    buf  = buf[e + 2:]
                    with _lock:
                        _latest_jpeg = jpeg
        except Exception as e:
            print(f'[MJPEG] エラー: {e}')
        finally:
            if proc:
                try:
                    proc.terminate()
                except Exception:
                    pass
        print('[MJPEG] 再起動します...')
        time.sleep(1.0)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/video':
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            try:
                while True:
                    with _lock:
                        data = _latest_jpeg
                    if data:
                        self.wfile.write(
                            b'--frame\r\n'
                            b'Content-Type: image/jpeg\r\n\r\n' +
                            data +
                            b'\r\n'
                        )
                    time.sleep(1 / 30)
            except Exception:
                pass
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    t = threading.Thread(target=capture_loop, daemon=True)
    t.start()
    print(f'[MJPEG] 起動中: http://0.0.0.0:{PORT}/video')
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()
