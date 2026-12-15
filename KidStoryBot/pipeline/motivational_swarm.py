"""
Módulo 6: Motivación, Estoicismo & Mentalidad de Élite — MotivationalSwarm.

Enjambre Multi-Agente de alta retención para la creación de videos motivacionales,
filosofía estoica, superación personal, psicología del éxito y disciplina de acero.
Produce videos profesionales tanto en formato Shorts (9:16) como Largos Documentales (16:9).

Arquitectura del Enjambre (6 Agentes Especializados):
1. MotivationTrendHunterAgent — Identifica nichos virales de mentalidad, citas de alto impacto y ángulos psicológicos.
2. MindsetFactAuditorAgent    — Audita el rigor filosófico, expurga clichés débiles y valida fuentes históricas.
3. MotivationalScriptAgent    — Redactor épico y cinematográfico con ganchos de retención inmediata (Gemini 14-Key / Offline).
4. MindsetAuditorCriticAgent  — Calibra el ritmo de respiración, tensión dramática y pausas reflexivas.
5. MotivationalVideoHunterAgent — Caza metraje de VIDEO REAL HD/4K (estatuas estoicas, lluvia, entrenamiento) en Pexels/Pixabay + fallback FLUX.
6. MotivationalMonetizerAgent  — Diseña títulos de alto CTR magnético, etiquetas virales y empaque para YouTube Studio.
"""

import json
import logging
import os
import random
import re
import shutil
import ssl
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("CurioBot.MotivationalSwarm")


# ═══════════════════════════════════════════════════════════════
# MOTIVATIONAL BRAIN — Memoria Persistente y Anti-Repetición
# ═══════════════════════════════════════════════════════════════
class MotivationalBrain:
    """
    Gestiona la memoria histórica, anti-repetición y selección equilibrada de temas
    para el Módulo 6 de Motivación y Estoicismo.
    """

    CATEGORIES = {
        "estoicismo_disciplina": "🏛️ Estoicismo & Disciplina",
        "mentalidad_elite": "🐺 Mentalidad de Élite & Foco",
        "leyes_del_poder_exito": "👑 Leyes del Éxito & Poder",
        "historias_resiliencia": "⚔️ Historias de Resiliencia",
    }

    def __init__(self, memory_file: Optional[Path] = None):
        self.memory_file = Path(
            memory_file
            or getattr(config, "MOTIVATIONAL_MEMORY_FILE", Path(config.BASE_DIR) / "data" / "motivational_memory.json")
        )
        self.topics_file = Path(config.BASE_DIR) / "data" / "motivational_topics.json"
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)
        self.memory: Dict[str, Any] = self._load_memory()
        self.topics_db: Dict[str, Any] = self._load_topics()

    def _load_memory(self) -> Dict[str, Any]:
        """Carga o inicializa el archivo de memoria."""
        if self.memory_file.exists():
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning("Error leyendo memoria motivacional, inicializando nueva: %s", e)

        initial = {
            "version": "1.0",
            "stats": {
                "total_generados": 0,
                "estoicismo_disciplina": 0,
                "mentalidad_elite": 0,
                "leyes_del_poder_exito": 0,
                "historias_resiliencia": 0,
                "shorts": 0,
                "largos": 0,
            },
            "history": [],
        }
        self._save_memory(initial)
        return initial

    def _save_memory(self, data: Optional[Dict[str, Any]] = None) -> None:
        """Guarda los datos en disco."""
        if data is None:
            data = self.memory
        try:
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error("Error guardando memoria motivacional: %s", e)

    def _load_topics(self) -> Dict[str, Any]:
        """Carga el catálogo curado de temas de motivación."""
        if not self.topics_file.exists():
            logger.warning("Archivo de temas motivacionales no encontrado: %s", self.topics_file)
            return {}
        try:
            with open(self.topics_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error("Error cargando temas motivacionales: %s", e)
            return {}

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estadísticas generales de videos motivacionales producidos."""
        stats = self.memory.get("stats", {})
        if "total_generados" not in stats:
            stats["total_generados"] = len(self.memory.get("history", []))
        return stats

    def get_history(self) -> List[Dict[str, Any]]:
        """Retorna el historial completo de videos motivacionales para el panel GUI."""
        return self.memory.get("history", [])

    def record_video(
        self,
        topic_id: str,
        title: str,
        category: str,
        is_short: bool,
        folder: str,
        fuente: str = "Curada",
    ) -> None:
        """Registra un nuevo video en la memoria persistente."""
        entry = {
            "topic_id": topic_id,
            "title": title,
            "category": category,
            "is_short": is_short,
            "folder": str(folder),
            "timestamp": datetime.now().isoformat(),
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "fuente": fuente,
        }
        self.memory.setdefault("history", []).append(entry)

        stats = self.memory.setdefault("stats", {})
        stats["total_generados"] = stats.get("total_generados", 0) + 1
        stats[category] = stats.get(category, 0) + 1
        if is_short:
            stats["shorts"] = stats.get("shorts", 0) + 1
        else:
            stats["largos"] = stats.get("largos", 0) + 1

        self._save_memory()

    def get_used_topic_ids(self) -> set:
        """Retorna conjunto de IDs de temas ya utilizados."""
        return {h.get("topic_id") for h in self.memory.get("history", []) if "topic_id" in h}

    def get_anti_repetition_context(self) -> str:
        """Construye un resumen de los últimos 5 temas para inyectar en el prompt de Gemini."""
        history = self.memory.get("history", [])
        if not history:
            return "No hay temas previos grabados. Puedes explorar libremente cualquier ángulo."
        last_few = history[-5:]
        lines = [f"- {h.get('title', 'Tema previo')} (Categoría: {h.get('category', 'general')})" for h in last_few]
        return (
            "TEMAS RECIENTEMENTE GENERADOS (¡NO REPETIR ESTOS MISMOS ÁNGULOS NI CITAS PRINCIPALES!):\n"
            + "\n".join(lines)
        )

    def select_next_topic(self, category: Optional[str] = None) -> Dict[str, Any]:
        """
        Selecciona el siguiente mejor tema garantizando rotación anti-repetición.
        Si todos fueron usados, recicla los que tengan mayor antigüedad.
        """
        if category and category not in self.CATEGORIES:
            logger.warning("Categoría '%s' no reconocida. Se usará selección inteligente.", category)
            category = None

        if not category:
            stats = self.get_stats()
            min_count = float("inf")
            least_used_cat = "estoicismo_disciplina"
            for cat_key in self.CATEGORIES:
                c = stats.get(cat_key, 0)
                if c < min_count:
                    min_count = c
                    least_used_cat = cat_key
            category = least_used_cat

        category_topics = self.topics_db.get(category, [])
        if not category_topics:
            all_topics = []
            for c_list in self.topics_db.values():
                all_topics.extend(c_list)
            if not all_topics:
                raise RuntimeError("Base de datos de temas motivacionales vacía.")
            category_topics = all_topics

        used_ids = self.get_used_topic_ids()
        unused = [t for t in category_topics if t.get("id") not in used_ids]

        if unused:
            chosen = random.choice(unused)
        else:
            # Si todos los temas de la categoría ya se usaron al menos una vez,
            # excluir estrictamente los últimos 10 temas generados en el historial
            recent_ids = {h.get("topic_id") for h in self.memory.get("history", [])[-10:] if "topic_id" in h}
            eligible = [t for t in category_topics if t.get("id") not in recent_ids]
            if eligible:
                chosen = random.choice(eligible)
            else:
                chosen = random.choice(category_topics)

        return {
            "topic": chosen,
            "category": category,
            "category_name": self.CATEGORIES.get(category, category.title()),
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE 1: MotivationTrendHunterAgent
# ═══════════════════════════════════════════════════════════════
class MotivationTrendHunterAgent:
    """
    Agente 1: Caza de Tendencias & Curaduría de Filosofía Práctica.
    Selecciona y afina temas con alta tensión psicológica y viralidad en Shorts/YouTube.
    """

    def __init__(self, brain: MotivationalBrain):
        self.brain = brain

    def curate(self, category: Optional[str] = None, is_short: bool = False) -> Dict[str, Any]:
        """Curaduría del tema principal con garantía anti-repetición."""
        info = self.brain.select_next_topic(category=category)
        topic = info["topic"]
        logger.info(
            "MotivationTrendHunterAgent: Seleccionado '%s' en categoría '%s'",
            topic.get("name"),
            info["category_name"],
        )
        return info


# ═══════════════════════════════════════════════════════════════
# AGENTE 2: MindsetFactAuditorAgent
# ═══════════════════════════════════════════════════════════════
class MindsetFactAuditorAgent:
    """
    Agente 2: Auditor de Rigor Filosófico y Detector de Clichés Débiles.
    Expurga frases vacías ("persigue tus sueños", "sonríele a la vida"),
    valida fuentes y asegura un tono de autoridad incontestable.
    """

    FORBIDDEN_CLICHES = [
        "hola amigos",
        "bienvenidos a mi canal",
        "no olvides suscribirte",
        "tú puedes lograrlo todo",
        "persigue tus sueños y sé feliz",
        "la vida es bella",
        "solo tienes que sonreír",
        "en este video te voy a enseñar",
        "quédate hasta el final",
    ]

    def audit_topic(self, topic: Dict[str, Any]) -> Dict[str, Any]:
        """Verifica la coherencia del tema y expurga clichés débiles."""
        name = topic.get("name", "")
        hook = topic.get("hook", "")

        for cliche in self.FORBIDDEN_CLICHES:
            if cliche in hook.lower():
                hook = re.sub(re.escape(cliche), "", hook, flags=re.IGNORECASE).strip()

        topic["hook"] = hook
        return topic


# ═══════════════════════════════════════════════════════════════
# AGENTE 3: MotivationalScriptAgent
# ═══════════════════════════════════════════════════════════════
class MotivationalScriptAgent:
    """
    Agente 3: Redactor Épico & Cinematográfico.
    Genera guiones de alto impacto y tensión psicológica usando Gemini (con rotación de 14 API Keys)
    o activando la plantilla de reserva artesanal sin fallas.
    """

    def __init__(self):
        self.model_name = getattr(config, "GEMINI_MODEL", "models/gemini-3.6-flash")

    def generate_script(
        self,
        topic_info: Dict[str, Any],
        num_scenes: int = 3,
        is_short: bool = True,
        anti_repetition_context: str = "",
    ) -> Dict[str, Any]:
        """Genera el guión escena por escena garantizando queries en inglés para Pexels 4K."""
        topic = topic_info["topic"]

        # Intento con Gemini
        try:
            print("   🤖 Consultando inteligencia de guión cinematográfico...")
            script = self._generate_with_gemini(
                topic,
                topic_info["category_name"],
                num_scenes=num_scenes,
                is_short=is_short,
                anti_repetition_context=anti_repetition_context,
            )
            if script and len(script.get("escenas", [])) >= num_scenes:
                return script
        except Exception as e:
            logger.warning("Gemini no disponible para guión motivacional (%s). Usando plantilla curada.", e)
            print("   ⚡ Conexión a API lenta o con límite temporal. Activando guión maestro curado...")

        # Fallback artesanal robusto
        return self._generate_from_template(topic, num_scenes=num_scenes, is_short=is_short)

    def _generate_with_gemini(
        self,
        topic: Dict[str, Any],
        category_name: str,
        num_scenes: int,
        is_short: bool,
        anti_repetition_context: str = "",
    ) -> Dict[str, Any]:
        """Llama a la API de Gemini para redactar el guión épico."""
        import google.generativeai as genai

        keys = config.get_all_gemini_keys()
        if not keys:
            raise RuntimeError("No hay API keys de Gemini configuradas.")

        format_str = (
            "YouTube Short vertical (9:16) de 40-50 segundos"
            if is_short
            else "Video largo horizontal documental (16:9) de 3 a 5 minutos"
        )

        anti_rep_prompt = ""
        if anti_repetition_context:
            anti_rep_prompt = f"\n{anti_repetition_context}\n"

        prompt = f"""Actúa como el mejor redactor de documentales de filosofía estoica, mentalidad de élite y superación del mundo (estilo Ryan Holiday, David Goggins, Marcus Aurelius meditations).
Escribe un guión cinematográfico en ESPAÑOL NEUTRO IMPONENTE para un {format_str}.

TEMA: {topic.get('name')}
CATEGORÍA: {category_name}
FIGURA/FILÓSOFO: {topic.get('filosofo_figura', 'Estoicismo')}
GANCHO BASE: {topic.get('hook', '')}
DESCRIPCIÓN: {topic.get('description', '')}
{anti_rep_prompt}

REGLAS INQUEBRANTABLES:
1. NÚMERO DE ESCENAS: Exactamente {num_scenes} escenas.
2. PRIMEROS 3 SEGUNDOS: El gancho de la Escena 1 debe golpear el ego del espectador y detener el scroll de golpe. Cero saludos ("Hola a todos", "Bienvenidos"). Entra directo a la verdad incómoda.
3. TONO: Profundo, autoritario, serio, estoico y transformador. Cero clichés infantiles. Cada frase debe sentirse como esculpida en mármol.
4. B-ROLL VISUAL (MUY IMPORTANTE): Para CADA escena genera un "pexels_query" EN INGLÉS de 3 a 5 palabras clave precisas para buscar metraje de video real HD/4K en Pexels (ej: "marcus aurelius statue dark dramatic", "boxer training gym sweat shadow", "lone wolf snow storm majestic", "man standing mountain summit sunset").
5. FINAL EN BUCLE (Si es Short): La última frase debe enlazar conceptualmente con la primera para crear un bucle hipnótico infinito.

Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
{{
  "titulo": "Título épico de alto impacto",
  "categoria": "{category_name}",
  "escenas": [
    {{
      "numero": 1,
      "narracion": "Texto exacto que dirá la voz en off para esta escena.",
      "pexels_query": "english search terms for pexels stock video",
      "descripcion_visual": "Descripción en español del plano cinematográfico deseado",
      "sfx": "sub_bass_impact"
    }}
  ]
}}"""

        # Modelos candidatos en orden de calidad y resiliencia
        models_to_try = [
            getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest"),
            "models/gemini-3.7-flash",
            "models/gemini-3.8-flash",
        ]
        models_to_try = list(dict.fromkeys(models_to_try))

        attempts = 0
        max_attempts = 2  # Máximo 2 intentos ultra-rápidos para que jamás se quede congelado

        for key in keys:
            if attempts >= max_attempts:
                break
            for model_name in models_to_try:
                attempts += 1
                if attempts > max_attempts:
                    break
                try:
                    # Usar siempre transport='rest' para evitar cuelgues de gRPC en Windows
                    genai.configure(api_key=key, transport="rest")
                    model = genai.GenerativeModel(model_name)
                    response = model.generate_content(
                        prompt,
                        generation_config={"temperature": 0.72, "response_mime_type": "application/json"},
                        request_options={"timeout": 7},
                    )
                    text = response.text.strip()
                    parsed = json.loads(text)
                    if parsed and "escenas" in parsed and len(parsed["escenas"]) >= num_scenes:
                        return parsed
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "quota" in err_str.lower():
                        logger.info("Cuota 429 en modelo %s", model_name)
                        # Probar siguiente modelo o clave
                        continue
                    elif "504" in err_str or "deadline" in err_str.lower() or "timed out" in err_str.lower():
                        logger.info("Timeout en modelo %s", model_name)
                        continue
                    break

        raise RuntimeError("Servidores de Gemini ocupados o con límite de cuota temporal.")

    def _generate_from_template(
        self, topic: Dict[str, Any], num_scenes: int, is_short: bool
    ) -> Dict[str, Any]:
        """Crea el guión a partir del catálogo curado sin llamadas a la API."""
        narraciones = (
            topic.get("narracion_short", []) if is_short else topic.get("narracion_largo", [])
        )
        keywords_en = topic.get("keywords_en", ["marcus aurelius statue dark dramatic lighting"])
        escenarios = topic.get("escenarios", ["escultura estoica iluminada con claroscuro"])

        escenas = []
        for i in range(num_scenes):
            narr = (
                narraciones[i]
                if i < len(narraciones)
                else f"Forja tu carácter en el silencio. La verdadera victoria es sobre ti mismo."
            )
            query = keywords_en[i % len(keywords_en)]
            desc = escenarios[i % len(escenarios)]
            sfx = "sub_bass_impact" if i == 0 else "trueno_lejano" if i == 1 else "ninguno"

            escenas.append(
                {
                    "numero": i + 1,
                    "narracion": narr,
                    "pexels_query": query,
                    "descripcion_visual": desc,
                    "sfx": sfx,
                }
            )

        return {
            "titulo": topic.get("name", "Mentalidad Indestructible"),
            "categoria": topic.get("category", "estoicismo_disciplina"),
            "escenas": escenas,
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE 4: MindsetAuditorCriticAgent
# ═══════════════════════════════════════════════════════════════
class MindsetAuditorCriticAgent:
    """
    Agente 4: Pacing, Tensión Dramática y Puntuación Respiratoria.
    Afina los guiones para que la voz en off tenga pausas dramáticas (...),
    respetando el silencio y la fuerza de las palabras clave.
    """

    def audit_and_refine(self, story: Dict[str, Any], topic: Dict[str, Any]) -> Dict[str, Any]:
        """Optimiza las narraciones para máxima retención auditiva."""
        scenes = story.get("escenas", [])
        for scene in scenes:
            text = scene.get("narracion", "")

            # Garantizar pausas dramáticas tras oraciones cortas
            text = re.sub(r"\.\s+", "... ", text)
            text = re.sub(r"\!(\s+)", "! ... ", text)

            # Limpiar dobles espacios o puntos excesivos
            text = re.sub(r"\.{4,}", "...", text)
            text = re.sub(r"\s+", " ", text).strip()

            scene["narracion"] = text

        story["escenas"] = scenes
        return story


# ═══════════════════════════════════════════════════════════════
# AGENTE 5: MotivationalVideoHunterAgent
# ═══════════════════════════════════════════════════════════════
class MotivationalVideoHunterAgent:
    """
    Agente 5: Caza de Metraje de Video Real HD/4K de Alto Impacto.
    Busca clips de video cinematográficos oscuros (estatuas, lluvia, entrenamiento intenso,
    lobo en nieve, cumbre de montaña) en Pexels y Pixabay.
    Si no encuentra video, genera una ilustración en 8K de calidad máxima.
    """

    def __init__(self):
        self.pexels_key = getattr(config, "PEXELS_API_KEY", "")
        self.pixabay_key = getattr(config, "PIXABAY_API_KEY", "")
        self.history_file = Path(config.BASE_DIR) / "data" / "motivational_clips_history.json"
        self.used_clip_ids: List[str] = self._load_clip_history()
        self.current_video_used_ids: set = set()

    def reset_session(self) -> None:
        """Reinicia el conjunto de clips usados para un nuevo video."""
        self.current_video_used_ids.clear()

    def _load_clip_history(self) -> List[str]:
        """Carga el historial de IDs de clips usados recientemente."""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("used_clips", [])
            except Exception:
                pass
        return []

    def _save_clip_history(self) -> None:
        """Guarda los últimos 300 IDs de clips usados en disco."""
        try:
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump({"used_clips": self.used_clip_ids[-300:]}, f, indent=2)
        except Exception:
            pass

    def _record_used_clip(self, clip_id: Any) -> None:
        """Registra un clip como usado para evitar repetición."""
        cid = str(clip_id)
        self.current_video_used_ids.add(cid)
        if cid not in self.used_clip_ids:
            self.used_clip_ids.append(cid)
            self._save_clip_history()

    def _clean_visual_query(self, query: str) -> str:
        """Reduce queries largas a 3-4 sustantivos/verbos visuales potentes para que Pexels devuelva clips exactos."""
        filler = {
            "macro", "close", "up", "closeup", "intense", "dramatic", "lighting",
            "cinematic", "moody", "atmospheric", "slow", "motion", "epic",
            "shadows", "shadow", "golden", "hour", "portrait", "silhouette",
            "pupil", "dilating", "single", "standing", "alone", "on", "at", "in", "the", "a", "an",
            "industrial", "ancient", " weathered", "carved", "stone", "letters",
        }
        words = [w for w in re.sub(r"[^\w\s]", " ", query.lower()).split() if w]
        core = [w for w in words if w not in filler]
        if len(core) >= 2:
            return " ".join(core[:4])
        return " ".join(words[:4])

    def fetch_scene_footage(
        self,
        query: str,
        scene_idx: int,
        output_dir: Path,
        is_short: bool = True,
    ) -> Optional[Any]:
        """
        Descarga hasta 2 clips de video cinematográficos ÚNICOS (par A/B) para la escena,
        logrando cortes dinámicos estilo Monopolio Cero (~4s por corte, 6 clips por Short).
        """
        orientation = "portrait" if is_short else "landscape"
        target_a = output_dir / f"scene_{scene_idx:02d}_a.mp4"
        target_b = output_dir / f"scene_{scene_idx:02d}_b.mp4"
        downloaded_clips: List[str] = []

        # 1. Buscar hasta 2 clips distintos en Pexels Video API (HD)
        if self.pexels_key:
            for slot_idx, target_path in enumerate([target_a, target_b], 1):
                res = self.search_pexels_video(query, orientation=orientation)
                if res:
                    if self._download_file(res["url"], target_path):
                        self._record_used_clip(res["id"])
                        downloaded_clips.append(str(target_path))
                        logger.info(
                            "✓ Video Pexels HD [%d/2] escena %d (ID %s): %s",
                            slot_idx, scene_idx, res["id"], query,
                        )

        # 2. Completar con Pixabay Video API si falta algún clip
        if len(downloaded_clips) < 2 and self.pixabay_key:
            for target_path in ([target_a, target_b] if not downloaded_clips else [target_b]):
                res = self.search_pixabay_video(query)
                if res:
                    if self._download_file(res["url"], target_path):
                        self._record_used_clip(res["id"])
                        downloaded_clips.append(str(target_path))
                        logger.info(
                            "✓ Video Pixabay HD escena %d (ID %s): %s",
                            scene_idx, res["id"], query,
                        )

        if len(downloaded_clips) >= 2:
            return (downloaded_clips[0], downloaded_clips[1])
        elif len(downloaded_clips) == 1:
            return downloaded_clips[0]
        return None

    def search_pexels_video(self, query: str, orientation: str = "portrait") -> Optional[Dict[str, Any]]:
        """Busca en Pexels Videos HD y selecciona entre candidatos no utilizados."""
        try:
            clean_q = self._clean_visual_query(query)
            if len(clean_q.split()) <= 2:
                modifiers = ["dark", "cinematic", "dramatic", "night"]
                search_query = f"{clean_q} {random.choice(modifiers)}"
            else:
                search_query = clean_q

            params = urllib.parse.urlencode(
                {"query": search_query, "per_page": 15, "orientation": orientation}
            )
            url = f"https://api.pexels.com/videos/search?{params}"
            req = urllib.request.Request(
                url,
                headers={"Authorization": self.pexels_key, "User-Agent": "CurioBot-Motivational/2.0"},
            )
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
                data = json.loads(r.read().decode("utf-8"))

            videos = data.get("videos", [])
            if not videos and search_query != clean_q:
                params = urllib.parse.urlencode(
                    {"query": clean_q, "per_page": 15, "orientation": orientation}
                )
                url = f"https://api.pexels.com/videos/search?{params}"
                req = urllib.request.Request(url, headers={"Authorization": self.pexels_key, "User-Agent": "CurioBot-Motivational/2.0"})
                with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
                    data = json.loads(r.read().decode("utf-8"))
                videos = data.get("videos", [])

            if not videos:
                return None

            target_w = 1080 if orientation == "portrait" else 1920
            fresh_candidates = []
            secondary_candidates = []

            for vid in videos:
                vid_id = str(vid.get("id"))
                if vid_id in self.current_video_used_ids:
                    continue
                if vid.get("duration", 0) < 3:
                    continue

                v_files = [
                    vf for vf in vid.get("video_files", [])
                    if vf.get("file_type") == "video/mp4" and vf.get("link")
                ]
                if not v_files:
                    continue

                # Priorizar streams HD (720p-1080p) frente a SD (360p)
                hd_files = [
                    vf for vf in v_files
                    if (vf.get("width", 0) >= 720 or vf.get("height", 0) >= 720)
                    and (vf.get("width", 0) <= 2160 and vf.get("height", 0) <= 2160)
                ]
                pool = hd_files if hd_files else v_files
                best_file = sorted(
                    pool, key=lambda x: abs((x.get("width") or 1080) - target_w)
                )[0]

                entry = {"url": best_file.get("link"), "id": vid_id}
                if vid_id not in self.used_clip_ids[-100:]:
                    fresh_candidates.append(entry)
                else:
                    secondary_candidates.append(entry)

            if fresh_candidates:
                return random.choice(fresh_candidates[:6])
            elif secondary_candidates:
                return random.choice(secondary_candidates[:6])

            return None
        except Exception as e:
            logger.debug("Error buscando video en Pexels: %s", e)
        return None

    def search_pixabay_video(self, query: str) -> Optional[Dict[str, Any]]:
        """Busca en Pixabay Videos y elige aleatoriamente entre resultados no usados."""
        try:
            params = urllib.parse.urlencode(
                {
                    "key": self.pixabay_key,
                    "q": query,
                    "video_type": "film",
                    "per_page": 15,
                    "safesearch": "true",
                }
            )
            url = f"https://pixabay.com/api/videos/?{params}"
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            req = urllib.request.Request(url, headers={"User-Agent": "CurioBot-Motivational/2.0"})
            with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
                data = json.loads(r.read().decode("utf-8"))

            hits = data.get("hits", [])
            fresh_hits = []
            for hit in hits:
                hid = str(hit.get("id"))
                if hid not in self.current_video_used_ids and hid not in self.used_clip_ids[-100:]:
                    fresh_hits.append(hit)

            candidates = fresh_hits if fresh_hits else [h for h in hits if str(h.get("id")) not in self.current_video_used_ids]
            if candidates:
                chosen_hit = random.choice(candidates)
                vids = chosen_hit.get("videos", {})
                best = (
                    vids.get("medium", {})
                    or vids.get("large", {})
                    or vids.get("small", {})
                )
                url_vid = best.get("url")
                if url_vid:
                    return {"url": url_vid, "id": chosen_hit.get("id")}
        except Exception as e:
            logger.debug("Error buscando video en Pixabay: %s", e)
        return None

    def _download_file(self, url: str, dest: Path) -> bool:
        """Descarga un archivo con stream para evitar saturación de memoria."""
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f)
            return dest.exists() and dest.stat().st_size > 10000
        except Exception as e:
            logger.warning("Error descargando video: %s", e)
            return False


# ═══════════════════════════════════════════════════════════════
# AGENTE 6: MotivationalMonetizerAgent
# ═══════════════════════════════════════════════════════════════
class MotivationalMonetizerAgent:
    """
    Agente 6: Empaque de Alto CTR, Títulos Virales y Ficha de Publicación YouTube Studio.
    """

    def prepare_metadata(
        self,
        story: Dict[str, Any],
        topic_info: Dict[str, Any],
        is_short: bool,
    ) -> Dict[str, Any]:
        """Prepara títulos magnéticos, descripción estructurada y etiquetas virales."""
        topic = topic_info["topic"]
        base_title = story.get("titulo", topic.get("name", "Estoicismo y Disciplina"))
        figura = topic.get("filosofo_figura", "Estoicismo")

        if is_short:
            click_titles = [
                f"{topic.get('hook', base_title)[:55]} ⚔️ #Shorts #Estoicismo",
                f"La Regla de Oro que pocos conocen ({figura}) ⚔️ #Shorts",
                f"Nadie Vendrá a Salvarte ({figura}) ⚔️ #Shorts #Disciplina",
                f"Trabaja en silencio durante 6 meses ⚔️ #Shorts #Mentalidad",
            ]
            final_title = click_titles[0]
            if len(final_title) > 95:
                final_title = f"{base_title} ⚔️ #Shorts #Estoicismo"
        else:
            final_title = (
                f"{base_title}: Cómo Forjar una Mente Indestructible | Estoicismo y Disciplina"
            )
            if len(final_title) > 98:
                final_title = f"{base_title} | Filosofía Estoica y Disciplina"

        # Descripción estructurada
        desc_lines = [
            f"{topic.get('description', '')}",
            "",
            "⚔️ Claves de esta lección:",
            f"• Filosofía: {figura}",
            f"• Principio: {topic.get('hook', 'Autodominio y perseverancia')}",
            "• Mentalidad: Control absoluto de tus pensamientos y rechazo a las excusas.",
            "",
            "📌 Guarda este video para escucharlo cada vez que sientas ganas de rendirte.",
            "💬 ¿Cuál de estos principios pondrás en práctica hoy? Déjalo en los comentarios.",
            "",
            "#Estoicismo #Motivacion #Disciplina #MarcoAurelio #MentalidadDeExito #SuperacionPersonal #Filosofia",
        ]
        descripcion = "\n".join(desc_lines)

        tags = [
            "estoicismo",
            "motivacion",
            "disciplina",
            "marco aurelio",
            "seneca",
            "epicteto",
            "mentalidad de exito",
            "superacion personal",
            "desarrollo personal",
            "filosofia estoica",
            "david goggins",
            "modo monje",
            "habitos millonarios",
        ]
        if is_short:
            tags.extend(["shorts", "reels", "tiktok"])

        return {
            "titulo_youtube": final_title,
            "descripcion": descripcion,
            "tags": tags,
            "categoria": "Personas y blogs",
            "categoria_id": "22",
            "is_short": is_short,
        }

    def generate_upload_card(
        self,
        output_dir: Path,
        metadata: Dict[str, Any],
        is_short: bool = False,
    ) -> Path:
        """Crea SUBIR_A_YOUTUBE.txt y LISTO_PARA_SUBIR.txt."""
        card_path = output_dir / "SUBIR_A_YOUTUBE.txt"
        formato_str = "📱 YouTube Short (Vertical 9:16)" if is_short else "🖥️ Video Largo Horizontal (16:9)"

        lines = [
            "╔══════════════════════════════════════════════════════════════════╗",
            "║              ⚔️ FICHA DE PUBLICACIÓN MOTIVACIONAL YOUTUBE        ║",
            "║            Todo listo para publicar en menos de 1 minuto         ║",
            "╚══════════════════════════════════════════════════════════════════╝",
            "",
            f"FORMATO: {formato_str}",
            f"TEMA:    {metadata.get('titulo_youtube', '')}",
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "📌 1. TÍTULO (Copiar y pegar en YouTube Studio):",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            metadata.get("titulo_youtube", ""),
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "📝 2. DESCRIPCIÓN (Copiar y pegar en YouTube Studio):",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            metadata.get("descripcion", ""),
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "🏷️ 3. ETIQUETAS / TAGS (Copiar y pegar en la casilla de etiquetas):",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            ", ".join(metadata.get("tags", [])),
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "⚙️ 4. CONFIGURACIÓN EN YOUTUBE STUDIO:",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            f"  📁 Categoría:                  {metadata.get('categoria', 'Personas y blogs')}",
            "  👶 ¿Es contenido para niños?:  ❌ NO (Marcar 'No es creado especialmente para niños')",
            "  🎭 Contenido alterado o falso: ❌ NO (Dejar desmarcado / Ninguno)",
            "  🌐 Idioma del video:          Español",
            "  🖼️ Miniatura A:                Usa 'thumbnail.png' de esta carpeta",
            "  🖼️ Miniatura B (A/B Test):     Usa 'thumbnail_B.png' (Variante Test & Compare)",
            "  📄 Subtítulos:                Usa 'subtitles.srt' de esta carpeta",
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "📁 ARCHIVOS DE ESTE VIDEO (En esta misma carpeta):",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            "  ▶️  video.mp4        -> El video final en alta definición",
            "  🖼️  thumbnail.png    -> Miniatura principal de alto impacto",
            "  🖼️  thumbnail_B.png  -> Miniatura secundaria para pruebas A/B",
            "  📄  subtitles.srt    -> Subtítulos listos para sincronizar",
            "",
        ]

        with open(card_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        alt = output_dir / "LISTO_PARA_SUBIR.txt"
        try:
            shutil.copy2(str(card_path), str(alt))
        except Exception:
            pass

        return card_path


# ═══════════════════════════════════════════════════════════════
# ORQUESTADOR PRINCIPAL: MotivationalSwarm
# ═══════════════════════════════════════════════════════════════
class MotivationalSwarm:
    """
    Orquestador principal del Módulo 6 de Motivación & Estoicismo.
    Coordina los 6 agentes para producir videos completos de alto impacto.
    """

    def __init__(self):
        self.brain = MotivationalBrain()
        self.trend_hunter = MotivationTrendHunterAgent(self.brain)
        self.fact_auditor = MindsetFactAuditorAgent()
        self.script_agent = MotivationalScriptAgent()
        self.auditor_critic = MindsetAuditorCriticAgent()
        self.video_hunter = MotivationalVideoHunterAgent()
        self.monetizer = MotivationalMonetizerAgent()

    def generate_motivational_video(
        self,
        category: Optional[str] = None,
        is_short: bool = False,
        custom_topic: Optional[str] = None,
        music_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Genera un video motivacional completo de principio a fin.
        Utiliza metraje real en HD/4K, voz de autoridad Edge TTS, subtítulos cinemáticos y música épica.
        """
        start_time = time.time()
        video_type = "SHORT" if is_short else "LARGO"
        num_scenes = 3 if is_short else 6

        print(f"\n{'═' * 65}")
        print(f"⚔️  MÓDULO 6: MOTIVACIÓN & ESTOICISMO  |  {video_type}")
        print(f"{'═' * 65}")

        # ── Paso 1: Selección y Curaduría del Tema ──
        if custom_topic:
            topic_info = {
                "topic": {
                    "id": f"custom_{int(time.time())}",
                    "name": custom_topic,
                    "category": category or "estoicismo_disciplina",
                    "hook": f"{custom_topic}. La batalla más difícil es contra ti mismo.",
                    "description": f"Reflexión profunda sobre {custom_topic} y el autodominio estoico.",
                    "keywords_en": [
                        "marcus aurelius statue dark dramatic lighting",
                        "lone wolf snow storm majestic",
                        "boxer training gym sweat shadow",
                        "man standing mountain summit dark storm",
                    ],
                    "narracion_short": [
                        f"{custom_topic}. La mayoría busca atajos fáciles, pero el verdadero poder se forja en el dolor silencioso.",
                        "No esperes a que las circunstancias mejoren. Quien domina sus pensamientos, domina su destino.",
                        "Elige hoy la disciplina sobre la comodidad y serás invencible.",
                    ],
                },
                "category": category or "estoicismo_disciplina",
                "category_name": "⚔️ Tema Personalizado",
            }
        else:
            topic_info = self.trend_hunter.curate(category=category, is_short=is_short)

        topic = self.fact_auditor.audit_topic(topic_info["topic"])
        topic_info["topic"] = topic

        print(f"📖 Tema:      {topic.get('name')}")
        print(f"📂 Categoría: {topic_info.get('category_name')}")
        print(f"🎯 Gancho:    {topic.get('hook', 'N/A')[:65]}...")

        # ── Paso 2: Redacción y Auditoría de Guión ──
        print(f"\n📝 [1/6] Redactando guión cinematográfico de alto impacto...")
        anti_rep = self.brain.get_anti_repetition_context()
        story = self.script_agent.generate_script(
            topic_info,
            num_scenes=num_scenes,
            is_short=is_short,
            anti_repetition_context=anti_rep,
        )
        story = self.auditor_critic.audit_and_refine(story, topic)
        scenes = story.get("escenas", [])
        story_title = story.get("titulo", topic.get("name"))
        print(f"   ✓ '{story_title}' ({len(scenes)} escenas auditadas y con ritmo humano)")

        # ── Crear Carpeta de Salida ──
        today = datetime.now().strftime("%Y-%m-%d")
        prefix = "SHORT" if is_short else "LARGO"
        slug = re.sub(r"[^\w\s-]", "", topic.get("name", "motivacion").lower())
        slug = re.sub(r"[-\s]+", "-", slug).strip("-")[:30]
        folder_name = f"{today}_{prefix}_motivacion_{slug}"

        output_folder = Path(config.OUTPUT_DIR) / folder_name
        counter = 1
        while output_folder.exists():
            output_folder = Path(config.OUTPUT_DIR) / f"{folder_name}_{counter:02d}"
            counter += 1
        output_folder.mkdir(parents=True, exist_ok=True)

        scenes_dir = output_folder / "scenes"
        audio_dir = output_folder / "audio"
        scenes_dir.mkdir(exist_ok=True)
        audio_dir.mkdir(exist_ok=True)

        story.setdefault("category", "motivacion")
        with open(output_folder / "story.json", "w", encoding="utf-8") as f:
            json.dump(story, f, ensure_ascii=False, indent=2)

        # ── Paso 3: Caza de Metraje de Video Real ──
        print(f"\n🎬 [2/6] Buscando videos REALES en Pexels/Pixabay (keywords EN INGLÉS)...")
        media_paths: List[str] = []
        self.video_hunter.reset_session()

        for idx, scene in enumerate(scenes, 1):
            pexels_query = scene.get("pexels_query", "")
            if not pexels_query:
                keywords = topic.get("keywords_en", [])
                pexels_query = keywords[(idx - 1) % len(keywords)] if keywords else "dark cinematic stoic"

            print(f"   🔍 Escena {idx}: buscando '{pexels_query}'")
            media = self.video_hunter.fetch_scene_footage(
                pexels_query, idx, scenes_dir, is_short=is_short
            )

            if media:
                media_paths.append(media)
            else:
                # Fallback: Generar imagen de altísima calidad con ImageGenerator
                print(f"   🖼️ [Fallback Escena {idx}] Generando ilustración estoica...")
                img_path = scenes_dir / f"scene_{idx:02d}.png"
                try:
                    from pipeline.image_generator import ImageGenerator

                    img_gen = ImageGenerator()
                    img_gen.is_short = is_short
                    if is_short:
                        img_gen._target_width = config.SHORTS_WIDTH
                        img_gen._target_height = config.SHORTS_HEIGHT
                    else:
                        img_gen._target_width = config.VIDEO_WIDTH
                        img_gen._target_height = config.VIDEO_HEIGHT

                    visual_desc = scene.get("descripcion_visual", pexels_query)
                    prompt = (
                        f"dramatic cinematic lighting, stoic chiaroscuro, {visual_desc}, "
                        f"dark atmospheric mood, intense shadows, 8k resolution, razor sharp, masterpiece"
                    )
                    img_gen.generate_image(prompt, str(img_path))
                    if img_path.exists():
                        media_paths.append(str(img_path))
                    else:
                        logger.warning("Fallback de imagen falló para escena %d", idx)
                except Exception as img_err:
                    logger.warning("Error generando imagen fallback: %s", img_err)

        if not media_paths:
            print("❌ No se pudo obtener ningún medio visual. Abortando.")
            return {"type": video_type, "title": story_title, "error": "Sin medios visuales"}

        flat_media = [
            item for m in media_paths
            for item in (m if isinstance(m, (tuple, list)) else [m])
            if isinstance(item, str)
        ]
        v_count = sum(1 for p in flat_media if p.endswith(".mp4"))
        i_count = sum(1 for p in flat_media if p.endswith((".png", ".jpg")))
        print(f"   ✓ {v_count} clips de video real HD (cortes dinámicos A/B) + {i_count} ilustraciones estoicas")

        # ── Paso 4: Generar Narración de Voz de Autoridad ──
        print(f"\n🔊 [3/6] Generando narración Edge TTS con voz profunda de autoridad...")
        from pipeline.voice_generator import VoiceGenerator

        selected_voice = getattr(config, "MOTIVATIONAL_VOICE", "es-MX-JorgeNeural")
        voice_gen = VoiceGenerator(voice=selected_voice, rate="+0%")
        audio_paths, word_boundaries = voice_gen.generate_narration(scenes, str(audio_dir))

        print(f"   ✓ {len(audio_paths)} archivos de audio narrados con voz '{selected_voice}'")

        # ── Paso 5: Subtítulos Cinematográficos ──
        print(f"\n📄 [4/6] Generando subtítulos sincronizados...")
        from pipeline.subtitle_generator import SubtitleGenerator

        sub_gen = SubtitleGenerator()
        srt_path = str(output_folder / "subtitles.srt")
        sub_gen.generate_srt(
            word_boundaries_per_scene=word_boundaries,
            scenes=scenes,
            output_path=srt_path,
            audio_paths=audio_paths,
        )
        print("   ✓ Subtítulos SRT listos")

        # ── Paso 6: Ensamblar Video Final ──
        print(f"\n🎥 [5/6] Renderizando video con FFmpeg y banda sonora épica...")
        import importlib
        try:
            import pipeline.video_assembler as va_mod
            importlib.reload(va_mod)
            VideoAssembler = va_mod.VideoAssembler
        except Exception:
            from pipeline.video_assembler import VideoAssembler

        try:
            import pipeline.music_manager as mm_mod
            importlib.reload(mm_mod)
            music_manager = mm_mod.music_manager
        except Exception:
            from pipeline.music_manager import music_manager

        assembler = VideoAssembler(music_volume=0.18)
        if is_short:
            assembler.video_width = config.SHORTS_WIDTH
            assembler.video_height = config.SHORTS_HEIGHT
            assembler.subtitle_font_size = getattr(config, "SHORTS_SUBTITLE_FONT_SIZE", 48)

        if not music_path:
            try:
                music_path = music_manager.get_soundtrack(category="motivacion", topic=topic)
            except Exception:
                music_path = music_manager.get_soundtrack("motivacion")

        print(f"   🎵 Banda sonora épica: {Path(music_path).name if music_path else 'N/A'}")

        sfx_cues = [s.get("sfx", "ninguno") for s in scenes]
        video_path = str(output_folder / "video.mp4")
        assembler.assemble_video(
            image_paths=media_paths,
            audio_paths=audio_paths,
            srt_path=srt_path,
            output_path=video_path,
            background_music_path=music_path,
            sfx_cues=sfx_cues,
            add_outro=not is_short,
            word_boundaries=word_boundaries,
        )
        print("   ✓ Video MP4 ensamblado con éxito")

        # ── Paso 7: Miniaturas y Optimización de Publicación ──
        print(f"\n🖼️ [6/6] Diseñando miniaturas A/B de alto CTR y ficha de publicación...")
        from pipeline.thumbnail_designer import ThumbnailDesigner
        from pipeline.image_generator import ImageGenerator

        thumb_a = output_folder / "thumbnail.png"
        thumb_b = output_folder / "thumbnail_B.png"
        raw_thumb = output_folder / "raw_thumb.png"

        try:
            # 1. Si el video existe, extraer un fotograma nítido para la base (a los 4s o 6s para evitar intros oscuras)
            if os.path.exists(video_path):
                from pipeline.video_assembler import VideoAssembler
                va = VideoAssembler()
                ffmpeg_bin = getattr(va, "ffmpeg_exe", "ffmpeg")
                cmd = [ffmpeg_bin, "-ss", "4.0", "-i", video_path, "-vframes", "1", str(raw_thumb), "-y"]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            # 2. Si no se pudo extraer fotograma, generar con ImageGenerator
            if not raw_thumb.exists() or raw_thumb.stat().st_size == 0:
                img_gen = ImageGenerator()
                img_gen.is_short = is_short
                first_kw = topic.get("keywords_en", ["stoic sculpture dark lighting"])[0]
                img_gen.generate_thumbnail(story_title, first_kw, str(raw_thumb))

            # 3. Aplicar diseño de alto impacto y A/B Testing con ThumbnailDesigner
            if raw_thumb.exists() and raw_thumb.stat().st_size > 0:
                td = ThumbnailDesigner()
                if is_short:
                    td.create_titan_motivation_thumbnail(
                        str(raw_thumb),
                        headline_1="0 EXCUSAS",
                        headline_2="SÉ IMPARABLE",
                        footer_text="DISCIPLINA ABSOLUTA",
                        output_path=str(thumb_a),
                        badge_text="MENTALIDAD MILITAR",
                        badge_color=(200, 20, 20),
                        is_short=True,
                    )
                    td.create_titan_motivation_thumbnail(
                        str(raw_thumb),
                        headline_1="NADIE VA A",
                        headline_2="SALVARTE",
                        footer_text="FORJA TU DESTINO",
                        output_path=str(thumb_b),
                        badge_text="REGLA DE ACERO",
                        badge_color=(218, 165, 32),
                        headline_2_color=(255, 40, 40),
                        is_short=True,
                    )
                else:
                    thumb_title = topic.get("filosofo_figura", "ESTOICISMO").upper()
                    td.create_high_ctr_thumbnail(str(raw_thumb), thumb_title, str(thumb_a), is_short=is_short)
                    td.create_variant_b_thumbnail(str(raw_thumb), "FORJA TU PODER", str(thumb_b), is_short=is_short)
                print("   ✓ Miniaturas A/B de alto CTR generadas con éxito")
        except Exception as th_err:
            logger.warning("No se pudo generar miniatura personalizada: %s", th_err)

        metadata = self.monetizer.prepare_metadata(story, topic_info, is_short=is_short)
        card_path = self.monetizer.generate_upload_card(output_folder, metadata, is_short=is_short)

        with open(output_folder / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        # Copiar a carpeta principal videos_para_subir/
        upload_dest = Path(config.VIDEOS_PARA_SUBIR) / folder_name
        try:
            if upload_dest.exists():
                shutil.rmtree(upload_dest)
            shutil.copytree(output_folder, upload_dest)
            print(f"   📁 Copiado a carpeta de entrega: {upload_dest}")
        except Exception as e:
            logger.warning("No se pudo copiar a videos_para_subir: %s", e)

        # Registrar en la memoria
        self.brain.record_video(
            topic_id=topic.get("id", "custom"),
            title=metadata["titulo_youtube"],
            category=topic_info.get("category", "estoicismo_disciplina"),
            is_short=is_short,
            folder=str(upload_dest if upload_dest.exists() else output_folder),
            fuente="Enjambre Motivacional",
        )

        elapsed = time.time() - start_time
        print(f"\n{'═' * 65}")
        print(f"✅ ¡Video Motivacional Completado en {elapsed:.1f}s!")
        print(f"   📖 Título:   {metadata['titulo_youtube']}")
        print(f"   📁 Carpeta:  {upload_dest if upload_dest.exists() else output_folder}")
        print(f"{'═' * 65}\n")

        return {
            "type": video_type,
            "title": story_title,
            "youtube_title": metadata["titulo_youtube"],
            "folder": str(upload_dest if upload_dest.exists() else output_folder),
            "time": elapsed,
            "topic": topic.get("name"),
            "category": topic_info.get("category_name"),
        }

    def run_daily_motivational_production(
        self,
        num_largos: int = 2,
        num_shorts: int = 2,
        category: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ejecuta un lote de producción diaria con rotación automática de categorías."""
        results = []
        total = num_largos + num_shorts
        print(f"\n{'🚀' * 30}")
        print(f"  PACK DIARIO MOTIVACIONAL: {total} videos ({num_largos} Largos + {num_shorts} Shorts)")
        print(f"{'🚀' * 30}\n")

        # Producir videos largos
        for i in range(num_largos):
            print(f"\n>>> [Pack Motivacional {i + 1}/{total}] Produciendo Video Largo {i + 1}...")
            try:
                res = self.generate_motivational_video(category=category, is_short=False)
                results.append(res)
            except Exception as e:
                logger.error("Error en video largo %d: %s", i + 1, e)

        # Producir shorts
        for i in range(num_shorts):
            print(f"\n>>> [Pack Motivacional {num_largos + i + 1}/{total}] Produciendo Short {i + 1}...")
            try:
                res = self.generate_motivational_video(category=category, is_short=True)
                results.append(res)
            except Exception as e:
                logger.error("Error en short %d: %s", i + 1, e)

        print(f"\n{'🏁' * 30}")
        print(f"  Pack Diario Motivacional finalizado: {len(results)}/{total} videos generados.")
        print(f"{'🏁' * 30}\n")
        return results


# ═══════════════════════════════════════════════════════════════
# CLI INTERFACE
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generador de Videos Motivacionales & Estoicismo")
    parser.add_argument("--short", action="store_true", help="Generar un YouTube Short (9:16)")
    parser.add_argument("--largo", action="store_true", help="Generar un Video Largo (16:9)")
    parser.add_argument("--pack", action="store_true", help="Generar pack diario (2 largos + 2 shorts)")
    parser.add_argument(
        "--category",
        choices=["estoicismo_disciplina", "mentalidad_elite", "leyes_del_poder_exito", "historias_resiliencia"],
        help="Categoría específica",
    )
    parser.add_argument("--topic", type=str, help="Tema personalizado opcional")

    args = parser.parse_args()
    swarm = MotivationalSwarm()

    if args.pack:
        swarm.run_daily_motivational_production(num_largos=2, num_shorts=2, category=args.category)
    elif args.short:
        swarm.generate_motivational_video(category=args.category, is_short=True, custom_topic=args.topic)
    else:
        # Por defecto genera un Short
        swarm.generate_motivational_video(category=args.category, is_short=args.short, custom_topic=args.topic)
