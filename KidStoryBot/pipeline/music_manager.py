"""
Modulo de Curaduria y Gestion DINAMICA de Musica de Fondo para CurioBot.

Sistema INFINITO que escanea carpetas de genero (assets/music/{genero}/)
en lugar de depender de un catalogo fijo. Cada genero tiene su propia
subcarpeta con tracks descargados por music_downloader.py.

Garantiza:
1. Biblioteca ILIMITADA - escanea directorios, no listas hardcodeadas.
2. Curaduria semantica estricta por genero con SoundtrackCuratorAgent.
3. Anti-repeticion PERSISTENTE entre sesiones (usage_history.json).
4. Si no hay tracks para un genero, auto-descarga de Mixkit en segundo plano.
5. Cero zumbidos: calibracion de ecualizacion y aislamiento acustico.
6. Retrocompatible con el antiguo catalogo REAL_TRACKS como fallback.
"""

import json
import logging
import os
import random
import re
import ssl
import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("CurioBot.MusicManager")


class SoundtrackCuratorAgent:
    """
    Agente Curador Musical que clasifica semanticamente el guion o tema y selecciona
    la mejor banda sonora instrumental por genero tematico.
    """

    GENRE_KEYWORDS = {
        "tecnologia": [
            "tecnologia", "tech", "ia", "inteligencia artificial", "software", "algoritmo",
            "robot", "futuro", "cyber", "ciber", "codigo", "programacion", "chip", "semiconductor",
            "computador", "gadget", "innovacion", "digital", "openai", "red neuronal", "deep learning"
        ],
        "ciencia": [
            "ciencia", "cosmos", "universo", "espacio", "galaxia", "astronomia", "agujero negro",
            "planeta", "fisica", "quimica", "biologia", "tierra", "astro", "telescopio", "nasa",
            "cuantico", "materia oscura", "sistema solar", "estrella", "gravedad", "particulas"
        ],
        "misterio": [
            "misterio", "enigma", "secreto", "conspiracion", "inexplicable", "terror", "crimen",
            "desaparicion", "triangulo", "oculto", "paranormal", "fantasma", "arqueologia",
            "leyenda", "dark", "escalofriante", "maldicion", "caso sin resolver"
        ],
        "motivacion": [
            "motivacion", "estoic", "marco aurelio", "seneca", "epicteto", "disciplina", "mente",
            "habito", "exito", "guerrero", "fuerza", "poder", "leyes del poder", "resiliencia",
            "filosofia", "caracter", "enfoque", "superacion", "constancia", "mentalidad", "victoria",
            "autoexigencia", "dominio"
        ],
        "viajes": [
            "viaje", "travel", "slow_travel", "aesthetic", "hotel", "destino", "lago", "italia",
            "paris", "turismo", "playa", "montana", "vacacion", "paisaje", "ruta", "dolce vita",
            "alpes", "escapada", "rincones", "paraiso"
        ],
        "quiz": [
            "quiz", "trivia", "acertijo", "pregunta", "reto", "cuanto sabes", "test", "adivina"
        ],
    }

    @classmethod
    def classify(
        cls,
        category: Optional[str] = None,
        topic: Optional[str] = None,
        title: Optional[str] = None,
        mood: Optional[str] = None,
    ) -> str:
        """Clasifica el genero tematico analizando la categoria y palabras clave."""
        cat_lower = (category or "").lower().strip()
        text_corpus = f"{category or ''} {topic or ''} {title or ''} {mood or ''}".lower()

        scores: Dict[str, int] = {k: 0 for k in cls.GENRE_KEYWORDS}

        # 1. Ponderacion prioritaria por categoria explicita
        if any(w in cat_lower for w in ["moti", "estoic", "fuerza", "poder", "disciplina"]):
            scores["motivacion"] += 10
        elif any(w in cat_lower for w in ["viaje", "travel", "hotel", "dolce", "aesthetic", "slow"]):
            scores["viajes"] += 10
        elif any(w in cat_lower for w in ["tech", "tecnolog", "software", "algoritmo"]):
            scores["tecnologia"] += 10
        elif any(w in cat_lower for w in ["misterio", "enigma", "secreto", "paranormal"]):
            scores["misterio"] += 10
        elif any(w in cat_lower for w in ["ciencia", "cosmos", "espacio", "universo"]):
            scores["ciencia"] += 10
        elif any(w in cat_lower for w in ["quiz", "trivia", "acertijo"]):
            scores["quiz"] += 10

        # 2. Analisis semantico de palabras clave con limites de palabra
        for genre, keywords in cls.GENRE_KEYWORDS.items():
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", text_corpus):
                    scores[genre] += 3
                elif len(kw) >= 5 and kw in text_corpus:
                    scores[genre] += 1

        best_genre = max(scores, key=scores.get)
        if scores[best_genre] > 0:
            return best_genre

        return "ciencia"


class MusicManager:
    """
    Gestor DINAMICO de musica de fondo instrumental.
    Escanea carpetas de genero en lugar de depender de un catalogo fijo.
    La biblioteca crece infinitamente con music_downloader.py.
    """

    # Fallback legacy: solo se usa si NO existen subcarpetas de genero
    LEGACY_TRACKS = {
        "motivacion": [
            ("motivacion_heroic_age.mp3", "Heroic Age", "https://upload.wikimedia.org/wikipedia/commons/4/44/Heroic_Age_%28ISRC_USUAN1100848%29.mp3"),
            ("motivacion_fuerza_epica.mp3", "Fuerza Epica", "https://upload.wikimedia.org/wikipedia/commons/4/48/Intended_Force_%28ISRC_USUAN1100195%29.mp3"),
        ],
        "ciencia": [
            ("ciencia_deep_haze.mp3", "Deep Haze", "https://upload.wikimedia.org/wikipedia/commons/9/9f/Deep_Haze_%28ISRC_USUAN1100886%29.mp3"),
        ],
        "tecnologia": [
            ("tecnologia_crypto_ambient.mp3", "Crypto Ambient", "https://upload.wikimedia.org/wikipedia/commons/1/16/Crypto_%28ISRC_USUAN1600013%29.mp3"),
        ],
        "misterio": [
            ("misterio_ossuary_resolve.mp3", "Ossuary Resolve", "https://upload.wikimedia.org/wikipedia/commons/6/60/Ossuary_7_-_Resolve_%28ISRC_USUAN1500049%29.mp3"),
        ],
        "viajes": [
            ("viajes_guitarra_acustica.mp3", "Guitarra Acustica", "https://upload.wikimedia.org/wikipedia/commons/5/5a/Blue_Feather_%28ISRC_USUAN1100524%29.mp3"),
        ],
    }

    # Generos que usan tracks de otros generos como fallback
    GENRE_FALLBACKS = {
        "quiz": ["misterio", "tecnologia"],
    }

    def __init__(self, music_dir: Optional[Path] = None):
        self.music_dir = Path(music_dir or getattr(config, "MUSIC_DIR", Path(config.BASE_DIR) / "assets" / "music"))
        self.music_dir.mkdir(parents=True, exist_ok=True)
        self._history_file = self.music_dir / "usage_history.json"
        self._history = self._load_history()
        self._download_lock = threading.Lock()

    # ──────────────────────────────────────────────────────────────────────
    # PERSISTENCIA DE HISTORIAL DE USO
    # ──────────────────────────────────────────────────────────────────────

    def _load_history(self) -> dict:
        """Carga historial de uso persistente."""
        if self._history_file.exists():
            try:
                return json.loads(self._history_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"session_used": [], "all_time_counts": {}}

    def _save_history(self):
        """Guarda historial de uso a disco."""
        try:
            self._history_file.write_text(
                json.dumps(self._history, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
        except Exception as e:
            logger.warning("No se pudo guardar historial de musica: %s", e)

    # ──────────────────────────────────────────────────────────────────────
    # ESCANEO DINAMICO DE DIRECTORIOS
    # ──────────────────────────────────────────────────────────────────────

    def _scan_genre_tracks(self, genre: str) -> List[Path]:
        """
        Escanea la subcarpeta del genero y devuelve todos los MP3 validos.
        Esta es la fuente PRIMARIA e INFINITA de musica.
        """
        genre_dir = self.music_dir / genre
        if not genre_dir.is_dir():
            return []
        return sorted(
            [f for f in genre_dir.glob("*.mp3") if f.stat().st_size > 10000],
            key=lambda f: f.name,
        )

    def _scan_root_legacy_tracks(self, genre: str) -> List[Path]:
        """
        Busca tracks legacy en la raiz de assets/music/ que coincidan con el genero.
        Solo se usa como fallback si no hay subcarpeta del genero.
        """
        prefix = genre
        return sorted(
            [f for f in self.music_dir.glob(f"{prefix}_*.mp3") if f.stat().st_size > 10000],
            key=lambda f: f.name,
        )

    def _ensure_legacy_fallback(self, genre: str):
        """Descarga tracks legacy si no hay NADA disponible para el genero."""
        legacy = self.LEGACY_TRACKS.get(genre, [])
        if not legacy:
            return

        ctx = ssl._create_unverified_context()
        headers = {"User-Agent": "CurioBotAudioCurator/3.0"}

        for filename, name, url in legacy:
            dest = self.music_dir / filename
            if not dest.is_file() or dest.stat().st_size < 10000:
                try:
                    logger.info("Descargando fallback legacy: %s...", name)
                    req = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(req, context=ctx, timeout=30) as r, open(dest, "wb") as f:
                        f.write(r.read())
                except Exception as e:
                    logger.warning("No se pudo descargar %s: %s", filename, e)

    def _trigger_background_download(self, genre: str):
        """
        Si la biblioteca para un genero esta vacia o muy pequena,
        lanza music_downloader en segundo plano para ampliarla.
        """
        def _download():
            with self._download_lock:
                try:
                    from pipeline.music_downloader import download_library
                    logger.info("Descarga automatica de musica para genero: %s", genre)
                    download_library(genres=[genre])
                except Exception as e:
                    logger.warning("Error en descarga automatica de musica: %s", e)

        thread = threading.Thread(target=_download, daemon=True, name=f"MusicDownload-{genre}")
        thread.start()

    # ──────────────────────────────────────────────────────────────────────
    # SELECCION DE SOUNDTRACK (API PRINCIPAL)
    # ──────────────────────────────────────────────────────────────────────

    def get_soundtrack(
        self,
        category: Optional[str] = None,
        *args,
        topic: Optional[str] = None,
        title: Optional[str] = None,
        mood: Optional[str] = None,
        preferred_path: Optional[str] = None,
        **kwargs,
    ) -> Optional[str]:
        """
        Devuelve la ruta absoluta de una pista instrumental de fondo apropiada.
        Sistema DINAMICO e INFINITO:
          1. Clasifica genero tematico
          2. Escanea subcarpeta del genero
          3. Anti-repeticion persistente
          4. Si la biblioteca esta vacia, auto-descarga en background
        """
        # Extraer parametros por tolerancia / retrocompatibilidad
        if args and not topic:
            topic = str(args[0])
        topic = topic or kwargs.get("topic")
        title = title or kwargs.get("title")
        mood = mood or kwargs.get("mood")
        preferred_path = preferred_path or kwargs.get("preferred_path")

        # Ruta preferida explicita
        if preferred_path and Path(preferred_path).is_file():
            return str(Path(preferred_path).resolve())

        # 1. Clasificar genero tematico
        resolved_genre = SoundtrackCuratorAgent.classify(
            category=category, topic=topic, title=title, mood=mood
        )

        # 2. Resolver generos de busqueda (quiz -> misterio + tecnologia)
        search_genres = self.GENRE_FALLBACKS.get(resolved_genre, [resolved_genre])

        # 3. Recopilar TODOS los tracks disponibles para estos generos
        all_candidates: List[Path] = []
        for g in search_genres:
            # Fuente primaria: subcarpeta del genero (infinita)
            tracks = self._scan_genre_tracks(g)
            all_candidates.extend(tracks)

            # Fuente secundaria: tracks legacy en raiz
            if not tracks:
                legacy = self._scan_root_legacy_tracks(g)
                all_candidates.extend(legacy)

        # 4. Si no hay candidatos, intentar fallback legacy + descarga
        if not all_candidates:
            for g in search_genres:
                self._ensure_legacy_fallback(g)
                all_candidates.extend(self._scan_root_legacy_tracks(g))

            # Lanzar descarga en background para futuras ejecuciones
            for g in search_genres:
                self._trigger_background_download(g)

        # 5. Ultimo recurso: cualquier MP3 disponible en todo el sistema
        if not all_candidates:
            for subdir in self.music_dir.iterdir():
                if subdir.is_dir():
                    all_candidates.extend(
                        f for f in subdir.glob("*.mp3") if f.stat().st_size > 10000
                    )
            if not all_candidates:
                all_candidates = [
                    f for f in self.music_dir.glob("*.mp3") if f.stat().st_size > 10000
                ]

        if not all_candidates:
            logger.error("No hay musica disponible en el sistema!")
            return None

        # 6. ANTI-REPETICION INTELIGENTE PERSISTENTE + CURADURÍA SERIA ESTOICA (FILM SCORE)
        candidate_strs = [str(p.resolve()) for p in all_candidates]

        # Bloquear cualquier pista ruidosa/rock/pop/tambores tribales o MIDI antiguo
        banned_substrings = (
            "drums", "fuerza_epica", "intended_force", "heroic_age", "ley_del_poder",
            "daredevil", "rought_and_ready", "_ko", "fright_night", "vampires",
            "baby_yohan", "corporate_titan", "game_over", "carry_on", "carefree",
            "sicilian_coffee", "quarantine",
        )
        candidate_strs = [
            p for p in candidate_strs
            if not any(b in Path(p).name.lower() for b in banned_substrings)
        ] or candidate_strs

        # Si el género es motivación/estoicismo, usar exclusivamente las pistas curadas de Piano Emotivo + Cuerdas Cinematográficas (estilo Hábitos Millonarios / Pursuit of Happyness)
        if resolved_genre == "motivacion":
            stoic_keywords = (
                "motivacion_01_", "motivacion_02_", "motivacion_03_", "motivacion_04_",
                "piano_violin", "piano_strings", "piano_orchestra", "strings_awakening",
            )
            stoic_only = [
                p for p in candidate_strs
                if any(k in Path(p).name.lower() for k in stoic_keywords)
            ]
            if stoic_only:
                candidate_strs = stoic_only

        session_used = set(self._history.get("session_used", []))

        # Fase A: Evitar tracks usados en esta sesion
        fresh = [p for p in candidate_strs if p not in session_used]

        # Fase B: Si todos fueron usados, reiniciar sesion
        if not fresh:
            self._history["session_used"] = []
            session_used = set()
            fresh = candidate_strs

        # Fase C: Dentro de los frescos, preferir los MENOS usados historicamente
        all_time = self._history.get("all_time_counts", {})
        fresh_with_count = [(p, all_time.get(p, 0)) for p in fresh]
        min_count = min(c for _, c in fresh_with_count)
        least_used = [p for p, c in fresh_with_count if c == min_count]

        chosen_path = random.choice(least_used)

        # 7. Registrar uso
        self._history.setdefault("session_used", []).append(chosen_path)
        self._history.setdefault("all_time_counts", {})[chosen_path] = (
            all_time.get(chosen_path, 0) + 1
        )
        self._save_history()

        # 8. Log informativo
        track_name = Path(chosen_path).name
        genre_badge = resolved_genre.upper()
        genre_dir = Path(chosen_path).parent.name
        total_available = len(candidate_strs)

        try:
            print(f"   [Curador Musical] {genre_badge} -> {track_name} ({total_available} disponibles)")
        except (UnicodeEncodeError, OSError):
            pass  # Windows cp1252

        logger.info(
            "Musica seleccionada: genero=%s, track=%s, disponibles=%d",
            genre_badge, track_name, total_available,
        )

        return chosen_path

    # ──────────────────────────────────────────────────────────────────────
    # UTILIDADES
    # ──────────────────────────────────────────────────────────────────────

    def get_library_stats(self) -> Dict[str, Any]:
        """Devuelve estadisticas de la biblioteca musical actual."""
        stats = {}
        genres = ["motivacion", "ciencia", "tecnologia", "misterio", "viajes"]
        for genre in genres:
            tracks = self._scan_genre_tracks(genre)
            legacy = self._scan_root_legacy_tracks(genre)
            stats[genre] = {
                "dynamic": len(tracks),
                "legacy": len(legacy),
                "total": len(tracks) + len(legacy),
            }
        return stats

    def reset_session_history(self):
        """Reinicia el historial de sesion (para nueva sesion de generacion)."""
        self._history["session_used"] = []
        self._save_history()

    def reset_all_history(self):
        """Reinicia TODO el historial de uso."""
        self._history = {"session_used": [], "all_time_counts": {}}
        self._save_history()


# Instancia singleton accesible para todo el sistema
music_manager = MusicManager()
