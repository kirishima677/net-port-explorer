#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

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

show_python_setup() {
  case "$(uname -s)" in
    Darwin)
      echo "  brew install python python-tk" >&2
      ;;
    Linux)
      echo "  Debian / Ubuntu: sudo apt install python3 python3-venv python3-tk iputils-ping" >&2
      echo "  Fedora: sudo dnf install python3 python3-tkinter iputils" >&2
      echo "  Arch Linux: sudo pacman -S python tk iputils" >&2
      ;;
  esac
}

fail_with_setup() {
  echo "[エラー] $*" >&2
  show_python_setup
  exit 1
}

OS_NAME="$(uname -s)"
PYTHON_BIN=""

case "$OS_NAME" in
  Darwin)
    export TK_SILENCE_DEPRECATION=1
    for candidate in /opt/homebrew/bin/python3 /usr/local/bin/python3; do
      if [[ -x "$candidate" ]]; then
        PYTHON_BIN="$candidate"
        break
      fi
    done
    ;;
  Linux)
    if command -v python3 >/dev/null 2>&1; then
      PYTHON_BIN="$(command -v python3)"
    fi
    ;;
  *)
    fail "この起動スクリプトは macOS / Linux 用です（検出: $OS_NAME）。"
    ;;
esac

if [[ -z "$PYTHON_BIN" ]] && command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
fi

if [[ -z "$PYTHON_BIN" ]]; then
  fail_with_setup "python3 が見つかりません。Python 3.9 以上をインストールしてください。"
fi

info "using: $PYTHON_BIN"

if ! "$PYTHON_BIN" -c \
  'import sys; raise SystemExit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  fail "Python 3.9 以上が必要です。"
fi

if ! "$PYTHON_BIN" -c "import venv" >/dev/null 2>&1; then
  fail_with_setup "venv モジュールが使えません。"
fi

if ! "$PYTHON_BIN" -c "import tkinter" >/dev/null 2>&1; then
  fail_with_setup "tkinter を import できません。GUI に必要です。"
fi

TK_VER="$("$PYTHON_BIN" -c 'import tkinter as t; print(t.TkVersion)' 2>/dev/null || echo "0")"
info "Tk version: $TK_VER"

if [[ "$OS_NAME" == "Darwin" ]]; then
  TK_MAJOR="${TK_VER%%.*}"
  TK_MINOR="${TK_VER#*.}"
  TK_MINOR="${TK_MINOR%%.*}"
  if [[ "$TK_MAJOR" -lt 8 ]] || \
    { [[ "$TK_MAJOR" -eq 8 ]] && [[ "${TK_MINOR:-0}" -lt 6 ]]; }; then
    warn "Tk $TK_VER は古すぎます。GUI が空表示になる場合があります（要 8.6+）。"
    warn "  brew install python python-tk"
  fi
fi

if ! command -v ping >/dev/null 2>&1; then
  warn "ping コマンドが見つかりません。TCP 遅延測定は動作しますが、ICMP 測定は利用できません。"
  show_python_setup
fi

if [[ ! -f "requirements.txt" ]]; then
  fail "requirements.txt が見つかりません（カレント: $PWD）。"
fi

if [[ ! -f "app.py" ]]; then
  fail "app.py が見つかりません（カレント: $PWD）。"
fi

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

if ! "$VENV_PYTHON" -c "import tkinter, psutil" >/dev/null 2>&1; then
  fail ".venv から tkinter または psutil を読み込めません。"
  echo "  rm -rf .venv && ./run.sh" >&2
  exit 1
fi

info "checks passed. starting app..."
exec "$VENV_PYTHON" app.py
