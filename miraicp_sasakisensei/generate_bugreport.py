"""MiraiCP デバッグセッション バグレポート生成"""
from fpdf import FPDF, XPos, YPos
from datetime import date

FONT = '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf'
OUT  = '/home/c1a2026/CP/miraicp_sasakisensei/bugreport_20260519.pdf'

class R(FPDF):
    def __init__(self):
        super().__init__()
        self.add_font('J', '', FONT)
        self.set_margins(15, 15, 15)
        self.set_auto_page_break(True, 20)

    def h1(self, t):
        self.set_font('J', '', 16)
        self.set_fill_color(20, 30, 80)
        self.set_text_color(255, 255, 255)
        self.cell(0, 11, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(3)

    def h2(self, t):
        self.ln(3)
        self.set_font('J', '', 13)
        self.set_fill_color(55, 95, 170)
        self.set_text_color(255, 255, 255)
        self.cell(0, 9, t, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(2)

    def h3(self, t):
        self.ln(2)
        self.set_font('J', '', 11)
        self.set_text_color(55, 95, 170)
        self.multi_cell(0, 7, t)
        self.set_text_color(0, 0, 0)

    def p(self, t):
        self.set_font('J', '', 10)
        self.multi_cell(0, 6, t)
        self.ln(1)

    def code(self, t):
        self.set_font('J', '', 8.5)
        self.set_fill_color(242, 242, 242)
        self.set_draw_color(190, 190, 190)
        self.multi_cell(0, 5, t, border=1, fill=True)
        self.ln(2)


pdf = R()

# ─── 表紙 ───────────────────────────────────────────────────────────
pdf.add_page()
pdf.set_font('J', '', 20)
pdf.set_fill_color(15, 25, 70)
pdf.set_text_color(255, 255, 255)
pdf.cell(0, 14, 'MiraiCP バグレポート', new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
pdf.set_font('J', '', 10)
pdf.cell(0, 8, f'  日付: {date.today()}   対象: miraicp_sasakisensei', new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
pdf.set_text_color(0, 0, 0)
pdf.ln(5)
pdf.set_font('J', '', 10)
pdf.multi_cell(0, 6,
    '本レポートは 2026年5月19日 のデバッグセッションで発見・修正した全バグの詳細記録である。'
    '頭部追跡によるマウスカーソル制御システム（MiraiCP）の動作実験中に発生した問題を、'
    '発生原因・影響・修正内容・修正後の動作確認の観点から網羅的にまとめた。'
    '発見されたバグは計 5 件であり、うち 4 件はコード修正、1 件はシステム権限設定変更で対処した。')

# ─── Bug #1 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('Bug #1   mjpeg_server が起動後しばらくでフリーズする')

pdf.h2('現象')
pdf.p(
    '• mjpeg_server.py 起動直後は MJPEG 映像が正常に配信される（curl で確認済み）。\n'
    '• 数秒〜数十秒後、curl が 3 秒タイムアウトになり映像が届かなくなる。\n'
    '• プロセスは生き続け CPU 15〜17% を消費したままフリーズする。\n'
    '• ブラウザの step1〜step3 で「カメラを準備中...」が消えず先に進めない。'
)

pdf.h2('根本原因')
pdf.h3('原因 A：cv2.VideoCapture のデフォルトバッファが v4l2loopback と競合')
pdf.p(
    'cv2 が V4L2 デバイスを開く際のデフォルトバッファサイズは 4 フレームである。'
    'v4l2loopback は書き込み側（ffmpeg）と読み取り側（cv2）の同期を VIDIOC_DQBUF で行うが、'
    'バッファが大きいと cv2 内部で古いフレームがスタックし、'
    'cap.read() が永久ブロック状態に陥る。'
)
pdf.h3('原因 B：再接続ロジックが永久ブロックに対して無効')
pdf.p(
    '「cap.read() が False を返したら再接続」という設計だったが、'
    '原因 A の状態では False を返さず永久ブロックするため再接続カウンタが一切増加しない。'
)
pdf.h3('原因 C：cam_bridge 再起動時に cv2 が旧ストリームを掴んだまま')
pdf.p(
    'cam_bridge が再起動すると v4l2loopback のストリーム状態がリセットされる。'
    'しかし mjpeg_server の cv2 インスタンスは旧ストリームの fd を保持し続けるため、'
    '以後 cap.read() は永久ブロックになる。'
)

pdf.h2('試みた対処と最終解決')
pdf.p('【対処 1】cap.set(cv2.CAP_PROP_BUFFERSIZE, 1) を追加')
pdf.code('cap = cv2.VideoCapture(DEVICE, cv2.CAP_V4L2)\ncap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 追加')
pdf.p('効果：直後は 60/60 フレーム取得を確認。ただし cam_bridge 再起動後に再発（原因 C が残存）。')

pdf.p('【対処 2】再接続ロジック（連続失敗 30 回でデバイス再オープン）を追加')
pdf.p('効果：False を返す場合には有効。永久ブロック状態（False を返さない）には無効。')

pdf.p('【対処 3（根本解決）】v4l2loopback を廃止し rpicam-vid 直接パイプ方式に変更')
pdf.p(
    'mjpeg_server.py を全面書き直し。cv2 / v4l2loopback / cam_bridge を一切排除し、'
    'subprocess.Popen で rpicam-vid --codec mjpeg を起動してその stdout を Python で直接読む。'
    'バイト列から JPEG の SOI(0xFF 0xD8) 〜 EOI(0xFF 0xD9) を検索してフレームを切り出す。'
    'rpicam-vid が異常終了した場合は 1 秒後に自動再起動する。'
)
pdf.code(
    'proc = subprocess.Popen(\n'
    "    ['rpicam-vid', '--codec', 'mjpeg', '-o', '-', ...],\n"
    '    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL\n'
    ')\n'
    'while True:\n'
    '    chunk = proc.stdout.read(4096)\n'
    '    buf += chunk\n'
    "    s, e = buf.find(b'\\xff\\xd8'), buf.find(b'\\xff\\xd9', ...)\n"
    '    if s >= 0 and e > s:\n'
    '        _latest_jpeg = buf[s:e+2]\n'
    '        buf = buf[e+2:]'
)
pdf.p('効果：フリーズが完全に解消。cam_bridge も不要になりアーキテクチャが単純化された。')
pdf.p('変更ファイル：mjpeg_server.py（全面書き直し）')

# ─── Bug #2 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('Bug #2   mjpeg_server がシングルスレッドで2クライアント同時接続をブロック')

pdf.h2('現象')
pdf.p(
    '• ブラウザが MJPEG ストリームに接続中に、server.py の HeadTracker が'
    '  同じ URL（http://localhost:8081/video）に接続しようとすると 5 秒でタイムアウトになる。\n'
    '• エラー: TimeoutError: timed out（urllib.request.urlopen）\n'
    '• 結果として HeadTracker がカメラを取得できず頭部追跡が動作しない。'
)

pdf.h2('根本原因')
pdf.p(
    '元コードは Python 標準の HTTPServer（シングルスレッド）を使っていた。'
    'MJPEG ストリームは接続が切れるまでレスポンスを送り続けるため、'
    '1 つの HTTP 接続が HTTPServer のスレッドを永続的に占有する。'
    'その間は新規接続の accept() が呼ばれないため、2 番目のクライアントはタイムアウトになる。'
)

pdf.h2('修正内容')
pdf.code(
    '# 修正前\n'
    'from http.server import BaseHTTPRequestHandler, HTTPServer\n'
    'HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()\n\n'
    '# 修正後\n'
    'from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n'
    'ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()'
)
pdf.p(
    'ThreadingHTTPServer は接続ごとにスレッドを生成するため、'
    'ブラウザと server.py が同時接続しても互いをブロックしない。'
)
pdf.p('変更ファイル：mjpeg_server.py（1 行変更）')

# ─── Bug #3 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('Bug #3   server.py が cv2 で HTTP MJPEG を開けず HeadTracker が起動しない')

pdf.h2('現象')
pdf.p(
    '• HeadTracker が cv2.VideoCapture("http://localhost:8081/video") を試みると\n'
    '  30 秒後にタイムアウトエラーになる。\n'
    '• ログ: Stream timeout triggered after 30061.303156 ms\n'
    '• /dev/video10 への fallback も mjpeg_server が占有中で失敗する。\n'
    '• 結果として HeadTracker スレッドが起動直後に終了し頭部追跡が一切動作しない。'
)

pdf.h2('根本原因')
pdf.p(
    'cv2.VideoCapture が HTTP URL を処理する際は内部で ffmpeg バックエンドを使う。'
    'このバックエンドは multipart/x-mixed-replace の MJPEG ストリームとの'
    'コンテンツネゴシエーションに失敗し、接続タイムアウトになる。\n\n'
    'fallback 先の /dev/video10 については、v4l2loopback の exclusive_caps=1 設定により'
    '同時に 1 プロセスしか MMAP ストリーミングモードで開けないため、'
    'mjpeg_server が保持中は server.py からは開けない。'
)

pdf.h2('修正内容')
pdf.p('cv2.VideoCapture の代替クラス _MJPEGCap を server.py に追加した。')
pdf.code(
    'class _MJPEGCap:\n'
    '    """cv2.VideoCapture の代替。HTTP MJPEG を urllib で直接読む。"""\n'
    '    def __init__(self, url, timeout=5):\n'
    '        self._req = urllib.request.urlopen(url, timeout=timeout)\n'
    '        self._ok  = True\n\n'
    '    def read(self):\n'
    '        while True:\n'
    '            self._buf += self._req.read(4096)\n'
    "            s = self._buf.find(b'\\xff\\xd8')\n"
    "            e = self._buf.find(b'\\xff\\xd9', max(s, 0))\n"
    '            if s >= 0 and e > s:\n'
    '                arr = np.frombuffer(self._buf[s:e+2], np.uint8)\n'
    '                frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)\n'
    '                return True, frame'
)
pdf.p(
    'HeadTracker._run() のカメラ起動ロジックを、cv2.VideoCapture による source リスト走査から'
    '_MJPEGCap への単一呼び出しに変更した。/dev/video10 への fallback も削除した（不要のため）。'
)
pdf.p('変更ファイル：server.py（_MJPEGCap クラス追加 + HeadTracker._run() 修正）')

# ─── Bug #4 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('Bug #4   Wayland 環境で /dev/uinput にアクセスできずカーソルが動かない')

pdf.h2('現象')
pdf.p(
    '• server.py 起動時に以下が出力される。\n'
    '  [入力] evdev 失敗（"/dev/uinput" cannot be opened for writing）、pyautogui を使用\n'
    '• pyautogui は X11 の XTest API を使うため Wayland セッションでは動作しない。\n'
    '• 結果としてカーソルが一切動かない。\n'
    '• 確認環境: XDG_SESSION_TYPE=wayland、コンポジタ: labwc'
)

pdf.h2('根本原因')
pdf.p(
    '/dev/uinput のパーミッションが crw------- 1 root root（オーナーのみ書き込み可）だった。\n'
    'ユーザー c1a2026 は input グループに所属しているにもかかわらず、'
    'デバイスのグループが root のままだったため書き込み不可だった。\n\n'
    'Wayland では pyautogui（X11 依存）は動作しない。'
    'カーソル操作には、カーネルレベルの仮想入力デバイス（uinput / evdev）を使う必要がある。'
    'evdev で作成した UInput デバイスは libinput 経由で Wayland コンポジタ（labwc）に届く。'
)

pdf.h2('修正内容（システム設定変更）')
pdf.code(
    'sudo chmod 660 /dev/uinput\n'
    'sudo chown root:input /dev/uinput'
)
pdf.p(
    '修正後、server.py を再起動すると以下が出力された。\n'
    '  [入力] evdev 仮想マウス作成成功（Wayland 対応）\n\n'
    'libinput list-devices で miraicp-vmouse が seat0 に登録されていることを確認。\n'
    'evdev テスト（REL_X/REL_Y イベントを 10 回送信）でカーソルが画面上で動くことを確認した。\n\n'
    '※ 再起動後にリセットされる可能性があるため、永続化する場合は\n'
    '  udev ルール（/etc/udev/rules.d/99-uinput.rules）の追加を推奨する。'
)
pdf.code('# /etc/udev/rules.d/99-uinput.rules\nKERNEL=="uinput", GROUP="input", MODE="0660"')
pdf.p('変更ファイル：なし（システム権限設定変更のみ）')

# ─── Bug #5 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('Bug #5   感度乗数が過大でカーソルが飛びすぎる')

pdf.h2('現象')
pdf.p(
    '• 頭を少し動かすだけでカーソルが大きく飛ぶ。\n'
    '• 意図した位置に止められず、操作性が著しく低い。\n'
    '• ユーザー評価：「今の 3 分の 2 くらいでよい」'
)

pdf.h2('根本原因')
pdf.p(
    'step5_overlay.html でキャリブレーション値にかける乗数が * 7 に設定されていた。\n\n'
    'server.py の感度計算式：\n'
    '  px = int(round(dx * sens_x))\n'
    '  py = int(round(dy * sens_y))\n\n'
    'dx / dy は頭部の角度変化（ラジアン、典型的に 0.001〜0.05 程度）であり、'
    'sens_x = calibSensX = sensitivity_x * 7 がこれに乗算される。\n'
    'sensitivity_x のデフォルトは 300 なので sens_x = 2100 となり、'
    'dx = 0.01 rad の場合 px = 21 ピクセルの移動になる。'
    'これが速すぎると判断された。'
)

pdf.h2('修正内容')
pdf.code(
    '// step5_overlay.html\n\n'
    '// 修正前\n'
    'const calibSensX = (calib ? calib.sensitivity_x : DEFAULT_SENS) * 7;\n'
    'const calibSensY = (calib ? calib.sensitivity_y : DEFAULT_SENS) * 7;\n\n'
    '// 修正後（7 × 2/3 ≈ 4.67 → 4.7 に丸め）\n'
    'const calibSensX = (calib ? calib.sensitivity_x : DEFAULT_SENS) * 4.7;\n'
    'const calibSensY = (calib ? calib.sensitivity_y : DEFAULT_SENS) * 4.7;'
)
pdf.p(
    '修正後、dx = 0.01 rad の場合 px = 14 ピクセルとなる（約 2/3 に削減）。\n'
    'さらに調整が必要な場合はこの数値を直接変更するか、step2 のキャリブレーションで対応できる。'
)
pdf.p('変更ファイル：html/step5_overlay.html（2 行変更）')

# ─── 付録 ────────────────────────────────────────────────────────
pdf.add_page()
pdf.h1('付録   アーキテクチャ変更サマリ')

pdf.h2('変更前のデータフロー')
pdf.code(
    'rpicam-vid\n'
    '  | stdout pipe\n'
    'ffmpeg -f v4l2 /dev/video10          <- cam_bridge.py\n'
    '  |\n'
    '/dev/video10 (v4l2loopback)\n'
    '  +-- cv2.VideoCapture -> MJPEG HTTP  <- mjpeg_server.py <- ブラウザ\n'
    '  +-- cv2.VideoCapture                <- server.py HeadTracker\n'
    '       ^ ここで排他競合 / フリーズ発生'
)

pdf.h2('変更後のデータフロー')
pdf.code(
    'rpicam-vid --codec mjpeg\n'
    '  | stdout pipe (JPEG バイト列)\n'
    'mjpeg_server.py (ThreadingHTTPServer)\n'
    '  | http://localhost:8081/video  (複数クライアント同時接続可)\n'
    '  +-- ブラウザ (step1/2/3 顔認識)\n'
    '  +-- server.py _MJPEGCap (urllib) -> MediaPipe -> evdev -> カーソル移動'
)

pdf.h2('廃止されたコンポーネント')
pdf.p(
    '• cam_bridge.py の実行（mjpeg_server が rpicam-vid を直接起動するため不要）\n'
    '• v4l2loopback / /dev/video10 の使用\n'
    '• cv2.VideoCapture による HTTP MJPEG 接続\n'
    '• HTTPServer（シングルスレッド）'
)

pdf.h2('変更ファイル一覧')
rows = [
    ('mjpeg_server.py',         '全面書き直し', 'v4l2loopback 廃止・rpicam-vid 直接パイプ・ThreadingHTTPServer'),
    ('server.py',               '部分修正',     '_MJPEGCap クラス追加・HeadTracker カメラ起動ロジック変更'),
    ('html/step5_overlay.html', '2 行変更',     '感度乗数 * 7 → * 4.7'),
    ('/dev/uinput',             'システム設定', 'chmod 660 / chown root:input（コード変更なし）'),
]
col_w = [55, 28, 97]
pdf.set_font('J', '', 9)
pdf.set_fill_color(55, 95, 170)
pdf.set_text_color(255, 255, 255)
for i, h in enumerate(['ファイル', '種別', '内容']):
    pdf.cell(col_w[i], 8, h, border=1, fill=True)
pdf.ln()
pdf.set_text_color(0, 0, 0)
for i, row in enumerate(rows):
    pdf.set_fill_color(245, 248, 255) if i % 2 == 0 else pdf.set_fill_color(255, 255, 255)
    for j, cell in enumerate(row):
        pdf.cell(col_w[j], 7, cell, border=1, fill=True)
    pdf.ln()

pdf.ln(5)
pdf.set_font('J', '', 8)
pdf.set_text_color(130, 130, 130)
pdf.cell(0, 5, 'Generated by Claude Code (claude-sonnet-4-6)  —  2026-05-19',
         new_x=XPos.LMARGIN, new_y=YPos.NEXT)

pdf.output(OUT)
print(f'完了: {OUT}')
