@echo off
cd /d "%~dp0"
echo Starting GA Network Capture Optimizer at http://127.0.0.1:5000
python -c "from app import app; app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)"
