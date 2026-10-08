@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Ilk kurulum yapiliyor, birkac dakika surebilir...
  py -3.12 -m venv .venv || py -3 -m venv .venv
)
call .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
pause
