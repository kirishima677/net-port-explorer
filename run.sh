#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"

export TK_SILENCE_DEPRECATION=1

warn() {
  echo "[警告] $*" >&2
}

info() {
  echo "[情報] $*"
}

fail() {
  echo "[エラー] $*" >&2
  exit 1
}

# --- Homebrew の python / python-tk を優先（系統 Tk 8.5 回避） ---
PYTHON_BIN=""
for candidate in \
  /opt/homebrew/bin/python3 \
  /usr/local/bin/python3
do
  if [[ -x "$candidate" ]]; then
    PYTHON_BIN="$candidate"
    break
  fi
done

USING_SYSTEM_PYTHON=0
if [[ -z "$PYTHON_BIN" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
    USING_SYSTEM_PYTHON=1
  else
    fail "python3 が見つかりません。次を実行してください:"
    echo "  brew install python python-tk" >&2
    exit 1
  fi
fi

info "using: $PYTHON_BIN"

# --- 起動に必要なものチェック ---
MISSING=0

if [[ "$USING_SYSTEM_PYTHON" -eq 1 ]]; then
  warn "Homebrew の python3 が見つかりません（現在: $PYTHON_BIN）。"
  warn "Apple / CommandLineTools の Python は Tk が古く、GUI が空表示になることがあります。"
  warn "推奨: brew install python python-tk"
  MISSING=1
fi

if ! command -v brew >/dev/null 2>&1; then
  warn "Homebrew (brew) が見つかりません。推奨環境の導入には brew が便利です。"
  warn "  https://brew.sh/"
  MISSING=1
fi

if ! "$PYTHON_BIN" -c "import venv" >/dev/null 2>&1; then
  fail "venv モジュールが使えません。Python の再インストールを試してください。"
  echo "  brew reinstall python" >&2
  exit 1
fi

if ! "$PYTHON_BIN" -c "import tkinter" >/dev/null 2>&1; then
  fail "tkinter を import できません。GUI に必要です。"
  echo "  brew install python python-tk" >&2
  exit 1
fi

TK_VER="$("$PYTHON_BIN" -c 'import tkinter as t; print(t.TkVersion)' 2>/dev/null || echo "0")"
info "Tk version: $TK_VER"

# 8.6 未満は警告（描画不具合の実績あり）
TK_MAJOR="${TK_VER%%.*}"
TK_MINOR="${TK_VER#*.}"
TK_MINOR="${TK_MINOR%%.*}"
TK_OK=1
if [[ "$TK_MAJOR" -lt 8 ]] || { [[ "$TK_MAJOR" -eq 8 ]] && [[ "${TK_MINOR:-0}" -lt 6 ]]; }; then
  TK_OK=0
  warn "Tk $TK_VER は古すぎます。GUI が一覧空になることがあります（要 8.6+）。"
  warn "  brew install python python-tk"
  warn "  その後、このスクリプトを再実行してください。"
  MISSING=1
fi

# Tk が古いときだけ、関連 formula の有無も案内する
if [[ "$TK_OK" -eq 0 ]] && command -v brew >/dev/null 2>&1; then
  if ! brew list --formula 2>/dev/null | grep -Eq '^(python-tk|python-tk@|tcl-tk)'; then
    warn "brew の python-tk / tcl-tk が入っていないようです。"
    warn "  brew install python python-tk"
  fi
fi

if [[ ! -f "requirements.txt" ]]; then
  fail "requirements.txt が見つかりません（カレント: $PWD）。"
fi

if [[ ! -f "app.py" ]]; then
  fail "app.py が見つかりません（カレント: $PWD）。"
fi

if [[ "$MISSING" -eq 1 ]]; then
  echo "" >&2
  warn "不足または非推奨の環境があります。このまま起動しますが、表示に問題が出る場合があります。"
  echo "" >&2
fi

# --- venv（Homebrew Python は PEP 668 のため直 pip 不可） ---
VENV_DIR=".venv"
VENV_PYTHON="$VENV_DIR/bin/python"

if [[ ! -x "$VENV_PYTHON" ]]; then
  info "Creating virtualenv at $VENV_DIR ..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

if ! "$VENV_PYTHON" -c "import psutil" >/dev/null 2>&1; then
  info "Installing dependencies into $VENV_DIR ..."
  "$VENV_PYTHON" -m pip install --upgrade pip
  "$VENV_PYTHON" -m pip install -r requirements.txt
fi

# venv 側でも tkinter / psutil を最終確認
if ! "$VENV_PYTHON" -c "import tkinter, psutil" >/dev/null 2>&1; then
  fail ".venv から tkinter または psutil を読み込めません。"
  echo "  rm -rf .venv && ./run.sh" >&2
  exit 1
fi

info "checks passed. starting app..."
# 全プロセスの接続を見る場合は: sudo ./run.sh
exec "$VENV_PYTHON" app.py
