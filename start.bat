@echo off

start python server.py
timeout /t 3
start http://127.0.0.1:5001
exit