#!/usr/bin/env bash
# WhyWrong 웹 실행 (macOS·Linux). ./run.sh 하면 처음 한 번 설치하고, 웹을 띄운 뒤 브라우저를 연다.
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  PY=$(command -v python3.12 || command -v python3 || true)
  if [ -z "$PY" ]; then
    echo "Python 3.12를 찾지 못했습니다. https://www.python.org 에서 설치한 뒤 다시 실행하세요."
    exit 1
  fi
  echo "가상환경을 만듭니다..."
  if ! "$PY" -m venv .venv; then
    rm -rf .venv   # 반쯤 만들어진 폴더가 남으면 다음 실행이 설치 단계에서 엉뚱하게 실패한다
    echo
    echo "가상환경을 만들지 못했습니다. Ubuntu·Debian이면 먼저 설치한 뒤 다시 실행하세요:"
    echo "  sudo apt install python3-venv"
    exit 1
  fi
fi

# 설치가 끝났다는 표시. requirements.txt가 바뀌면 이 파일을 지우고 다시 실행한다.
if [ ! -f .venv/installed.txt ]; then
  echo "라이브러리를 설치합니다 (처음 한 번만, 1~2분)..."
  .venv/bin/python -m pip install -q -r requirements.txt
  echo ok > .venv/installed.txt
fi

URL=http://127.0.0.1:5000
( sleep 2; { command -v open >/dev/null && open "$URL"; } || { command -v xdg-open >/dev/null && xdg-open "$URL"; } || true ) >/dev/null 2>&1 &
exec .venv/bin/python -m web.app
