@echo off
title CurioBot - Robot Publicador Automatico de YouTube
chcp 65001 >nul
cd /d "%~dp0\KidStoryBot"

echo ==============================================================
echo   🤖 ROBOT PUBLICADOR AUTOMATICO DE YOUTUBE STUDIO
echo   Sube video, llena Titulo, Descripcion, Tags y Publica solo
echo ==============================================================
echo.

python -u -c "
import sys
from pathlib import Path
import config
from pipeline.youtube_auto_uploader import YouTubeAutoUploader

upload_dir = Path(config.VIDEOS_PARA_SUBIR)
folders = sorted([d for d in upload_dir.iterdir() if d.is_dir() and not d.name.startswith('_')], key=lambda x: x.stat().st_mtime, reverse=True)
if not folders:
    print('❌ No hay videos en la carpeta videos_para_subir.')
    sys.exit(1)

target = folders[0]
print(f'🎬 Video a publicar: {target.name}')
uploader = YouTubeAutoUploader()
res = uploader.upload_and_publish(target, publish_mode='public', headless=False)
if res.get('success'):
    print('\n🎉 ¡VIDEO PUBLICADO EXITOSAMENTE!')
else:
    print('\n⚠️ Detalle:', res.get('error'))
"

echo.
echo Presiona cualquier tecla para cerrar...
pause >nul
