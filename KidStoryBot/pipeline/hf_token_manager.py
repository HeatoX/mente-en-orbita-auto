"""
Gestor de Rotación Multi-Token de Hugging Face para KidStoryBot.
Permite alternar automáticamente entre las 11 cuentas gratuitas de Hugging Face.
Si un token agota su cuota de ZeroGPU o lanza error 429/403, rota inmediatamente
al siguiente sin interrumpir la generación.
"""

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KidStoryBot.HFTokenManager")

TOKEN_FILE = Path(__file__).resolve().parent.parent / "data" / "hf_tokens.json"


class HFTokenManager:
    _instance: Optional["HFTokenManager"] = None
    _lock = threading.RLock()

    def __new__(cls) -> "HFTokenManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self, file_path: Optional[Path] = None) -> None:
        if getattr(self, "_initialized", False):
            return
        self.file_path = file_path or TOKEN_FILE
        self.tokens: List[str] = []
        self.active_index: int = 0
        self.exhausted_at: Dict[str, float] = {}
        self._load()
        self._initialized = True

    def _load(self) -> None:
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.tokens = [t.strip() for t in data.get("tokens", []) if t.strip()]
                    self.active_index = data.get("active_index", 0)
                    self.exhausted_at = data.get("exhausted_at", {})
                    if self.tokens and self.active_index >= len(self.tokens):
                        self.active_index = 0
            except Exception as e:
                logger.warning("Error cargando tokens de Hugging Face: %s", e)
                self.tokens = []
                self.active_index = 0
                self.exhausted_at = {}
        else:
            self.tokens = []
            self.active_index = 0
            self.exhausted_at = {}

    def _save(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "tokens": self.tokens,
                        "active_index": self.active_index,
                        "exhausted_at": self.exhausted_at,
                        "description": "Pool rotativo de 11 tokens de Hugging Face para generación de voz e imágenes.",
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except Exception as e:
            logger.warning("Error guardando tokens: %s", e)

    def get_current_token(self) -> Optional[str]:
        with self._lock:
            self._load()
            if not self.tokens:
                return None
            return self.tokens[self.active_index % len(self.tokens)]

    def mark_token_exhausted(self, token: str) -> None:
        """Registra la marca de tiempo de agotamiento para desbloqueo automático."""
        with self._lock:
            self._load()
            tok = token.strip()
            self.exhausted_at[tok] = time.time()
            self._save()

    def rotate_to_next(self) -> Optional[str]:
        """Avanza al siguiente token en el pool cuando el actual agota cuota o falla."""
        with self._lock:
            self._load()
            if not self.tokens:
                return None
            old_idx = self.active_index
            self.active_index = (self.active_index + 1) % len(self.tokens)
            self._save()
            next_tok = self.get_current_token()
            masked = (
                next_tok[:6] + "..." + next_tok[-4:]
                if next_tok and len(next_tok) > 10
                else "***"
            )
            print(
                f"🔄 [HF Token Manager] Token #{old_idx + 1} agotado. Rotado a token #{self.active_index + 1} de {len(self.tokens)} ({masked})"
            )
            return next_tok

    def get_token_count(self) -> int:
        with self._lock:
            self._load()
            return len(self.tokens)

    def get_status_summary(self) -> List[Dict[str, Any]]:
        with self._lock:
            self._load()
            now = time.time()
            res = []
            for i, tok in enumerate(self.tokens):
                masked = tok[:6] + "..." + tok[-4:] if len(tok) > 10 else "***"
                ex_time = self.exhausted_at.get(tok)
                if ex_time:
                    elapsed = now - ex_time
                    remain_sec = max(0, int(24 * 3600 - elapsed))
                    if remain_sec == 0:
                        status = "ready"
                        desc = "✓ Listo"
                    else:
                        status = "exhausted"
                        hours = remain_sec // 3600
                        mins = (remain_sec % 3600) // 60
                        desc = f"⏳ Espera {hours}h {mins}m"
                else:
                    status = "ready"
                    desc = "✓ Listo"
                res.append(
                    {
                        "index": i + 1,
                        "masked": masked,
                        "is_active": (i == self.active_index),
                        "status": status,
                        "info": desc,
                    }
                )
            return res


# Instancia singleton accesible desde cualquier módulo
hf_token_manager = HFTokenManager()
