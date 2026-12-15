"""
Módulo de Configuración Global para KidStoryBot.

Define rutas, credenciales de API, dimensiones de video, parámetros de voz
y ajustes predeterminados para la generación automática de videos infantiles.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Force UTF-8 on Windows consoles to prevent charmap emoji encoding crashes
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Try to load environment variables from .env file if python-dotenv is available
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    # python-dotenv is optional; environment variables can be set directly in the system
    pass

# ==============================================================================
# RUTAS DEL PROYECTO (PROJECT PATHS)
# ==============================================================================
# Base directory of the project
BASE_DIR: Path = Path(__file__).resolve().parent

# Output directory where generated stories, audio, images and videos are saved
OUTPUT_DIR: Path = BASE_DIR / "output"

# Final directory for videos ready to upload to YouTube
VIDEOS_PARA_SUBIR: Path = BASE_DIR.parent / "videos_para_subir"

# Directory for static and reusable assets
ASSETS_DIR: Path = BASE_DIR / "assets"
MUSIC_DIR: Path = ASSETS_DIR / "music"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
TEMPLATES_DIR: Path = ASSETS_DIR / "templates"
BROLL_CACHE_DIR: Path = ASSETS_DIR / "broll_cache"

# ==============================================================================
# CLAVES DE API Y AUTENTICACIÓN (API KEYS & AUTHENTICATION)
# ==============================================================================
KEYS_FILE: Path = BASE_DIR / "api_keys.json"

def _load_api_keys() -> tuple[str, list[str], str, str, str, str, str, str]:
    """Carga las claves de API y Campaign IDs desde api_keys.json, .env o variables de entorno."""
    gemini = os.getenv("GEMINI_API_KEY", "")
    gemini_backups: list[str] = []
    hf = os.getenv("HF_TOKEN", "") or os.getenv("HF_API_TOKEN", "")
    pexels = os.getenv("PEXELS_API_KEY", "")
    pixabay = os.getenv("PIXABAY_API_KEY", "")
    ebay_camp = os.getenv("EBAY_CAMPAIGN_ID", "5338932253")

    voice = "es-MX-JorgeNeural"
    lang = "es"
    if KEYS_FILE.exists():
        try:
            import json
            with open(KEYS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    gemini = data.get("GEMINI_API_KEY", gemini)
                    backups = data.get("GEMINI_BACKUP_KEYS", [])
                    if isinstance(backups, list):
                        gemini_backups.extend([str(k).strip() for k in backups if str(k).strip()])
                    elif isinstance(backups, str) and backups.strip():
                        gemini_backups.append(backups.strip())
                    backup_single = data.get("GEMINI_BACKUP_KEY", "")
                    if backup_single and backup_single.strip() not in gemini_backups:
                        gemini_backups.append(backup_single.strip())
                    hf = data.get("HF_TOKEN", hf)
                    voice = data.get("EDGE_TTS_VOICE", voice)
                    lang = data.get("LANGUAGE", lang)
                    pexels = data.get("PEXELS_API_KEY", pexels)
                    pixabay = data.get("PIXABAY_API_KEY", pixabay)
                    ebay_camp = data.get("EBAY_CAMPAIGN_ID", ebay_camp)
        except Exception:
            pass

    env_backup = os.getenv("GEMINI_BACKUP_KEY", "")
    if env_backup and env_backup.strip() not in gemini_backups:
        gemini_backups.append(env_backup.strip())

    return gemini.strip(), gemini_backups, hf.strip(), voice.strip(), lang.strip(), pexels.strip(), pixabay.strip(), str(ebay_camp).strip()

def save_api_keys(
    gemini_key: str,
    hf_token: str = "",
    voice: str = "es-MX-JorgeNeural",
    language: str = "es",
    pexels_key: Optional[str] = None,
    pixabay_key: Optional[str] = None,
    gemini_backup_keys: Optional[list[str]] = None,
    ebay_campaign_id: Optional[str] = None,
) -> None:
    """Guarda las claves de API, voz, idioma y eBay Campaign ID en api_keys.json."""
    global GEMINI_API_KEY, GEMINI_BACKUP_KEYS, HF_API_TOKEN, EDGE_TTS_VOICE, LANGUAGE, PEXELS_API_KEY, PIXABAY_API_KEY, EBAY_CAMPAIGN_ID
    import json

    actual_pexels = pexels_key.strip() if pexels_key is not None else PEXELS_API_KEY
    actual_pixabay = pixabay_key.strip() if pixabay_key is not None else PIXABAY_API_KEY
    actual_backups = gemini_backup_keys if gemini_backup_keys is not None else GEMINI_BACKUP_KEYS
    actual_ebay = ebay_campaign_id.strip() if ebay_campaign_id is not None else EBAY_CAMPAIGN_ID
    actual_hf = hf_token.strip() if hf_token else HF_API_TOKEN
    actual_voice = voice.strip() if voice else EDGE_TTS_VOICE
    actual_lang = language.strip() if language else LANGUAGE

    data = {
        "GEMINI_API_KEY": gemini_key.strip(),
        "GEMINI_BACKUP_KEYS": actual_backups,
        "HF_TOKEN": actual_hf,
        "EDGE_TTS_VOICE": actual_voice,
        "LANGUAGE": actual_lang,
        "PEXELS_API_KEY": actual_pexels,
        "PIXABAY_API_KEY": actual_pixabay,
        "EBAY_CAMPAIGN_ID": actual_ebay,
    }
    with open(KEYS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    GEMINI_API_KEY = gemini_key.strip()
    GEMINI_BACKUP_KEYS = actual_backups
    HF_API_TOKEN = actual_hf
    EDGE_TTS_VOICE = actual_voice
    LANGUAGE = actual_lang
    PEXELS_API_KEY = actual_pexels
    PIXABAY_API_KEY = actual_pixabay
    EBAY_CAMPAIGN_ID = actual_ebay

GEMINI_API_KEY, GEMINI_BACKUP_KEYS, HF_API_TOKEN, EDGE_TTS_VOICE, LANGUAGE, PEXELS_API_KEY, PIXABAY_API_KEY, EBAY_CAMPAIGN_ID = _load_api_keys()

# ==============================================================================
# GESTIÓN Y ROTACIÓN INTELIGENTE DE CLAVES GEMINI (ANTI-CUOTA 429)
# ==============================================================================
_current_gemini_key_index: int = 0

def get_all_gemini_keys() -> list[str]:
    """Retorna la lista ordenada de todas las claves de Gemini disponibles (principal + respaldos)."""
    keys: list[str] = []
    if GEMINI_API_KEY:
        keys.append(GEMINI_API_KEY)
    for bk in GEMINI_BACKUP_KEYS:
        if bk and bk not in keys:
            keys.append(bk)
    return keys

def get_active_gemini_key() -> str:
    """Retorna la clave de Gemini activa actualmente."""
    all_keys = get_all_gemini_keys()
    if not all_keys:
        return ""
    global _current_gemini_key_index
    return all_keys[_current_gemini_key_index % len(all_keys)]

def rotate_gemini_key() -> str:
    """Rota a la siguiente clave de Gemini disponible y la reconfigura en google.generativeai."""
    all_keys = get_all_gemini_keys()
    if len(all_keys) <= 1:
        return all_keys[0] if all_keys else ""
    global _current_gemini_key_index
    _current_gemini_key_index = (_current_gemini_key_index + 1) % len(all_keys)
    new_key = all_keys[_current_gemini_key_index]
    masked = new_key[:6] + "..." + new_key[-4:] if len(new_key) > 10 else "Clave"
    logger.info("Rotando clave de Gemini a clave de respaldo #%d (%s)", _current_gemini_key_index + 1, masked)
    print(f"\n   🔄 [Rotación Gemini] Cambiando automáticamente a clave #{_current_gemini_key_index + 1}/{len(all_keys)} ({masked})...")
    try:
        import google.generativeai as genai
        genai.configure(api_key=new_key, transport="rest")
    except Exception:
        pass
    return new_key

# B-Roll / Metraje de video real dinámico
ENABLE_REAL_FOOTAGE: bool = True  # Alterna videos reales de Pexels/Pixabay e ilustraciones HD en documentales

# ==============================================================================
# MÓDULOS DE ALTA RETENCIÓN Y JOYAS DE CÓDIGO ABIERTO
# ==============================================================================
ENABLE_AUDIO_MASTERING: bool = True    # Módulo 1: DSP de estudio con Spotify Pedalboard (Morgan Freeman)
ENABLE_SOUND_DESIGNER: bool = True     # Activado: Mezcla Foley de estudio Monopolio Cero (braam, whoosh_soft, sub_drop, impact)
ENABLE_SCENE_SFX: bool = False         # Desactivado: elimina sonidos infantiles (pop, campana, chapoteo)
ENABLE_KINETIC_SUBTITLES: bool = True  # Módulo 3: Subtítulos dinámicos palabra por palabra con efecto pop
ENABLE_ARCHIVE_FOOTAGE: bool = True    # Módulo 4: B-Roll de Internet Archive y Wikimedia Commons
ENABLE_CINEMATIC_GRADE: bool = True     # Módulo 5: Color Grading documental y viñeta cinematográfica (FFmpeg)
ENABLE_YOUTUBE_LOUDNORM: bool = True   # Módulo A: Normalización EBU R128 a -14 LUFS (Estándar oficial YouTube)
ENABLE_POWER_WORDS_HIGHLIGHT: bool = True # Módulo B: Subtítulos cinéticos con detección de palabras de impacto
ENABLE_MICRO_PACING: bool = True       # Módulo C: Micro-pacing dinámico cada 3.5s para alta retención
ENABLE_BROLL_CACHE: bool = True        # Módulo D: Almacén y caché inteligente de B-roll local
ENABLE_TALKING_AVATAR: bool = False    # Presentador 3D animado (Desactivado para mantener estética de cine)

# Active Gemini model (recommended: gemini-flash-latest or gemini-3.8-flash)
GEMINI_MODEL: str = "models/gemini-flash-latest"

# ==============================================================================
# PARÁMETROS DE CONTENIDO Y NARRATIVA (CONTENT SETTINGS)
# ==============================================================================
# Target age group for stories
TARGET_AGE: str = "13-50+"

# Number of scenes per story (cada escena se divide en 2-3 planos visuales dinámicos)
SCENES_PER_STORY: int = 8

# ==============================================================================
# PARÁMETROS DE VIDEO Y RENDERIZADO (VIDEO SETTINGS)
# ==============================================================================
# Video resolution (1080p Full HD, 16:9 standard for YouTube)
VIDEO_WIDTH: int = 1920
VIDEO_HEIGHT: int = 1080

# Frames per second (30 FPS para movimiento fluido sin temblor en paneos)
FPS: int = 30

# --- YouTube Shorts (vertical 9:16) ---
SHORTS_WIDTH: int = 1080
SHORTS_HEIGHT: int = 1920
SHORTS_SCENES: int = 5  # 5 escenas x 2-3 planos = 10-15 cortes dinámicos (1 cada 3-4s)
SHORTS_SUBTITLE_FONT_SIZE: int = 48

# Background music relative volume (0.0 to 1.0)
MUSIC_VOLUME: float = 0.11

# Animation & AI Video settings
ANIMATE_SCENES: bool = True  # Enable smooth cinematic camera animation on illustrations
ENABLE_DUAL_FRAMES: bool = True  # Múltiples planos por escena para dinamismo constante
ENABLE_AI_VIDEO_CLIPS: bool = True  # Genera clips de VIDEO IA reales (LTX-Video/Wan) en GPU
AI_VIDEO_BACKEND: str = os.getenv("AI_VIDEO_BACKEND", "auto")  # auto | kaggle_gpu | motion_25d
ENABLE_AUTO_DUCKING: bool = True  # Reduce música automáticamente mientras habla la voz
VIDEO_CODEC: str = os.getenv("VIDEO_CODEC", "auto")  # auto (h264_nvenc si hay GPU, libx264 CRF 19 en CPU)
SEMANTIC_RELEVANCE_MIN_SCORE: int = 8  # Umbral mínimo (1-10) para aceptar stock B-roll
VOICE_BACKEND: str = os.getenv("VOICE_BACKEND", "auto")  # auto (kokoro/xtts en GPU, edge_tts en CPU)
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
PRIORITIZE_REAL_ARCHIVE_OVER_STOCK: bool = True  # NASA & Wikimedia Commons before any stock
DISABLE_STOCK_FOR_MYSTERIES: bool = False  # Smart filtering via DISCORDANT_KEYWORDS instead of full block
ENABLE_NASA_ARCHIVE: bool = True  # NASA Open Images API for deep space and planetary topics

# ==============================================================================
# PARÁMETROS DE SÍNTESIS DE VOZ - EDGE TTS (VOICE SETTINGS)
# ==============================================================================
# Tono profundo, natural y cinematográfico (sin artefactos metálicos de pitch extremo)
EDGE_TTS_RATE: str = "+2%"
EDGE_TTS_PITCH: str = "-4Hz"

# Opciones de voces para documentales, ciencia, misterio y curiosidades
VOICE_OPTIONS = {
    "jorge": ("es-MX-JorgeNeural", "México - Voz profunda de documental, misterio y ciencia (Recomendada)"),
    "alvaro": ("es-ES-AlvaroNeural", "España - Voz de intriga, historia y curiosidades"),
    "dalia": ("es-MX-DaliaNeural", "México - Enérgica y dinámica para tops y ciencia"),
    "salome": ("es-CO-SalomeNeural", "Colombia - Narración clara y envolvente"),
    "guy_en": ("en-US-GuyNeural", "USA (Inglés) - Narrador de documental profundo"),
    "christopher_en": ("en-US-ChristopherNeural", "USA (Inglés) - Voz de misterio y ciencia"),
}

# ==============================================================================
# PARÁMETROS DE GENERACIÓN DE IMÁGENES (IMAGE GENERATION SETTINGS)
# ==============================================================================
# Hugging Face image generation model (FLUX.1-schnell is fast and high quality)
IMAGE_MODEL: str = "black-forest-labs/FLUX.1-schnell"

# Dimensions for generated scene images
IMAGE_WIDTH: int = 1280
IMAGE_HEIGHT: int = 720

# ==============================================================================
# PARÁMETROS DE SUBTÍTULOS (SUBTITLE SETTINGS)
# ==============================================================================
# Font size for animated subtitles
SUBTITLE_FONT_SIZE: int = 26

# Primary fill color for subtitles
SUBTITLE_COLOR: str = "yellow"

# Outline/stroke color to improve readability on varied backgrounds
SUBTITLE_STROKE_COLOR: str = "black"

# Outline stroke width in pixels
SUBTITLE_STROKE_WIDTH: int = 2


def ensure_dirs() -> List[Path]:
    """
    Crea las carpetas requeridas del proyecto si aún no existen.

    Crea las siguientes carpetas:
        - output/
        - assets/music/
        - assets/fonts/
        - assets/templates/

    Returns:
        List[Path]: Lista de rutas de directorios verificados o creados.
    """
    directories_to_create: List[Path] = [
        OUTPUT_DIR,
        VIDEOS_PARA_SUBIR,
        MUSIC_DIR,
        FONTS_DIR,
        TEMPLATES_DIR,
        BROLL_CACHE_DIR,
    ]

    for directory in directories_to_create:
        directory.mkdir(parents=True, exist_ok=True)

    return directories_to_create


if __name__ == "__main__":
    created = ensure_dirs()
    print("Directorios asegurados exitosamente:")
    for path in created:
        print(f" - {path}")
