#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$DIR/.venv/bin/python"

if [ ! -x "$PY" ]; then
  for candidate in python3 python3.12 python3.11 python3.10; do
    if command -v "$candidate" >/dev/null 2>&1 \
       && "$candidate" -m venv "$DIR/.venv" >/dev/null 2>&1; then
      break
    fi
  done
fi

if [ ! -x "$PY" ]; then
  echo "无法创建 Python 虚拟环境。请先安装 Python 3.10 或更高版本，再重试。" >&2
  exit 1
fi

if ! "$PY" -c 'import numpy, PIL, reportlab' >/dev/null 2>&1; then
  echo "首次运行：正在安装依赖，请稍候……"
  "$PY" -m pip install -r "$DIR/requirements.txt"
fi

exec "$PY" "$DIR/app.py" "$@"
