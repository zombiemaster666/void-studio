@echo off
cd /d "%~dp0"
python "tools\void_studio_editor.py"
if errorlevel 1 pause
