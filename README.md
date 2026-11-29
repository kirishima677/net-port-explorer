# ポート特定アプリ

Windows / macOS / Linux 上で実行中のプロセスが使用している通信ポートを一覧表示し、必要に応じて接続先への遅延を測定する GUI ツールです。

## 機能

- **プロセス一覧**: ネットワーク接続を持つプロセスと、その接続数を表示
- **通信ポート一覧**: PID、プロセス名、プロトコル、ローカル/リモートアドレス、接続状態を表示
- **プロセス絞り込み**: 左ペインでプロセスを選択すると、そのプロセスの接続だけを表示
- **名前検索**: プロセス名によるフィルタ（例: `chrome`, `discord`）
- **手動更新 / 自動更新**: 3 秒間隔での自動リフレッシュに対応
- **遅延測定**: 表示中の接続先に対して TCP 接続時間または ping（ICMP）で遅延を計測

## 動作環境

| 項目 | 要件 |
|------|------|
| OS | Windows 10 / 11、macOS、Linux |
| Python | 3.9 以上（3.12 推奨） |
| 依存パッケージ | psutil 5.9.0 以上 |
| GUI / ping | tkinter、デスクトップ表示環境、任意で `ping` |

## 使い方

### 実行ファイル版

Pythonのインストールなしで利用したい場合は、[Releases](https://github.com/kirishima677/net-port-explorer/releases)
からOS別の実行ファイルをダウンロードできます。

| OS | ダウンロード |
|----|-------------|
| Windows | [`net-port-explorer-windows-x86_64.exe`](https://github.com/kirishima677/net-port-explorer/releases/latest/download/net-port-explorer-windows-x86_64.exe) |
| macOS | [`net-port-explorer-macos.zip`](https://github.com/kirishima677/net-port-explorer/releases/latest/download/net-port-explorer-macos.zip) |
| Linux | [`net-port-explorer-linux-x86_64`](https://github.com/kirishima677/net-port-explorer/releases/latest/download/net-port-explorer-linux-x86_64) |

リンクは常に最新Releaseの成果物を指します。特定バージョンを使用する場合は、[Releases](https://github.com/kirishima677/net-port-explorer/releases)
からタグを選択してください。

macOS と Linux では、初回実行前に必要に応じて実行権限を付与してください。

```bash
chmod +x net-port-explorer-macos
chmod +x net-port-explorer-linux-x86_64
```

実行ファイルには Python と `psutil` が含まれます。ICMP測定にはOS側の `ping` コマンドが必要です。
macOS の未署名バイナリは初回起動時に警告される場合があるため、Finderで右クリックして「開く」を選択してください。

### ソースコード版

#### Windows

1. [Python 公式サイト](https://www.python.org/) から Python をインストール（**「Add Python to PATH」** にチェック）
2. このフォルダを配置（可能なら `C:\Tools\ポート特定アプリ\` などローカルへ）
3. `run.bat` をダブルクリック

```bat
pip install -r requirements.txt
python app.py
```

> Parallels などで `\\Mac\Home\...` から直接実行するより、ローカルディスクにコピーした方が安定します。`run.bat` は UNC パス向けに `pushd` 対応済みです。

#### macOS

1. Homebrew で Python と Tcl/Tk を入れる（**必須に近い推奨**）

```bash
brew install python python-tk
```

> Apple 同梱 / CommandLineTools の Python は Tk 8.5 のため、GUI が一覧空になることがあります。  
> `brew` の Python（Tk 8.6+）を使えば Windows と同じ tkinter GUI で動作します。

2. ターミナルでこのフォルダへ移動して起動

```bash
chmod +x run.sh
./run.sh
```

`run.sh` は次を自動で行います。

- Homebrew の `python3` を優先
- プロジェクト内に `.venv` を作成（Homebrew Python はシステム直入れ不可のため）
- `.venv` に `psutil` をインストールしてアプリ起動

手動で仮想環境を使う場合:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

macOS では **通常権限だと自分のユーザーのプロセス中心** の表示になります。  
システム全体を見る場合は次のように起動してください。

```bash
sudo ./run.sh
```

#### Linux

GUI付きのデスクトップ環境でPython、venv、Tk、任意でpingをインストールします。

**Debian / Ubuntu**

```bash
sudo apt install python3 python3-venv python3-tk iputils-ping
```

**Fedora**

```bash
sudo dnf install python3 python3-tkinter iputils
```

**Arch Linux**

```bash
sudo pacman -S python tk iputils
```

このフォルダへ移動して起動します。

```bash
chmod +x run.sh
./run.sh
```

Linux の通常権限では、自分のユーザーで実行中のプロセスを中心に表示します。
他ユーザーとシステムプロセスを含む全体を見る場合は、次のように起動してください。

```bash
sudo ./run.sh
```

SSH 接続先のターミナルだけではGUI表示環境がないため、X11転送やデスクトップ環境を利用してください。

### 画面の見方

```
┌─────────────────────────────────────────────────────────────┐
│ [検索] [更新] [遅延測定] [自動更新] [更新時に遅延も測定]      │
├──────────────┬──────────────────────────────────────────────┤
│ プロセス一覧  │ 通信ポート一覧                                │
│              │ PID / 名前 / TCP|UDP / ローカル / リモート /  │
│ chrome  (12) │ 状態 / 遅延                                   │
│ discord  (4) │                                              │
│ ...          │                                              │
└──────────────┴──────────────────────────────────────────────┘
```

| 操作 | 説明 |
|------|------|
| **更新** | 接続情報を再取得 |
| **遅延測定** | 現在表示中の接続先の遅延を測定 |
| **自動更新 (3秒)** | 3 秒ごとに接続情報を更新 |
| **更新時に遅延も測定** | 更新のたびに遅延測定も実行（接続数が多いと時間がかかります） |
| **プロセス名で検索** | 入力した文字列を含むプロセスだけ表示 |
| **左ペインのプロセス選択** | 選択したプロセスの接続だけ右ペインに表示 |

### 遅延列の読み方

| 表示 | 意味 |
|------|------|
| `15 ms` | 接続先に正常に到達（15 ミリ秒） |
| `<1 ms` | ローカルホスト（`127.0.0.1` など）への接続 |
| `不通` | TCP 接続・ping ともに応答なし |
| `-` | 測定対象外（LISTEN 状態など） |
| `測定中...` | 遅延測定の実行中 |

## 技術的な解説

### 実行ファイルのビルド

開発用依存関係をインストールしてPyInstallerを実行します。

```bash
python3 -m pip install -r requirements.txt -r requirements-build.txt
pyinstaller --clean --noconfirm net-port-explorer.spec
```

成果物は `dist/` に出力されます。PyInstallerはクロスコンパイルに対応しないため、各OS上でビルドしてください。
GitHub ActionsではLinux、macOS、Windowsそれぞれのrunnerで同じspecを使い、`v*`タグのpush時にReleaseへ成果物を添付します。

### アーキテクチャ概要

```
┌─────────────┐   Windows: net_connections()    ┌──────────────┐
│     OS      │   macOS / Linux: process_iter()  │   app.py     │
│  (TCP/UDP)  │ ──────────────────────────────► │  (tkinter)   │
└─────────────┘                                   └──────┬───────┘
                                                         │
                        ┌────────────────────────────────┤
                        ▼                                ▼
                 ┌─────────────┐                  ┌─────────────┐
                 │ TCP connect │                  │ ping (ICMP) │
                 │  遅延測定    │                  │  遅延測定    │
                 └─────────────┘                  └─────────────┘
```

### OS ごとの接続情報の取得

| OS | 主な取得方法 | 備考 |
|----|-------------|------|
| **Windows** | `psutil.net_connections(kind="inet")` | 管理者実行でより多くのプロセスが見える |
| **macOS** | 各プロセスの `net_connections()` を走査 | root 無しでも自ユーザー分を取得しやすい。全体表示は `sudo` |
| **Linux** | 通常権限: 各プロセスを走査 / root: 全体テーブル | 他ユーザーを含む全体表示は `sudo` |

取得する項目:

- **PID**: 接続を保持しているプロセス ID
- **プロトコル**: `SOCK_STREAM` → TCP、`SOCK_DGRAM` → UDP
- **ローカルアドレス:ポート**: 自端末側のソケット
- **リモートアドレス:ポート**: 通信相手（LISTEN 時は未設定）
- **状態**: `ESTABLISHED`, `LISTEN`, `TIME_WAIT` など

プロセス名は PID から解決します。権限不足の場合は `(アクセス不可)` と表示されることがあります。

### 遅延測定の仕組み

遅延は **到達性ベース** の測定です。既存接続のリアルタイム RTT をモニタリングするものではありません。

#### 測定の優先順位

1. **TCP 接続時間**（TCP かつリモートポートありの場合）
   - `socket.create_connection()` で実際の `host:port` への接続時間を計測

2. **ping（ICMP）**（TCP 接続に失敗した場合、または UDP の場合）
   - Windows: `ping -n 1 -w 1000`
   - macOS: `ping -c 1 -W 1000`（`-W` はミリ秒）
   - Linux: `ping -c 1 -W 1`（`-W` は秒）
   - 出力の `time=XXms` / `時間=XXms` を正規表現で抽出

#### 非同期処理

- `ThreadPoolExecutor`（最大 12 並列）でバックグラウンド測定
- GUI スレッドをブロックしないよう `threading` + `root.after()` で結果を反映
- 同一接続先（`protocol:remote_addr:remote_port`）の結果は **30 秒間キャッシュ**

### 使用ライブラリ

| ライブラリ | 用途 |
|-----------|------|
| **psutil** | ネットワーク接続・プロセス情報の取得 |
| **tkinter** | GUI（標準ライブラリ） |
| **socket** | TCP 接続時間の計測 |
| **subprocess** | ping コマンドの実行 |

### ファイル構成

```
ポート特定アプリ/
├── app.py              # メインアプリケーション
├── requirements.txt    # 依存パッケージ定義
├── run.bat             # Windows 起動用
├── run.sh              # macOS / Linux 起動用
└── README.md           # このファイル
```

## トラブルシューティング

### macOS / Linux で接続がほとんど表示されない

通常権限では他ユーザー／システムプロセスのソケットを読めません。

```bash
sudo ./run.sh
```

で起動すると、より多くの接続が見えるようになります。

### `UNC パスはサポートされません`（Windows）

Mac 共有フォルダ（`\\Mac\Home\...`）上で実行した場合に発生します。ローカルへコピーするか、`run.bat`（`pushd` 対応）を使ってください。

### プロセス名が `(アクセス不可)` になる

- Windows: 管理者として実行
- macOS: `sudo` で実行
- Linux: `sudo` で実行

### 遅延が「不通」になる

- 接続先が ICMP（ping）を遮断している
- ファイアウォールがブロックしている
- リモートポートが既に閉じている（TCP 接続失敗）

### Python が見つからない

**Windows**

```bat
where python
```

**macOS**

```bash
which python3
```

**Linux**

```bash
which python3
```

PATH に通っていない場合は Python を再インストールするか、フルパスで実行してください。

### macOS でウィンドウは出るが一覧が空・真っ白

CommandLineTools 付属の **Tk 8.5** が原因です。次で新しい Tk 付き Python に切り替えてください。

```bash
brew install python python-tk
./run.sh
```

起動時に `using: /opt/homebrew/bin/python3` のように Homebrew 側が選ばれていれば OK です。

### macOS で Tk の DEPRECATION WARNING が出る

Apple 同梱の古い Tk を使っている場合に出ます。`brew install python python-tk` 後は通常出ません。  
抑止だけなら `TK_SILENCE_DEPRECATION=1`（`run.sh` で設定済み）です。

### macOS で tkinter が動かない

```bash
brew install python python-tk
```

または [python.org](https://www.python.org/) の公式インストーラを使う方法もあります。

### Linux で tkinter や venv が見つからない

Python本体とは別パッケージとして提供される場合があります。
Debian / Ubuntu では次を実行してください。

```bash
sudo apt install python3-venv python3-tk
```

## 制限事項

- Windows / Linux成果物はx86_64向けです。macOS成果物はrunnerのネイティブアーキテクチャ向けです
- Linux成果物はglibc環境でビルドされており、musl系ディストリビューション（Alpine Linuxなど）には非対応です
- 遅延はスナップショット測定であり、継続的な品質モニタリング（パケットロス・ジッター等）には対応していません
- 接続数が非常に多い場合、遅延測定に時間がかかります。プロセスで絞り込んでから測定することを推奨します

## ライセンス

このプロジェクトは [MIT License](LICENSE) の下で公開されています。
