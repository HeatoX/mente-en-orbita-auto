"""
Rotador Inteligente de Formatos (Nicho-Coherente).

Evita la 'esquizofrenia de nicho' en YouTube manteniendo una audiencia coherente
(Ciencia, Misterios, Naturaleza Extrema, Tecnología Futurista y Trivias del mismo universo),
rotando dinámicamente los formatos a lo largo de la semana y evitando repetir temas.
"""

from __future__ import annotations

import datetime
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("KidStoryBot.FormatRotator")

STATE_FILE = Path(config.BASE_DIR) / "data" / "rotation_state.json"

# Calendario semanal: 1 Short diario (rotando pilares coherentes).
# Los Videos Largos (16:9) se ejecutan aparte Jueves y Domingo con --mode largo.
WEEKLY_SCHEDULE: Dict[int, List[Dict[str, Any]]] = {
    0: [  # Lunes: Short Naturaleza Extrema
        {"format": "short_misterio", "is_short": True, "pillar": "naturaleza_extrema", "label": "Short Naturaleza Extrema"},
    ],
    1: [  # Martes: Short Ciencia y Cosmos
        {"format": "short_misterio", "is_short": True, "pillar": "cosmos_ciencia", "label": "Short Ciencia y Cosmos"},
    ],
    2: [  # Miércoles: Short Trivia Interactiva (dispara comentarios)
        {"format": "short_quiz", "is_short": True, "pillar": "quiz_ciencia", "label": "Short Trivia Interactiva"},
    ],
    3: [  # Jueves: Short Misterio Científico (+ Video Largo 16:9 a las 19:00 UTC)
        {"format": "short_misterio", "is_short": True, "pillar": "ciencia_misterio", "label": "Short Misterio Científico"},
    ],
    4: [  # Viernes: Short Tecnología e IA
        {"format": "short_tech_ciencia", "is_short": True, "pillar": "tecnologia_futuro", "label": "Short Tecnología e IA"},
    ],
    5: [  # Sábado: Short Lugares Prohibidos
        {"format": "short_misterio", "is_short": True, "pillar": "lugares_prohibidos", "label": "Short Lugares Prohibidos"},
    ],
    6: [  # Domingo: Short Enigmas Históricos (+ Video Largo 16:9 a las 19:00 UTC)
        {"format": "short_misterio", "is_short": True, "pillar": "historia_oculta", "label": "Short Enigmas Históricos"},
    ],
}

# Temas semilla de respaldo por pilar (se complementan con brain.py y data/*_topics.json)
PILLAR_SEED_TOPICS: Dict[str, List[str]] = {
    "ciencia_misterio": [
        "El sonido Bloop: la señal más fuerte jamás grabada en el fondo del océano Pacífico",
        "Por qué el tiempo pasa más lento cerca de las pirámides y los agujeros negros",
        "La anomalía magnética del Atlántico Sur que apaga satélites en órbita",
    ],
    "naturaleza_extrema": [
        "El camarón pistola: el diminuto animal cuyo golpe alcanza la temperatura del Sol",
        "La rana de madera que se congela viva sin latido y resucita en primavera",
        "El hongo radiotrófico de Chernóbil que literalmente se alimenta de radiación letal",
    ],
    "cosmos_ciencia": [
        "El planeta HD 189733b donde llueve vidrio fundido de lado a 8,700 km/h",
        "Qué pasa realmente con tu cuerpo un segundo antes de caer en un agujero negro",
        "El Gran Atractor: la fuerza invisible que arrastra a toda la Vía Láctea",
    ],
    "lugares_prohibidos": [
        "La Cueva de Movile en Rumania: 5 millones de años sellada con aire tóxico y vida alienígena",
        "La Isla de las Serpientes en Brasil donde está prohibido desembarcar por ley",
        "El pozo superprofundo de Kola: el agujero más hondo cavado por el ser humano",
    ],
    "tecnologia_futuro": [
        "Computación biológica con organoides cerebrales humanos: el futuro más allá del silicio",
        "Cómo funciona el reactor de fusión nuclear que ya supera la temperatura del núcleo solar",
        "Baterías de diamante nuclear capaces de durar 5,000 años sin recargarse",
    ],
    "historia_oculta": [
        "El mecanismo de Anticitera: la computadora analógica de 2,000 años hallada bajo el mar",
        "El concreto romano autorreparable que resiste 2,000 años mientras el moderno falla en 50",
        "La biblioteca carbonizada de Herculano que la IA está leyendo sin abrir los papiros",
    ],
    "quiz_ciencia": [
        "Desafío de Ciencia Extrema: 3 fenómenos que parecen falsos pero son 100% reales",
        "Trivia del Abismo Marino: solo el 5% acierta la última pregunta",
        "Quiz del Universo: ¿cuánto sabes realmente sobre el espacio profundo?",
    ],
}


class FormatRotator:
    """Gestiona la rotación diaria de formatos y evita repetir temas usados."""

    def __init__(self, state_path: Path = STATE_FILE) -> None:
        self.state_path = state_path
        self.state = self._load_state()

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.is_file():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"used_topics": [], "history": [], "last_run_date": ""}

    def _save_state(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_today_plan(self, target_date: Optional[datetime.date] = None, max_videos: int = 2) -> List[Dict[str, Any]]:
        """
        Devuelve la lista de formatos a producir hoy combinando el calendario semanal
        con los pesos reales del Bot Analista (Multi-Armed Bandit: 80% pilares ganadores / 20% exploración).
        """
        import random
        today = target_date or datetime.date.today()
        weekday = today.weekday()
        slots = WEEKLY_SCHEDULE.get(weekday, WEEKLY_SCHEDULE[0])[:max_videos]

        # Leer pesos ganadores del GrowthAnalyst si existen
        weights = {}
        try:
            from pipeline.growth_analyst import load_insights
            weights = (load_insights() or {}).get("pillar_weights") or {}
        except Exception:
            pass

        plan: List[Dict[str, Any]] = []
        for slot in slots:
            chosen_pillar = slot["pillar"]
            # En días de Short estándar (no quiz), 55% de probabilidad de priorizar pilares ganadores según métricas reales
            if weights and slot.get("format") == "short_misterio" and random.random() < 0.55:
                valid_p = [p for p in weights if p in PILLAR_SEED_TOPICS and p != "quiz_ciencia"]
                if valid_p:
                    chosen_pillar = random.choices(valid_p, weights=[weights[p] for p in valid_p], k=1)[0]
                    logger.info("📈 [Auto-Optimización] Pilar potenciado por métricas reales: %s (peso %.2fx)", chosen_pillar, weights[chosen_pillar])
            topic = self.pick_fresh_topic(chosen_pillar)
            plan.append({**slot, "pillar": chosen_pillar, "topic": topic, "date": today.isoformat()})
        return plan

    def _collect_candidates(self, pillar: str) -> List[str]:
        candidates = list(PILLAR_SEED_TOPICS.get(pillar, []))

        # Integrar bancos de temas ya existentes en data/ y prompts/
        data_dir = Path(config.BASE_DIR) / "data"
        if pillar == "tecnologia_futuro" and (data_dir / "tech_topics.json").is_file():
            try:
                raw = json.loads((data_dir / "tech_topics.json").read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    for item in raw:
                        t = item.get("titulo") or item.get("topic") if isinstance(item, dict) else str(item)
                        if t:
                            candidates.append(str(t))
            except Exception:
                pass

        prompts_file = Path(config.BASE_DIR) / "prompts" / "story_prompts.json"
        if pillar in {"ciencia_misterio", "naturaleza_extrema", "cosmos_ciencia", "lugares_prohibidos", "historia_oculta"} and prompts_file.is_file():
            try:
                pdata = json.loads(prompts_file.read_text(encoding="utf-8"))
                for cat in pdata.get("categorias", []):
                    for t in cat.get("temas", []):
                        candidates.append(str(t))
            except Exception:
                pass

        return candidates

    def _is_duplicate(self, candidate: str, existing: List[str]) -> bool:
        import re as _re
        import unicodedata as _ud
        stop = {
            "como", "para", "sobre", "desde", "hasta", "entre", "donde", "cuando", "porque",
            "quien", "este", "esta", "todo", "toda", "mundo", "ciencia", "misterio", "misterios",
            "enigma", "secreto", "vida", "tierra", "planeta", "universo", "shorts", "estoicismo",
            "disciplina", "mente", "orbita", "mas", "del", "las", "los", "una", "con", "por", "que",
        }
        def _toks(s: str) -> set[str]:
            norm = _ud.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode("ascii")
            return {w for w in _re.findall(r"[a-z0-9]{4,}", norm) if w not in stop}

        c_low = (candidate or "").lower().strip()
        c_t = _toks(candidate)
        for ex in existing:
            e_low = (ex or "").lower().strip()
            if not e_low:
                continue
            if c_low == e_low or c_low in e_low or e_low in c_low:
                return True
            e_t = _toks(ex)
            if c_t and e_t:
                shared = c_t & e_t
                if len(shared) >= 2 and (len(shared) / min(len(c_t), len(e_t))) >= 0.45:
                    return True
        return False

    def pick_fresh_topic(self, pillar: str) -> str:
        """Elige un tema 100% inédito (cruzando estado + videos ya publicados en YouTube)."""
        import random
        existing = list(self.state.get("used_topics", [])) + list(self.state.get("published_youtube_titles", []))
        candidates = self._collect_candidates(pillar)
        unused = [c for c in candidates if not self._is_duplicate(c, existing)]
        if unused:
            try:
                _gb_p = Path(__file__).resolve().parents[1] / "data" / "growth_brain.json"
                if _gb_p.is_file():
                    _rec = json.loads(_gb_p.read_text(encoding="utf-8")).get("ai_recommendations") or {}
                    _win = {w.lower() for s in (_rec.get("topics_to_double_down") or []) for w in re.findall(r"[a-zA-Záéíóúñ]{4,}", str(s))}
                    _bad = {w.lower() for s in (_rec.get("angles_to_avoid") or []) for w in re.findall(r"[a-zA-Záéíóúñ]{4,}", str(s))}
                    if _win or _bad:
                        scored = []
                        for t in unused:
                            tw = {w.lower() for w in re.findall(r"[a-zA-Záéíóúñ]{4,}", t)}
                            sc = 1.0 + 2.0 * len(tw & _win) - 0.8 * len(tw & _bad)
                            scored.append((max(0.2, sc), t))
                        scored.sort(key=lambda x: x[0], reverse=True)
                        top = scored[:6]
                        return random.choices([x[1] for x in top], weights=[x[0] for x in top], k=1)[0]
            except Exception:
                pass
            return random.choice(unused[:15])
        # Buscar en el resto de pilares antes de inventar uno nuevo con Gemini
        for alt_p in PILLAR_SEED_TOPICS:
            if alt_p == pillar:
                continue
            alt_unused = [c for c in self._collect_candidates(alt_p) if not self._is_duplicate(c, existing)]
            if alt_unused:
                return random.choice(alt_unused[:10])
        base = candidates[0] if candidates else "Misterios científicos que desafían la física moderna"
        return f"Enigma científico inédito: {base}"

    def mark_produced(self, topic: str, format_name: str, video_path: str = "") -> None:
        """Registra un tema producido para evitar repeticiones futuras."""
        used: List[str] = self.state.setdefault("used_topics", [])
        if topic not in used:
            used.append(topic)
        self.state.setdefault("history", []).append({
            "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "format": format_name,
            "topic": topic,
            "video_path": video_path,
        })
        self.state["last_run_date"] = datetime.date.today().isoformat()
        # Mantener historial acotado a últimos 300 registros
        self.state["history"] = self.state["history"][-300:]
        self._save_state()
