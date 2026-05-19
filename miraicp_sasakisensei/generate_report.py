"""
MiraiCP 開発レポート生成スクリプト
実行: python generate_report.py
出力: miraicp_bug_report.docx
"""

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx"])
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

import os

doc = Document()

# ── スタイル設定 ──────────────────────────────────────────────
style = doc.styles['Normal']
style.font.name = 'Meiryo'
style.font.size = Pt(10.5)

def add_title(doc, text):
    p = doc.add_heading(text, level=0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.runs[0]
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)

def add_h1(doc, text):
    p = doc.add_heading(text, level=1)
    run = p.runs[0]
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(0x16, 0x21, 0x3e)

def add_h2(doc, text):
    p = doc.add_heading(text, level=2)
    run = p.runs[0]
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0x0f, 0x3c, 0x78)

def add_body(doc, text):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(4)

def add_label(doc, label, content):
    p = doc.add_paragraph()
    run_l = p.add_run(label + ": ")
    run_l.bold = True
    run_l.font.color.rgb = RGBColor(0xc0, 0x39, 0x2b)
    p.add_run(content)
    p.paragraph_format.space_after = Pt(2)

# ── タイトル ─────────────────────────────────────────────────
add_title(doc, "MiraiCP 笹木先生システム\n開発バグ報告書")
doc.add_paragraph()

p = doc.add_paragraph("作成日: 2026年4月29日　　対象システム: 頭部動作によるカーソル制御システム")
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_paragraph()

# ── 概要 ─────────────────────────────────────────────────────
add_h1(doc, "1. プロジェクト概要")
add_body(doc,
    "本システムは、身体的な障害により通常のマウス操作が困難な笹木先生のために開発した"
    "頭部動作によるカーソル制御システムである。MediaPipe FaceMesh を用いて顔のランドマーク"
    "を取得し、頭部の yaw（左右）・pitch（上下）の角度変化からカーソル移動・スクロールを"
    "行う。また、ウインク・頭部ジェスチャーによるダブルクリック機能も実装している。\n\n"
    "技術スタック: Python（MediaPipe / OpenCV / PyAutoGUI / WebSocket）+ HTML/JavaScript"
)

# ── バグ一覧 ─────────────────────────────────────────────────
add_h1(doc, "2. 発生したバグと修正内容")

bugs = [
    {
        "no": 1,
        "title": "mediapipe バージョン非互換による AttributeError",
        "category": "環境・依存関係",
        "symptom": "サーバー起動時に AttributeError: module 'mediapipe' has no attribute 'solutions' が発生",
        "cause": "mediapipe 0.10.21 以降で mp.solutions API が廃止された。最新版をインストールしていたため動作しなかった。",
        "fix": "mediapipe==0.10.14 にダウングレードした。同時に numpy<2.0（1.26.4）も必要であることが判明し合わせてダウングレードした。",
        "lesson": "mediapipe のバージョン管理は特に重要。0.10.14 が mp.solutions を使用できる最後の安定版。",
    },
    {
        "no": 2,
        "title": "numpy 2.x 非互換",
        "category": "環境・依存関係",
        "symptom": "mediapipe 0.10.14 インストール後も内部で numpy 関連エラーが発生",
        "cause": "numpy 2.4.4（最新版）は mediapipe 0.10.14 と非互換。mediapipe が numpy の古い内部 API を使用している。",
        "fix": "numpy を 1.26.4 にダウングレード（pip install 'numpy<2.0'）した。",
        "lesson": "機械学習ライブラリ群は依存関係が複雑なため、バージョンの組み合わせを慎重に管理する必要がある。",
    },
    {
        "no": 3,
        "title": "WSL Python で PyAutoGUI が動作しない",
        "category": "実行環境",
        "symptom": "サーバーを起動してもカーソルが一切動かない。エラーも出ない。",
        "cause": "WSL（Windows Subsystem for Linux）の Python から pyautogui を呼び出しても、Windows のデスクトップには作用しない。WSL は Linux 環境であり、Windows GUI に直接アクセスできない。",
        "fix": "Windows の Anaconda Python（Start-Process python）でサーバーを起動するよう変更した。",
        "lesson": "pyautogui は必ず Windows ネイティブの Python から実行する必要がある。WSL Python は Web サーバー等には使えるが GUI 操作には不可。",
    },
    {
        "no": 4,
        "title": "ブラウザのバックグラウンドスロットリング",
        "category": "アーキテクチャ設計",
        "symptom": "他のアプリやタブに切り替えるとカーソルが止まる。",
        "cause": "当初はブラウザ側（JavaScript）で MediaPipe を動かし、WebSocket 経由でカーソル座標をサーバーに送信していた。ブラウザはバックグラウンドタブの requestAnimationFrame や setInterval を意図的に間引くため、他のアプリ使用中は動作が止まる。",
        "fix": "カメラ処理・顔認識を Python サーバー側（cv2 + mediapipe Python）に完全移行した。ブラウザは設定の送受信のみ行い、追跡処理は Python のデーモンスレッドで常時実行するアーキテクチャに変更した。",
        "lesson": "バックグラウンドでも動作が必要な処理はブラウザに持たせてはいけない。サーバーサイドで処理すべき。",
    },
    {
        "no": 5,
        "title": "sessionStorage がポップアップウィンドウで共有されない",
        "category": "ブラウザ仕様",
        "symptom": "step5（ポップアップ）でキャリブレーション設定が読み込めず、デフォルト値で動作してしまう。",
        "cause": "sessionStorage はタブ・ウィンドウ単位で独立しており、window.open() で開いたポップアップからは親ウィンドウの sessionStorage にアクセスできない。",
        "fix": "キャリブレーションデータとジェスチャーデータの保存先を sessionStorage から localStorage に変更した。localStorage は同一オリジンの全ウィンドウ・タブから共有アクセスできる。",
        "lesson": "ポップアップやタブをまたいでデータ共有が必要な場合は localStorage を使用する。",
    },
    {
        "no": 6,
        "title": "history.back() が機能しない",
        "category": "ブラウザ挙動",
        "symptom": "終了ボタンを押した後 step1 に戻らない。",
        "cause": "各ステップが location.replace() で遷移しているため、ブラウザの履歴が残らず history.back() は何もしない（もしくは別サイトに戻る）。",
        "fix": "window.opener.location.replace('step1_face.html') でオープナー（step4 タブ）を直接 step1 に遷移させ、その後 window.close() でポップアップを閉じる実装に変更した。",
        "lesson": "SPA 的な遷移ではブラウザ履歴が蓄積されない。戻り先を明示的に指定する必要がある。",
    },
    {
        "no": 7,
        "title": "asyncio.get_event_loop() が Python 3.10 以降で非推奨",
        "category": "Python バージョン対応",
        "symptom": "サーバー起動時に DeprecationWarning が出力された。将来的には例外になる。",
        "cause": "Python 3.10 以降、非同期コンテキスト外での get_event_loop() 呼び出しは非推奨となった。",
        "fix": "asyncio.get_event_loop() を asyncio.get_running_loop() に変更した。",
        "lesson": "Python のバージョンアップに追従した API 使用を心がける。",
    },
    {
        "no": 8,
        "title": "カメラ起動失敗（ブラウザとの競合）",
        "category": "ハードウェアリソース",
        "symptom": "Python サーバーがカメラを開けずに追跡が開始されない。",
        "cause": "step2（キャリブレーション）でブラウザが WebRTC カメラを使用した後、Python サーバーが同じカメラ（インデックス 0）を開こうとして競合が発生した。",
        "fix": "cv2.VideoCapture(0, cv2.CAP_DSHOW) で DirectShow 直接アクセスフラグを追加し、最大3回のリトライロジック（1秒間隔）を実装した。",
        "lesson": "カメラは排他リソース。ブラウザが解放するまで待機するリトライ処理が必要。",
    },
    {
        "no": 9,
        "title": "try-except の範囲が不十分でスレッドが無音で死亡（最重要バグ）",
        "category": "例外処理設計",
        "symptom": "ダブルクリック機能追加後、突然カーソルが動かなくなる。エラーも表示されない。",
        "cause": "ジェスチャー検出ブロックで try-except が pyautogui.doubleClick() のみを囲んでいた。_calc_both_ear() 等の前処理で例外が発生した場合、それが捕捉されず while ループ全体を突き破ってトラッカースレッドが終了した。Python のデーモンスレッドは例外で終了してもメインスレッドに通知しないため、無音で止まる。",
        "fix": "①ジェスチャー検出ブロック全体（_calc_both_ear() を含む）を try-except で包んだ。②while ループのフレーム処理全体（fm.process() を含む）も外側の try-except で保護した。③traceback.print_exc() で例外の詳細を出力するようにした。",
        "lesson": "スレッドの while ループ内は原則として全体を try-except で保護し、例外でスレッドが死なないようにする。特にデーモンスレッドは無音で死ぬため、ログ出力が不可欠。",
    },
    {
        "no": 10,
        "title": "ジェスチャー検出ブロックのスコープが間違い",
        "category": "ロジックバグ",
        "symptom": "顔検出開始の最初のフレームでジェスチャーが動作しない。",
        "cause": "ジェスチャー検出ブロックが if prev_yaw is not None（前フレームのデータが必要な条件）の内側に入っていた。ジェスチャー検出は前フレームのデータを必要としないにもかかわらず、その条件に依存していた。",
        "fix": "ジェスチャー検出ブロックを if face_detected: の直下（if prev_yaw is not None の外側）に移動した。",
        "lesson": "コードブロックのスコープ（インデント）は機能の意味と一致させる。依存関係のない処理は不必要な条件の内側に入れない。",
    },
    {
        "no": 11,
        "title": "スクロール閾値が高すぎる（7.38 rad/s）",
        "category": "パラメータ設計",
        "symptom": "スクロールが全く発動せず、常にカーソル移動になる。",
        "cause": "step2 キャリブレーションの「素早いフェーズ」で強く頭を動かしたため、ピーク速度が約14.76 rad/s と記録された。スクロール閾値はその50%（7.38 rad/s）に設定されたが、人間の頭の動きは最大でも3〜5 rad/s 程度のため、物理的に閾値に到達できなかった。",
        "fix": "①step2 の計算式に上限を追加: Math.min(Math.max(avgSpeed * 0.5, 0.3), 1.0)。②server.py でも受信した閾値に上限を設定: min(float(scroll_thresh), 1.0)。",
        "lesson": "ユーザーの動作から算出するパラメータには必ず上限・下限のキャップを設ける。キャリブレーション時の誤動作でパラメータが異常値になるケースを想定する。",
    },
    {
        "no": 12,
        "title": "スクロール量が少なすぎる",
        "category": "UX 調整",
        "symptom": "スクロールが発動しても1回の移動量が少なく、ページがほとんど動かない。",
        "cause": "スクロール量の計算式 int(min(max(speed_total / self.scroll_thresh * 3, 1), 10)) では最大10クリック分しかスクロールされなかった。",
        "fix": "倍率を3→60、最小値を1→20、最大値を10→200 に変更した（最終的に約20倍のスクロール量）。",
        "lesson": "アクセシビリティ用途では通常より大きな操作量が必要。実際に使うユーザーの動作特性に合わせて調整する。",
    },
    {
        "no": 13,
        "title": "スクロール方向が全軸で反転",
        "category": "ロジックバグ",
        "symptom": "上を向くと下にスクロール、右を向くと左にスクロールされる（全方向逆）。",
        "cause": "MediaPipe の座標系（y 軸が下向き正、z 軸がカメラ奥向き正）と yaw/pitch の符号の関係を誤って把握していた。sy > 0 を「右方向」と判定していたが実際は「左方向」であり、sp > 0 を「下方向」と判定していたが実際は「上方向」だった。",
        "fix": "direction の割り当てを全軸で反転した。sy > 0 → 'left'（旧: 'right'）、sy < 0 → 'right'（旧: 'left'）、sp > 0 → 'up'（旧: 'down'）、sp < 0 → 'down'（旧: 'up'）。",
        "lesson": "3D 座標系の符号は直感と逆になることが多い。実機で必ず動作確認し、方向の正しさを検証する。",
    },
    {
        "no": 14,
        "title": "スクロール後にカーソルが元の位置に残る",
        "category": "UX 設計",
        "symptom": "スクロール後、カーソルが画面端や任意の位置に留まり次の操作がしにくい。",
        "cause": "スクロール動作後のカーソル位置についての設計がなかった。",
        "fix": "スクロール発動直後に pyautogui.moveTo(screen_width // 2, screen_height // 2, duration=0) を呼び出し、カーソルを画面中央に戻すようにした。",
        "lesson": "頭部追跡ではスクロールと通常カーソル操作の境界が曖昧になりやすい。スクロール後に基準点（画面中央）に戻すことで操作の一貫性が向上する。",
    },
    {
        "no": 15,
        "title": "PowerShell 起動スクリプトの文字コードエラー",
        "category": "実行環境",
        "symptom": "start.ps1 実行時に「文字列に終端記号 \" がありません」エラーが発生し、スクリプトが起動しない。",
        "cause": "Write ツールが UTF-8 でファイルを書き込んだが、Windows PowerShell 5.1 はシステムの既定エンコード（日本語 Windows では Shift-JIS）でファイルを読み込む。UTF-8 の日本語文字がSHift-JIS として解釈されて文字化けし、文字化けした文字列の中に偶発的に \" が含まれ、文字列の終端と誤認識された。",
        "fix": "PowerShell スクリプト内の日本語テキストをすべて英語に書き直した。",
        "lesson": "PowerShell 5.1 の .ps1 ファイルは UTF-8 BOM ありで保存するか、日本語を使わずに英語で記述する。",
    },
]

for bug in bugs:
    add_h2(doc, f"バグ #{bug['no']}: {bug['title']}")
    add_label(doc, "分類", bug["category"])
    add_label(doc, "症状", bug["symptom"])
    add_label(doc, "原因", bug["cause"])
    add_label(doc, "修正内容", bug["fix"])
    add_label(doc, "教訓", bug["lesson"])
    doc.add_paragraph()

# ── まとめ ───────────────────────────────────────────────────
add_h1(doc, "3. まとめ")
add_body(doc,
    "本プロジェクトで発生したバグは全部で15件であった。主な根本原因は以下の3点に集約される。\n\n"
    "① 例外処理の不備（バグ #9, #10）: スレッド内の例外が捕捉されず無音でシステムが停止するという、"
    "発見が最も困難なクラスのバグが発生した。スレッドの while ループ全体を try-except で保護し、"
    "ログを出力することが再発防止の鍵である。\n\n"
    "② アーキテクチャ設計の誤り（バグ #3, #4）: ブラウザ側で処理すべきでない処理（バックグラウンドで"
    "継続する必要のある処理、OS レベルのGUI操作）をブラウザに持たせていたことで、根本的な動作不能が"
    "発生した。処理の配置を最初から設計段階で慎重に検討すべきであった。\n\n"
    "③ パラメータの境界値設計の不足（バグ #11, #12）: ユーザー操作から動的に算出するパラメータに"
    "上限・下限のキャップが設けられていなかった。アクセシビリティシステムでは、ユーザーの動作特性の"
    "個人差が大きいため、異常値に対する防衛的なパラメータ設計が不可欠である。\n\n"
    "最終的にすべてのバグを解消し、カーソル移動・スクロール・ダブルクリックの3機能が"
    "他アプリ使用中でも動作するシステムを完成させた。"
)

# ── 保存 ─────────────────────────────────────────────────────
out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "miraicp_bug_report.docx")
doc.save(out_path)
print(f"[完了] レポートを保存しました: {out_path}")
