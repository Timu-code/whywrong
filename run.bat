@echo off
rem WhyWrong 웹 실행 (Windows). 더블클릭하면 처음 한 번 설치하고, 웹을 띄운 뒤 브라우저를 연다.
chcp 65001 >nul
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
  echo 가상환경을 만듭니다...
  py -3.12 -m venv .venv 2>nul || python -m venv .venv
  if not exist .venv\Scripts\python.exe (
    echo Python 3.12를 찾지 못했습니다. https://www.python.org 에서 설치한 뒤 다시 실행하세요.
    pause
    exit /b 1
  )
)

rem 설치가 끝났다는 표시. requirements.txt가 바뀌면 이 파일을 지우고 다시 실행한다.
if not exist .venv\installed.txt (
  echo 라이브러리를 설치합니다 ^(처음 한 번만, 1~2분^)...
  .venv\Scripts\python -m pip install -q -r requirements.txt
  if errorlevel 1 (
    echo 설치에 실패했습니다. 위 오류를 확인하세요.
    pause
    exit /b 1
  )
  echo ok> .venv\installed.txt
)

start "" http://127.0.0.1:5000
.venv\Scripts\python -m web.app
pause
