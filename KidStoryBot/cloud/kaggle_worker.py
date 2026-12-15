"""
Kaggle 2x T4 GPU Worker (100% Gratis en la Nube).

Se ejecuta en un Notebook/Script de Kaggle con acelerador 'GPU T4 x2' (30GB VRAM, 30h/semana gratis).
1. Lee las claves desde Kaggle Secrets (GEMINI_API_KEY, GROQ_API_KEY, PEXELS_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, GITHUB_REPO_URL).
2. Clona tu repositorio con el código actualizado de KidStoryBot/CurioBot.
3. Instala las librerías ligeras de Video IA (LTX-Video + FLUX.1-schnell + Kokoro-82M + faster-whisper).
4. Ejecuta `run_pro_pipeline.py --mode auto --max-videos 1` aprovechando ambas GPUs T4 + FFmpeg NVENC.
5. Envía el video profesional terminado + miniaturas A/B + metadatos directo a tu Telegram.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _load_kaggle_secrets() -> None:
    try:
        from kaggle_secrets import UserSecretsClient  # type: ignore
        client = UserSecretsClient()
        secret_names = [
            "GEMINI_API_KEY",
            "GEMINI_BACKUP_KEY",
            "GROQ_API_KEY",
            "PEXELS_API_KEY",
            "PIXABAY_API_KEY",
            "HF_TOKEN",
            "TELEGRAM_BOT_TOKEN",
            "TELEGRAM_CHAT_ID",
            "GITHUB_REPO_URL",
            "YOUTUBE_TOKEN_B64",
            "YOUTUBE_PRIVACY",
        ]
        for name in secret_names:
            try:
                val = client.get_secret(name)
                if val:
                    os.environ[name] = str(val).strip()
            except Exception:
                pass
    except ImportError:
        print("Ejecutando fuera de Kaggle (usando variables de entorno locales).")


def _run(cmd: list[str], cwd: str | None = None) -> None:
    print(f"\n>>> {' '.join(cmd)}")
    subprocess.run(cmd, cwd=cwd, check=True)


def main() -> None:
    _load_kaggle_secrets()

    work_root = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path.cwd()
    repo_dir = work_root / "channel_repo"
    repo_url = os.environ.get("GITHUB_REPO_URL", "").strip()

    if repo_url:
        if repo_dir.exists():
            _run(["git", "pull"], cwd=str(repo_dir))
        else:
            _run(["git", "clone", "--depth", "1", repo_url, str(repo_dir)])
        project_dir = repo_dir / "KidStoryBot" if (repo_dir / "KidStoryBot").is_dir() else repo_dir
    else:
        project_dir = Path(__file__).resolve().parent.parent

    # Instalar dependencias GPU (LTX-Video, FLUX, Kokoro, faster-whisper, Gemini, Groq)
    packages = [
        "google-genai",
        "groq",
        "diffusers>=0.32.0",
        "transformers>=4.47.0",
        "accelerate",
        "sentencepiece",
        "kokoro>=0.9.2",
        "soundfile",
        "faster-whisper",
        "edge-tts",
        "pedalboard",
        "imageio-ffmpeg",
        "Pillow",
        "requests",
        "google-api-python-client",
        "google-auth-oauthlib",
    ]
    _run([sys.executable, "-m", "pip", "install", "-q", *packages])

    # Restaurar token OAuth de YouTube desde Kaggle Secret (Base64) si está configurado
    yt_b64 = os.environ.get("YOUTUBE_TOKEN_B64", "").strip()
    auto_upload = False
    if yt_b64:
        import base64
        tok_path = project_dir / "data" / "youtube_token.pickle"
        tok_path.parent.mkdir(parents=True, exist_ok=True)
        tok_path.write_bytes(base64.b64decode(yt_b64))
        auto_upload = True
        print("✅ Token de YouTube restaurado para publicación automática.")

    # Activar modo GPU completo
    os.environ["AI_VIDEO_BACKEND"] = "kaggle_gpu"
    os.environ["VOICE_BACKEND"] = "auto"
    os.environ["VIDEO_CODEC"] = "auto"

    mode = os.environ.get("PIPELINE_MODE", "auto")
    max_videos = os.environ.get("MAX_VIDEOS", "1")

    cmd = [sys.executable, "run_pro_pipeline.py", "--mode", mode, "--max-videos", max_videos]
    if auto_upload:
        cmd.append("--upload-youtube")
    _run(cmd, cwd=str(project_dir))


if __name__ == "__main__":
    main()
