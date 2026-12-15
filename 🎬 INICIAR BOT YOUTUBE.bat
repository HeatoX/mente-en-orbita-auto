@echo off
chcp 65001 > nul
title CurioBot Studio Pro — Automatización YouTube
cd /d "C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot"

where pythonw >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" pythonw control_panel.py
    exit
)

start "" python control_panel.py
exit
