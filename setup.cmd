@echo off
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -c "import secrets; print('Set ADMIN_TOKEN to:',secrets.token_urlsafe(32))"
