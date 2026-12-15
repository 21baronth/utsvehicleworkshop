@echo off
title Baron's Vehicle Workshop - Under the Sand Edition
cd /d "%~dp0"
python studio.py
if errorlevel 1 pause

