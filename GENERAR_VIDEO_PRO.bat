@echo off
chcp 65001 >nul
cd /d "%~dp0KidStoryBot"
echo ============================================================
echo   CURIOBOT STUDIO PRO - PRODUCCION DINAMICA CON ROTACION
echo ============================================================
python run_pro_pipeline.py --mode auto --max-videos 1
pause
