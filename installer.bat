@echo off
echo Installation des dependances...
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
echo.
echo Installation terminee. Pour lancer : .venv\Scripts\python main.py
pause