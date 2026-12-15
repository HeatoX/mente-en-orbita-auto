@echo off
chcp 65001 > nul
title KidStoryBot — Generador Directo de 4 Videos
echo ======================================================================
echo    🎬 KidStoryBot — Producción Diaria (2 Largos + 2 Shorts)
echo ======================================================================
echo.
cd /d "C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot"
python generate_daily.py
echo.
echo ======================================================================
echo Proceso finalizado. Revisa la carpeta:
echo C:\Users\PABLO\Desktop\CANALYOUTUBE\videos_para_subir
echo ======================================================================
pause
