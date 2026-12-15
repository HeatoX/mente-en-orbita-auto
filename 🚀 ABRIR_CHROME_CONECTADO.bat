@echo off
title CurioBot - Iniciar Google Chrome en Modo Conectado
chcp 65001 >nul
echo.
echo ==============================================================
echo   🌐 INICIANDO TU GOOGLE CHROME EN MODO ROBOT CONECTADO
echo ==============================================================
echo.
echo Cerrando instancias convencionales de Chrome para enlazar el robot...
taskkill /F /IM chrome.exe >nul 2>&1
timeout /t 1 >nul

echo Abriendo Google Chrome con tu canal habitual y conexion activa...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --restore-last-session "https://studio.youtube.com/channel/UCLLAuPVdYCdVeCzAESeOQTw/videos/upload"

echo.
echo ✅ ¡Chrome esta abierto con tu canal y listo para el Robot!
echo Ahora solo pulsa 'Publicar en YouTube' en el panel o ejecuta
echo '🎬 SUBIR_A_YOUTUBE_AUTOMATICO.bat' y veras la magia en vivo.
echo.
timeout /t 3 >nul
