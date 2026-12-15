"""
Notificador y Bot Aprobador de Telegram (Human-in-the-Loop, $0).

Envía el video terminado + miniatura A/B + título, descripción, tags y comentario fijado
listos para copiar y pegar en TikTok/Reels, más botones interactivos para aprobar
la publicación en YouTube o regenerar si detectas algún detalle.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("KidStoryBot.TelegramNotifier")


def _get_tg_creds() -> tuple[str, str]:
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or getattr(config, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or getattr(config, "TELEGRAM_CHAT_ID", "") or "").strip()
    return token, chat_id


def send_video_for_approval(
    video_path: str,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    pinned_comment: str = "",
    thumbnail_path: Optional[str] = None,
    is_short: bool = True,
) -> bool:
    """Envía el video y ficha de publicación a Telegram con botones de aprobación."""
    token, chat_id = _get_tg_creds()
    if not token or not chat_id:
        logger.info("Telegram no configurado (define TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID).")
        return False

    api_base = f"https://api.telegram.org/bot{token}"
    video_file = Path(video_path)
    if not video_file.is_file():
        logger.warning("No existe el video para enviar a Telegram: %s", video_path)
        return False

    fmt_label = "SHORT 9:16" if is_short else "DOCUMENTAL 16:9"
    tags_str = " ".join(f"#{t.lstrip('#').replace(' ', '')}" for t in (tags or [])[:12])
    caption = (
        f"🎬 *LISTO PARA PUBLICAR* ({fmt_label})\n\n"
        f"📌 *Título:*\n`{title}`\n\n"
        f"📝 *Descripción:*\n{description[:420]}\n\n"
        f"🏷️ *Hashtags:*\n`{tags_str}`\n\n"
        f"💬 *Comentario fijado:*\n`{pinned_comment[:200]}`"
    )[:1020]

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "✅ Aprobar y Subir a YouTube", "callback_data": f"approve:{video_file.name[:45]}"},
                {"text": "🔄 Regenerar", "callback_data": f"regen:{video_file.name[:45]}"},
            ]
        ]
    }

    try:
        file_size_mb = video_file.stat().st_size / (1024 * 1024)
        # Telegram Bot API permite hasta 50 MB por envío directo
        if file_size_mb <= 49.0:
            with open(video_file, "rb") as vf:
                r = requests.post(
                    f"{api_base}/sendVideo",
                    data={
                        "chat_id": chat_id,
                        "caption": caption,
                        "parse_mode": "Markdown",
                        "supports_streaming": "true",
                        "reply_markup": json.dumps(reply_markup),
                    },
                    files={"video": (video_file.name, vf, "video/mp4")},
                    timeout=180,
                )
            r.raise_for_status()
        else:
            # Videos largos >50MB: enviar miniatura + texto con ruta/estado
            if thumbnail_path and Path(thumbnail_path).is_file():
                with open(thumbnail_path, "rb") as tf:
                    requests.post(
                        f"{api_base}/sendPhoto",
                        data={
                            "chat_id": chat_id,
                            "caption": f"{caption}\n\n📦 Video ({file_size_mb:.1f} MB) guardado en salida.",
                            "parse_mode": "Markdown",
                            "reply_markup": json.dumps(reply_markup),
                        },
                        files={"photo": tf},
                        timeout=60,
                    ).raise_for_status()
            else:
                requests.post(
                    f"{api_base}/sendMessage",
                    json={"chat_id": chat_id, "text": caption, "parse_mode": "Markdown", "reply_markup": reply_markup},
                    timeout=30,
                ).raise_for_status()

        logger.info("✅ Video enviado a Telegram para aprobación en 1 clic.")
        return True
    except Exception as exc:
        logger.error("Error enviando video a Telegram: %s", exc)
        return False


def poll_approval_once(timeout_sec: int = 5) -> List[Dict[str, Any]]:
    """Consulta botones presionados en Telegram (útil para ejecutar en modo listener)."""
    token, _ = _get_tg_creds()
    if not token:
        return []
    r = requests.get(
        f"https://api.telegram.org/bot{token}/getUpdates",
        params={"timeout": timeout_sec, "allowed_updates": json.dumps(["callback_query"])},
        timeout=timeout_sec + 10,
    )
    r.raise_for_status()
    return r.json().get("result", [])
