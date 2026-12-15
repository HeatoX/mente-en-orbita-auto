"""
Módulo de Descarga y Formateo de Videos REALES del Producto para CurioBot Studio Pro.
Obtiene clips originales de corta duración (Hands-on, Wrist-roll, Demostraciones en uso)
del producto exacto sin consumir ningún crédito de IA (0 Créditos).
"""

import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

try:
    import imageio_ffmpeg
    FFMPEG_EXE: str = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"

logger = logging.getLogger("CurioBot.ProductVideoFetcher")


class ProductVideoFetcher:
    """Descarga clips de video reales del producto específico usando yt-dlp (0 Créditos)."""

    def __init__(self, fps: int = 24):
        self.ffmpeg_exe = FFMPEG_EXE
        self.fps = fps

    def fetch_product_video_clip(
        self,
        product_name: str,
        duration: float,
        output_path: str,
        category: str = "relojes",
        work_dir: Optional[Path] = None,
        timeout_seconds: int = 25
    ) -> Optional[str]:
        """
        Busca y descarga un fragmento de video REAL del producto exacto.
        Lo recorta, escala a vertical 9:16 (1080x1920), remueve el audio original
        y lo entrega listo para incrustar en el montaje.
        """
        if not product_name or len(product_name.strip()) < 3:
            return None

        clean_name = product_name.strip()
        # Limpiar palabras genéricas que entorpecen la búsqueda de video
        stop_words = ["para", "con", "de", "del", "el", "la", "los", "las", "hombre", "mujer", "pulsera", "alta", "gama", "original", "oficial", "mecanico", "ejes"]
        tokens = [w for w in re.split(r"[\s,]+", clean_name) if w.lower() not in stop_words and len(w) > 1]
        
        # Versión corta y concisa (máximo 3-4 palabras clave principales)
        concise_name = " ".join(tokens[:4]) if tokens else clean_name

        # Construir queries de búsqueda según la categoría
        cat_lower = (category or "").lower()
        if "reloj" in cat_lower or any(w in clean_name.lower() for w in ["watch", "seiko", "casio", "diver", "g-shock"]):
            search_queries = [
                f"{concise_name} wrist roll shorts",
                f"{clean_name} shorts",
                f"{concise_name} review",
            ]
        elif any(w in cat_lower for w in ["tech", "tecnologia", "gadget", "dron", "camara"]):
            search_queries = [
                f"{concise_name} review shorts",
                f"{concise_name} hands on shorts",
                f"{concise_name} unboxing",
            ]
        else:
            search_queries = [
                f"{concise_name} shorts",
                f"{clean_name} showcase",
            ]

        temp_folder = (work_dir or Path(output_path).parent) / "_temp_video_download"
        temp_folder.mkdir(parents=True, exist_ok=True)

        # Duración del fragmento: adaptada al tiempo real de la escena (hasta 25s)
        target_dur = max(4.0, min(duration + 1.0, 25.0))
        start_sec = 3
        end_sec = start_sec + int(target_dur) + 1

        raw_template = str(temp_folder / "raw_clip.%(ext)s")

        for query in search_queries:
            # Limpiar archivos previos en temp_folder
            for f in temp_folder.glob("raw_clip.*"):
                try:
                    f.unlink()
                except Exception:
                    pass

            print(f"      🎥 Buscando video original del producto: '{query}'...")

            # Usar sys.executable -m yt_dlp si yt-dlp no está directamente en PATH
            ytdlp_cmd = [sys.executable, "-m", "yt_dlp"] if not shutil.which("yt-dlp") else ["yt-dlp"]
            cmd = ytdlp_cmd + [
                f"ytsearch1:{query}",
                "--ffmpeg-location", self.ffmpeg_exe,
                "--download-sections", f"*{start_sec}-{end_sec}",
                "-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                "-o", raw_template,
                "--force-overwrites",
                "--no-playlist",
                "--quiet",
                "--no-warnings"
            ]

            try:
                subprocess.run(cmd, check=True, timeout=timeout_seconds, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError) as e:
                logger.debug("Fallo al buscar video con query '%s': %s", query, e)
                continue

            # Verificar si se descargó algún archivo válido (ignorando archivos parciales .part)
            found = [f for f in temp_folder.glob("raw_clip.*") if not f.name.endswith(".part") and f.stat().st_size > 10000]
            if not found:
                continue

            raw_file = found[0]
            logger.info("Metraje crudo descargado exitosamente: %s (%d KB)", raw_file.name, raw_file.stat().st_size // 1024)

            # Formatear el video a vertical exacto 1080x1920 a 30fps sin audio
            try:
                cmd_format = [
                    self.ffmpeg_exe, "-y",
                    "-ss", "0",
                    "-t", f"{duration:.2f}",
                    "-i", str(raw_file),
                    "-vf", f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps={self.fps},eq=contrast=1.03:saturation=1.05",
                    "-c:v", "libx264",
                    "-preset", "ultrafast",
                    "-threads", "4",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    str(output_path)
                ]
                subprocess.run(cmd_format, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=20)

                if os.path.isfile(output_path) and os.path.getsize(output_path) > 10000:
                    print(f"      ✅ [VIDEO REAL] Clip del producto incorporado exitosamente ({os.path.getsize(output_path) // 1024} KB)")
                    # Limpiar temporales
                    try:
                        raw_file.unlink()
                    except Exception:
                        pass
                    return str(output_path)
            except Exception as fe:
                logger.warning("Error al formatear clip de video de producto: %s", fe)
                continue

        return None
