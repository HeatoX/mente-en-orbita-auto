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

# Calendario semanal óptimo para crecimiento sostenido (0=Lunes ... 6=Domingo)
WEEKLY_SCHEDULE: Dict[int, List[Dict[str, Any]]] = {
    0: [  # Lunes: Mini-Documental + Short derivado de Misterio/Ciencia
        {"format": "documental_largo", "is_short": False, "pillar": "ciencia_misterio", "label": "Mini-Documental Cinemático"},
        {"format": "short_misterio", "is_short": True, "pillar": "naturaleza_extrema", "label": "Short Viral Naturaleza/Misterio"},
    ],
    1: [  # Martes: Short Ciencia + Short Tech/Futuro
        {"format": "short_misterio", "is_short": True, "pillar": "cosmos_ciencia", "label": "Short Ciencia y Cosmos"},
        {"format": "short_tech_ciencia", "is_short": True, "pillar": "tecnologia_futuro", "label": "Short Tecnología e IA"},
    ],
    2: [  # Miércoles: Short Quiz Interactivo (dispara comentarios) + Short Secretos Ocultos
        {"format": "short_quiz", "is_short": True, "pillar": "quiz_ciencia", "label": "Short Trivia Interactiva"},
        {"format": "short_misterio", "is_short": True, "pillar": "lugares_prohibidos", "label": "Short Lugares Prohibidos"},
    ],
    3: [  # Jueves: Mini-Documental Largo + Short Viral
        {"format": "documental_largo", "is_short": False, "pillar": "naturaleza_extrema", "label": "Mini-Documental Naturaleza Extrema"},
        {"format": "short_misterio", "is_short": True, "pillar": "ciencia_misterio", "label": "Short Misterio Científico"},
    ],
    4: [  # Viernes: Short Tech + Short Criptozoología/Historia
        {"format": "short_tech_ciencia", "is_short": True, "pillar": "tecnologia_futuro", "label": "Short Inventos y Futuro"},
        {"format": "short_misterio", "is_short": True, "pillar": "historia_oculta", "label": "Short Enigmas Históricos"},
    ],
    5: [  # Sábado: Quiz + Short Top Curiosidades
        {"format": "short_quiz", "is_short": True, "pillar": "quiz_ciencia", "label": "Short Desafío Científico"},
        {"format": "short_misterio", "is_short": True, "pillar": "cosmos_ciencia", "label": "Short Fenómenos Extremos"},
    ],
    6: [  # Domingo: Mini-Documental Especial
        {"format": "documental_largo", "is_short": False, "pillar": "lugares_prohibidos", "label": "Documental Dominical Especial"},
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
        """Devuelve la lista de formatos a producir hoy según el calendario semanal."""
        today = target_date or datetime.date.today()
        weekday = today.weekday()
        slots = WEEKLY_SCHEDULE.get(weekday, WEEKLY_SCHEDULE[0])[:max_videos]

        plan: List[Dict[str, Any]] = []
        for slot in slots:
            topic = self.pick_fresh_topic(slot["pillar"])
            plan.append({**slot, "topic": topic, "date": today.isoformat()})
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

    def pick_fresh_topic(self, pillar: str) -> str:
        """Elige un tema no usado aún para el pilar indicado."""
        used = {t.lower().strip() for t in self.state.get("used_topics", [])}
        candidates = self._collect_candidates(pillar)
        for cand in candidates:
            if cand.lower().strip() not in used:
                return cand
        # Si se agotaron todos, rotar desde el más antiguo con ángulo nuevo
        base = candidates[0] if candidates else "Misterios científicos que desafían la física moderna"
        return f"Nuevo ángulo científico: {base}"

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
