"""
Módulo 4: Viajes, Hoteles y Destinos Secretos — TravelSwarm.

Pipeline completo con 6 agentes especializados para generar videos de viajes
con metraje REAL de Pexels/Pixabay (NO imágenes estáticas).

100% independiente del Módulo 1 (Ciencia & Misterios).
100% Gratuito • 0 Créditos de API de Pago • Cero Menciones de IA.

Agentes:
1. TravelCuratorAgent — Selección inteligente de destinos con anti-repetición
2. TravelScriptAgent — Guiones cinematográficos con pexels_query EN INGLÉS
3. CinematicVideoHunterAgent — Descarga múltiples clips REALES de Pexels/Pixabay
4. TravelVoiceAgent — Narración Edge TTS
5. TravelMonetizerAgent — SEO + SUBIR_A_YOUTUBE.txt sin IA
6. N8nSkillIntegration — Workflow n8n exportable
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

logger = logging.getLogger("CurioBot.TravelSwarm")


# ═══════════════════════════════════════════════════════════════
# TRAVEL BRAIN — Cerebro Anti-Repetición para Viajes
# ═══════════════════════════════════════════════════════════════
class TravelBrain:
    """
    Cerebro de memoria persistente para el módulo de viajes.
    Evita duplicar destinos, rota categorías y registra todo.
    """

    MEMORY_FILE = Path(config.BASE_DIR) / "data" / "travel_memory.json"

    def __init__(self):
        self.memory = self._load_memory()
        self.destinations = self._load_destinations()

    def _load_memory(self) -> dict:
        if self.MEMORY_FILE.exists():
            try:
                with open(self.MEMORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "destinos_usados": {},
            "categorias_usadas": {},
            "videos_generados": [],
            "total_videos": 0,
            "temas_recientes": [],
        }

    def _save_memory(self) -> None:
        self.MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(self.MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self.memory, f, ensure_ascii=False, indent=2)

    def _load_destinations(self) -> dict:
        dest_file = Path(config.BASE_DIR) / "data" / "travel_destinations.json"
        if dest_file.exists():
            try:
                with open(dest_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error("Error cargando destinos: %s", e)
        return {"hoteles_lujo": [], "destinos_secretos": [], "guias_viaje": []}

    def select_next_category(self) -> str:
        """Rota inteligentemente entre las 3 categorías de viajes."""
        cats = list(self.destinations.keys())
        if not cats:
            return "destinos_secretos"
        used = self.memory.get("categorias_usadas", {})
        min_use = min((used.get(c, 0) for c in cats), default=0)
        least_used = [c for c in cats if used.get(c, 0) == min_use]
        return random.choice(least_used)

    def select_destination(self, category: Optional[str] = None) -> Tuple[dict, str]:
        """Selecciona el destino menos usado de una categoría."""
        if category is None:
            category = self.select_next_category()

        dests = self.destinations.get(category, [])
        if not dests:
            # Fallback a cualquier categoría con destinos
            for cat, cat_dests in self.destinations.items():
                if cat_dests:
                    dests = cat_dests
                    category = cat
                    break

        if not dests:
            return {
                "name": "Destino Desconocido",
                "country": "Mundo",
                "description": "Un lugar misterioso por descubrir",
                "keywords_en": ["travel destination beautiful landscape"],
                "hook": "¿Conoces este destino secreto?",
                "escenarios": ["paisaje impresionante"],
            }, category

        used = self.memory.get("destinos_usados", {})
        min_uses = min((used.get(d["name"], 0) for d in dests), default=0)
        candidates = [d for d in dests if used.get(d["name"], 0) == min_uses]

        if not candidates:
            candidates = dests

        return random.choice(candidates), category

    def record_video(
        self,
        destination_name: str,
        title: str,
        category: str,
        is_short: bool,
    ) -> None:
        """Registra un video generado en la memoria persistente."""
        self.memory["destinos_usados"][destination_name] = (
            self.memory["destinos_usados"].get(destination_name, 0) + 1
        )
        self.memory["categorias_usadas"][category] = (
            self.memory["categorias_usadas"].get(category, 0) + 1
        )

        registro = {
            "destination": destination_name,
            "title": title,
            "category": category,
            "is_short": is_short,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.memory["videos_generados"].append(registro)
        self.memory["total_videos"] = len(self.memory["videos_generados"])

        if destination_name not in self.memory["temas_recientes"]:
            self.memory["temas_recientes"].append(destination_name)
        if len(self.memory["temas_recientes"]) > 40:
            self.memory["temas_recientes"] = self.memory["temas_recientes"][-40:]

        # Limitar historial a últimos 200
        if len(self.memory["videos_generados"]) > 200:
            self.memory["videos_generados"] = self.memory["videos_generados"][-200:]

        self._save_memory()
        logger.info("TravelBrain: Registrado '%s' (Total: %d)", title, self.memory["total_videos"])

    def get_anti_repetition_context(self) -> str:
        """Genera contexto anti-repetición para el prompt de Gemini."""
        recientes = self.memory.get("temas_recientes", [])[-10:]
        if not recientes:
            return "Este es el primer video de viajes del canal. Hazlo espectacular."
        return (
            "REGLAS DE NO REPETICIÓN PARA VIAJES:\n"
            f"- Destinos recientes: {', '.join(recientes)}\n"
            "Crea un guión COMPLETAMENTE DIFERENTE a los anteriores."
        )


# ═══════════════════════════════════════════════════════════════
# AGENTE 1: TravelCuratorAgent
# ═══════════════════════════════════════════════════════════════
class TravelCuratorAgent:
    """Selecciona destinos de forma inteligente con rotación y anti-repetición."""

    def __init__(self, brain: TravelBrain):
        self.brain = brain

    def curate(self, category: Optional[str] = None, is_short: bool = False) -> dict:
        dest, cat = self.brain.select_destination(category)
        cat_names = {
            "hoteles_lujo": "Hoteles de Lujo",
            "destinos_secretos": "Destinos Secretos",
            "guias_viaje": "Guías de Viaje",
        }
        tipo_str = (
            "un YouTube Short vertical impactante de 45 segundos con hook demoledor"
            if is_short
            else "un documental de viajes cinematográfico de 6 escenas"
        )
        return {
            "destination": dest,
            "category": cat,
            "category_name": cat_names.get(cat, cat),
            "tema_completo": (
                f"Documental de viajes sobre {dest['name']}, {dest['country']}: "
                f"{dest['description']}. Formato: {tipo_str}."
            ),
            "protagonista": dest["name"],
            "hook": dest.get("hook", ""),
            "keywords_en": dest.get("keywords_en", []),
            "escenarios": dest.get("escenarios", []),
            "is_short": is_short,
            "tipo": "short" if is_short else "largo",
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE 2: TravelScriptAgent
# ═══════════════════════════════════════════════════════════════
class TravelScriptAgent:
    """
    Genera guiones cinematográficos de viajes con Gemini.
    Cada escena incluye un pexels_query EN INGLÉS para buscar video real.
    Patrón copiado de ShortGPT: separar narración de query de búsqueda.
    """

    def generate_script(
        self, topic_info: dict, num_scenes: int = 6
    ) -> dict:
        destination = topic_info["destination"]
        is_short = topic_info.get("is_short", False)

        # Intentar con Gemini; si falla, usar plantilla local
        try:
            return self._generate_with_gemini(topic_info, num_scenes)
        except Exception as e:
            logger.warning("Gemini no disponible para guión de viajes, usando plantilla: %s", e)
            return self._generate_template(topic_info, num_scenes)

    def _generate_with_gemini(self, topic_info: dict, num_scenes: int) -> dict:
        import google.generativeai as genai

        genai.configure(api_key=config.get_active_gemini_key(), transport="rest")

        destination = topic_info["destination"]
        is_short = topic_info.get("is_short", False)
        hook = destination.get("hook", "")
        anti_rep = ""
        # Intentar obtener contexto anti-repetición si hay brain disponible
        keywords_hint = ", ".join(destination.get("keywords_en", [])[:4])

        formato = (
            "YouTube Short vertical de máximo 50 segundos con 3 escenas DENSAS EN CONTENIDO.\n"
            "REGLAS OBLIGATORIAS PARA SHORTS:\n"
            "- El short debe tratar UN SOLO aspecto muy específico del destino (ej: un hotel concreto, un dato impactante, una curiosidad visual)\n"
            "- PROHIBIDO hacer introducciones vacías tipo 'en este video vas a conocer...' o 'prepárate para descubrir...'\n"
            "- Cada escena DEBE contener datos reales: números, precios, medidas, años, comparaciones\n"
            "- El hook de los primeros 3 segundos debe ser un DATO IMPACTANTE, no una pregunta genérica\n"
            "- Ejemplo CORRECTO: 'Este hotel en Dubai tiene suites de 25.000 dólares la noche con jacuzzis de oro'\n"
            "- Ejemplo INCORRECTO: 'Hoy vamos a descubrir los secretos de Dubai'\n"
            "- NO pedir suscripciones, NO decir 'en el próximo video', NO prometer contenido futuro\n"
            "- El short ENTREGA contenido completo, no es un tráiler"
            if is_short
            else "Documental de viajes completo con 6 escenas cinematográficas. "
            "Narración profunda y evocadora estilo National Geographic. "
            "Cada escena explora un aspecto diferente del destino con datos reales y curiosidades."
        )

        escenarios_str = ", ".join(destination.get("escenarios", [])[:4])

        prompt = f"""Eres un guionista experto en documentales de viajes estilo National Geographic y Lonely Planet.

DESTINO: {destination['name']}, {destination['country']}
DESCRIPCIÓN: {destination['description']}
FORMATO: {formato}
HOOK SUGERIDO: {hook}
ESCENARIOS VISUALES REALES DEL DESTINO: {escenarios_str}
KEYWORDS DE REFERENCIA (inglés): {keywords_hint}

Genera un guión cinematográfico para un video de viajes en ESPAÑOL.

REGLAS ESTRICTAS DE CONTENIDO:
1. Narración en ESPAÑOL, con DATOS REALES: cifras, años, precios, medidas, comparaciones concretas
2. NUNCA mencionar inteligencia artificial, IA, algoritmos ni nada técnico
3. PROHIBIDO frases vacías como "vamos a descubrir", "prepárate", "en este video verás" — ve DIRECTO al dato
4. Cada escena describe EXACTAMENTE lo que se ve en pantalla y lo explica con hechos reales
5. El pexels_query de cada escena DEBE incluir el NOMBRE DEL DESTINO + sustantivos visuales concretos EN INGLÉS
6. NO repetir las mismas palabras entre escenas — cada escena usa vocabulario diferente
7. La narración debe describir lo que el espectador VE: colores, texturas, dimensiones, detalles concretos

REGLAS DE BÚSQUEDA VISUAL (pexels_query):
- SIEMPRE incluir el nombre del lugar real (ej: "Maldives", "Santorini", "Dubai")
- Usar sustantivos concretos y filmables (ej: "overwater villa", "blue dome church", "golden sand dunes")
- NUNCA usar abstracciones (ej: "beautiful place", "amazing view", "travel destination")
- Ejemplo bueno: "Santorini Oia white buildings blue dome sunset"
- Ejemplo malo: "beautiful Greek island"

Responde SOLO con JSON válido (sin comentarios, sin markdown):
{{
  "titulo": "título impactante y específico del video en español",
  "estilo_maestro": "estilo visual dominante",
  "escenas": [
    {{
      "numero": 1,
      "texto": "narración en español con datos reales y descripciones visuales concretas (2-4 frases)",
      "descripcion_visual": "descripción exacta de lo que se muestra en pantalla",
      "pexels_query": "NOMBRE_DESTINO + 3-4 sustantivos visuales EN INGLÉS",
      "sfx": "efecto de sonido concreto (ej: ocean waves, city traffic, birds chirping)"
    }}
  ]
}}

Genera exactamente {num_scenes} escenas."""

        all_keys = config.get_all_gemini_keys()
        if not all_keys:
            raise RuntimeError("Sin clave Gemini activa")

        total_keys = len(all_keys)
        model_candidates = ["models/gemini-flash-latest", "models/gemini-3.5-flash-lite"]

        for key_attempt in range(total_keys):
            active_key = config.get_active_gemini_key()
            try:
                genai.configure(api_key=active_key, transport="rest")
            except Exception:
                pass

            key_failed_429 = False
            for current_model in model_candidates:
                try:
                    model = genai.GenerativeModel(
                        current_model,
                        generation_config={
                            "temperature": 0.8,
                            "response_mime_type": "application/json",
                        }
                    )
                    response = model.generate_content(prompt, request_options={"timeout": 35})
                    if response and response.text:
                        text = response.text.strip()
                        text = re.sub(r"^```(?:json)?\s*", "", text)
                        text = re.sub(r"\s*```$", "", text)
                        data = json.loads(text)
                        scenes = data.get("escenas", [])
                        if len(scenes) >= 2:
                            keywords = destination.get("keywords_en", [])
                            for i, scene in enumerate(scenes):
                                if "narracion" in scene and "texto" not in scene:
                                    scene["texto"] = scene["narracion"]
                                if not scene.get("pexels_query") and keywords:
                                    scene["pexels_query"] = keywords[i % len(keywords)]
                                if not scene.get("numero"):
                                    scene["numero"] = i + 1
                            logger.info("Guión de viajes generado exitosamente con %s (Clave #%d): '%s'", current_model, key_attempt + 1, data.get("titulo", ""))
                            return data
                except Exception as e:
                    err_str = str(e)
                    if any(w in err_str.lower() for w in ["429", "quota", "perday", "resourceexhausted", "limit"]):
                        logger.warning("Clave Gemini #%d agotada en cuota (429). Rotando automáticamente...", key_attempt + 1)
                        if hasattr(config, "rotate_gemini_key"):
                            config.rotate_gemini_key()
                        key_failed_429 = True
                        break

            if not key_failed_429 and key_attempt < total_keys - 1:
                if hasattr(config, "rotate_gemini_key"):
                    config.rotate_gemini_key()

        raise RuntimeError(f"Todas las claves de Gemini ({total_keys} claves) agotaron su cuota.")

    def _generate_template(self, topic_info: dict, num_scenes: int) -> dict:
        """
        Generador de Guiones de Alta Retención Humana (0 Créditos API).
        Utiliza narrativas artesanales con ritmo cinematográfico, datos reales y cero frases mecánicas.
        """
        destination = topic_info["destination"]
        name = destination.get("name", "")
        country = destination.get("country", "")
        desc = destination.get("description", "")
        hook = destination.get("hook", f"Esto es lo más impresionante de {name}.")
        keywords = destination.get("keywords_en", [f"{name} landscape aerial 4k"])
        escenarios = destination.get("escenarios", [])
        short_name = name.split(" - ")[0].split(",")[0].strip()

        # Si el destino ya tiene un guion cinematográfico humano pre-escrito en el banco, USARLO DIRECTAMENTE
        narr_short = destination.get("narracion_short")
        if narr_short and num_scenes <= 3:
            scenes = []
            for idx, s in enumerate(narr_short[:3], start=1):
                pq = s.get("query", "")
                if short_name.lower().split()[0] not in pq.lower():
                    pq = f"{short_name.split()[0]} {pq}"
                scenes.append({
                    "numero": idx,
                    "texto": s["texto"],
                    "descripcion_visual": s.get("vis", short_name),
                    "pexels_query": pq,
                    "sfx": "whoosh" if idx == 1 else "ambient",
                })
            return {
                "titulo": hook.rstrip(".?!") if len(hook) < 70 else f"Los Secretos de {short_name}",
                "estilo_maestro": f"documental cinematográfico de {country}",
                "escenas": scenes,
            }

        if num_scenes <= 3:
            scenes = self._build_short_scenes(
                short_name, country, desc, hook, keywords, escenarios, topic_info.get("category", "")
            )
        else:
            scenes = self._build_long_scenes(
                short_name, country, desc, hook, keywords, escenarios, topic_info.get("category", ""), num_scenes
            )

        return {
            "titulo": hook.rstrip(".?!") if len(hook) < 70 else f"Lo Más Impresionante de {short_name}, {country}",
            "estilo_maestro": f"documental cinematográfico de {country}",
            "escenas": scenes,
        }

    def _build_short_scenes(
        self, name, country, desc, hook, keywords, escenarios, category
    ) -> list:
        """Construye 3 escenas con narrativa envolvente para shorts (0 frases robóticas)."""
        esc = escenarios if len(escenarios) >= 3 else [desc, desc, desc]
        location_str = name if (name.lower() == country.lower() or country.lower() in name.lower()) else f"{name}, {country}"

        hook_clean = hook.strip()
        if not hook_clean.endswith((".", "!", "?")):
            hook_clean += "."

        # Narrativa pura sin 'Estás viendo' ni 'En este video'
        scene1_text = f"{hook_clean} En {location_str}, este lugar desafía la imaginación de cualquiera que lo visite."
        scene2_text = f"{desc.rstrip('.')}. Cada rincón guarda una atmósfera que ninguna fotografía convencional puede transmitir."
        scene3_text = f"Un destino que parece sacado de otro planeta y permanece grabado en la memoria para siempre. ¿Te atreverías a viajar hasta aquí?"

        queries = []
        for i, kw in enumerate(keywords[:3]):
            if name.lower().split()[0] not in kw.lower():
                kw = f"{name.split()[0]} {kw}"
            queries.append(kw)
        while len(queries) < 3:
            queries.append(f"{name} {country} landscape aerial 4k")

        return [
            {"numero": 1, "texto": scene1_text, "descripcion_visual": esc[0], "pexels_query": queries[0], "sfx": "whoosh"},
            {"numero": 2, "texto": scene2_text, "descripcion_visual": esc[1] if len(esc) > 1 else name, "pexels_query": queries[1], "sfx": "ambient"},
            {"numero": 3, "texto": scene3_text, "descripcion_visual": esc[2] if len(esc) > 2 else name, "pexels_query": queries[2], "sfx": "ambient"},
        ]

    def _build_long_scenes(
        self, name, country, desc, hook, keywords, escenarios, category, num_scenes
    ) -> list:
        """Construye 6 escenas con narrativa documental humana progresiva (0 fórmulas robóticas)."""
        esc = escenarios[:]
        while len(esc) < num_scenes:
            esc.append(f"paisaje de {name}, {country}")

        hook_punct = hook.strip()
        if hook_punct and not hook_punct.endswith((".", "!", "?")):
            hook_punct += "."

        location_str = name if (name.lower() == country.lower() or country.lower() in name.lower()) else f"{name}, {country}"

        narration_slots = [
            f"{hook_punct} En {location_str}, este enclave parece desafiar la lógica de nuestro propio planeta.",
            f"{desc.rstrip('.')}. Cada sendero y formación aquí esconde siglos de historia geológica y cultural intacta.",
            f"La atmósfera que se respira en {esc[1]} genera un silencio magnético que conmueve a todo explorador.",
            f"Lejos de las rutas de turismo masivo, {esc[2]} guarda historias de viajeros fascinados por su belleza salvaje.",
            f"Con vistas panorámicas inolvidables y una energía única, este lugar permanece como un secreto sagrado.",
            f"{location_str} es mucho más que un destino en el mapa; es una experiencia que redefine el sentido de viajar."
        ]

        scenes = []
        for i in range(num_scenes):
            texto = narration_slots[i] if i < len(narration_slots) else narration_slots[-1]

            if i < len(keywords):
                pq = keywords[i]
                if name.lower().split()[0] not in pq.lower():
                    pq = f"{name.split()[0]} {pq}"
            else:
                pq = f"{name} {country} {esc[i]} 4k"

            scenes.append({
                "numero": i + 1,
                "texto": texto,
                "descripcion_visual": esc[i] if i < len(esc) else name,
                "pexels_query": pq,
                "sfx": "whoosh" if i == 0 else "ambient",
            })

        return scenes

    def generate_aesthetic_script(self, destination: dict) -> dict:
        """
        Genera guión, metadatos y planos para un Spot Turístico Publicitario Multi-Toma sin voz.
        Muestra 5-6 partes y perspectivas diferentes del sitio (vistas panorámicas, calles/arquitectura,
        naturaleza/playas, gastronomía/terrazas y atardecer mágico) como un anuncio turístico profesional.
        """
        dest_name = destination.get("name", "Destino Secreto").split(" - ")[0].strip()
        country = destination.get("country", "").strip()
        desc = destination.get("description", "")
        keywords = destination.get("keywords_en", ["travel destination beautiful landscape"])

        # Intentar con Gemini para generar copy publicitario y tomas ultra-variadas
        try:
            import google.generativeai as genai
            genai.configure(api_key=config.get_active_gemini_key(), transport="rest")
            model = genai.GenerativeModel(getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest"))
            prompt = f"""Actúa como el director creativo de una prestigiosa agencia de publicidad turística internacional (estilo spots comerciales de National Geographic Travel, BeautifulDestinations y Visit Dubai).
Crea la ficha para un SPOT TURÍSTICO PUBLICITARIO de 18-20 segundos sin voz sobre: {dest_name}, {country}.
Descripción del lugar: {desc}.

REGLAS OBLIGATORIAS:
1. SIN VOZ EN OFF (CERO LOCUCIÓN). La experiencia es puramente visual y musical, como un anuncio de televisión de alta gama.
2. TÍTULO VIRAL: Atractivo y comercial con emojis (ej: "Descubre {dest_name}: El Secreto Mejor Guardado de {country} ✨ #Shorts #Viajes").
3. BADGE DE UBICACIÓN: Texto limpio para el rótulo superior (ej: "📍 {dest_name}, {country}").
4. CAPTION: Copy publicitario y poético de 3 párrafos para YouTube/Instagram + llamada a la acción ("Guarda este destino 📌") + 10 hashtags virales.
5. DEBE MOSTRAR EXACTAMENTE 5 O 6 PARTES DIFERENTES DEL SITIO para que parezca un recorrido turístico completo. Cada plano debe tener:
   - "part_num": número correlativo (1 a 6).
   - "label": categoría en mayúsculas (ej: "VISTAS PANORÁMICAS", "CALLES & ARQUITECTURA", "AGUAS CRISTALINAS", "TERRAZAS & GASTRONOMÍA", "ATARDECER MÁGICO", "¿CUÁNDO VIAJAMOS?").
   - "detail": frase corta y atractiva de esa parte (máximo 45 caracteres, ej: "Panorámica infinita sobre el mar", "Paseo por las calles empedradas", "Sabores locales y terrazas de ensueño", "El atardecer más mágico del viaje").
   - "query": 3 a 5 palabras clave precisas EN INGLÉS para buscar ese video específico en Pexels (ej: "{dest_name} aerial view drone sea", "{dest_name} historic streets walking architecture", "{dest_name} beach turquoise water landscape", "{dest_name} outdoor terrace restaurant dining", "{dest_name} sunset golden hour balcony view").
   - "duration": duración entre 3.0 y 3.5 segundos.

RESPONDE EXCLUSIVAMENTE CON ESTE OBJETO JSON:
{{
  "titulo": "Título de anuncio publicitario",
  "location_badge": "📍 {dest_name}, {country}",
  "caption": "Copy publicitario poético + llamado a la acción + hashtags",
  "tags": ["travel", "slow travel", "viajes", "turismo", "{dest_name.lower()}"],
  "shots": [
    {{"part_num": 1, "label": "VISTAS PANORÁMICAS", "detail": "Panorámica aérea y horizonte infinito", "query": "{dest_name} aerial drone view scenic", "duration": 3.5}},
    {{"part_num": 2, "label": "CASCO HISTÓRICO & CALLES", "detail": "Rincones mágicos y arquitectura típica", "query": "{dest_name} historic streets architecture village walking", "duration": 3.3}},
    {{"part_num": 3, "label": "NATURALEZA & MAR", "detail": "Aguas cristalinas y paisajes insolvidables", "query": "{dest_name} beach turquoise water nature landscape", "duration": 3.3}},
    {{"part_num": 4, "label": "TERRAZAS & GASTRONOMÍA", "detail": "Sabores únicos y terrazas con vistas", "query": "{dest_name} luxury restaurant terrace outdoor dining view", "duration": 3.3}},
    {{"part_num": 5, "label": "ATARDECER MÁGICO", "detail": "La hora dorada más espectacular", "query": "{dest_name} sunset golden hour balcony sea", "duration": 3.4}},
    {{"part_num": 6, "label": "¿CUÁNDO VIAJAMOS?", "detail": "Guarda este rincón para tu próxima escapada 📌", "query": "{dest_name} luxury travel vacation resort scenic", "duration": 3.0}}
  ]
}}"""
            res = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json", "temperature": 0.7},
                request_options={"timeout": 10},
            )
            data = json.loads(res.text.strip())
            if data.get("shots") and len(data["shots"]) >= 4:
                return data
        except Exception as e:
            logger.warning("Gemini no disponible para script publicitario: %s. Usando plantilla artesanal.", e)

        # Plantilla artesanal rica con 6 planos temáticos diferentes del destino
        flag = "🇮🇹" if "italia" in country.lower() else ("🇬🇷" if "grecia" in country.lower() else ("🇨🇭" if "suiza" in country.lower() else ("🇪🇸" if "españa" in country.lower() else "✨")))
        title = f"Descubre {dest_name}: El Paraíso Oculto de {country} {flag} #Shorts #Viajes"
        badge = f"📍 {dest_name}, {country}" if country else f"📍 {dest_name}"
        caption = (
            f"Descubre {dest_name}, uno de los rincones más fascinantes y exclusivos de {country}. {flag}\n\n"
            f"Desde sus impresionantes vistas panorámicas y calles con historia, hasta sus terrazas gastronómicas y aguas cristalinas, este lugar redefine el arte de viajar.\n\n"
            f"¿A quién llevarías a este destino de ensueño? Etiquétalo en los comentarios y guarda este video para tu próxima escapada. 📌✈️\n\n"
            f"#{dest_name.replace(' ', '')} #Visit{dest_name.replace(' ', '')} #TravelAesthetic #TurismoDeLujo #Viajes #SpotTuristico #TravelInspo"
        )
        return {
            "titulo": title,
            "location_badge": badge,
            "caption": caption,
            "tags": ["travel", "turismo", "viajes", "spot publicitario", dest_name.lower(), country.lower(), "reels", "travelgram"],
            "shots": [
                {
                    "part_num": 1,
                    "label": "VISTAS PANORÁMICAS",
                    "detail": "Vista aérea y horizonte infinito",
                    "query": f"{dest_name} aerial view drone landscape scenic",
                    "duration": 3.5,
                },
                {
                    "part_num": 2,
                    "label": "CASCO HISTÓRICO & CALLES",
                    "detail": "Rincones mágicos y arquitectura tradicional",
                    "query": f"{dest_name} historic streets architecture village walking",
                    "duration": 3.3,
                },
                {
                    "part_num": 3,
                    "label": "NATURALEZA & MAR",
                    "detail": "Aguas cristalinas y paisajes inolvidables",
                    "query": f"{dest_name} beach turquoise water nature landscape",
                    "duration": 3.3,
                },
                {
                    "part_num": 4,
                    "label": "TERRAZAS & GASTRONOMÍA",
                    "detail": "Sabores locales y terrazas con vistas",
                    "query": f"{dest_name} luxury restaurant terrace outdoor dining view",
                    "duration": 3.3,
                },
                {
                    "part_num": 5,
                    "label": "ATARDECER MÁGICO",
                    "detail": "La hora dorada más espectacular",
                    "query": f"{dest_name} sunset golden hour balcony sea",
                    "duration": 3.4,
                },
                {
                    "part_num": 6,
                    "label": "¿CUÁNDO VIAJAMOS?",
                    "detail": "Guarda este rincón para tu próxima escapada 📌",
                    "query": f"{dest_name} luxury travel vacation resort scenic",
                    "duration": 3.0,
                },
            ]
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE: TravelAuditorCriticAgent (Auditor de Calidad y Coherencia)
# ═══════════════════════════════════════════════════════════════
class TravelAuditorCriticAgent:
    """
    Auditor crítico de calidad que evalúa y perfecciona el guión antes de la síntesis de voz.
    Elimina cualquier rastro de lenguaje mecánico o frases vacías y asegura un ritmo de narración humano.
    """
    FORBIDDEN_PHRASES = [
        "estás viendo", "estas viendo", "en este video", "hoy vamos a",
        "como podemos ver", "bienvenidos a", "lo que hace único este lugar",
        "prepárate para descubrir", "y esto es", "lo que hace único a este lugar es"
    ]

    def audit_and_refine(self, story: dict, destination: dict) -> dict:
        scenes = story.get("escenas", [])
        for s in scenes:
            text = s.get("texto", "")
            text = re.sub(r"\s+", " ", text).strip()

            # Purga de frases mecánicas si alguna se coló
            for fp in self.FORBIDDEN_PHRASES:
                if fp in text.lower():
                    pattern = re.compile(re.escape(fp), re.IGNORECASE)
                    text = pattern.sub("", text).strip()
                    text = re.sub(r"^[,\s.:;]+", "", text).strip()
                    if text and text[0].islower():
                        text = text[0].upper() + text[1:]

            s["texto"] = text

        return story

# ═══════════════════════════════════════════════════════════════
# AGENTE 3: CinematicVideoHunterAgent ⭐ (CRÍTICO)
# ═══════════════════════════════════════════════════════════════
class CinematicVideoHunterAgent:
    """
    Busca VIDEO REAL en Pexels/Pixabay con keywords EN INGLÉS.
    Descarga múltiples clips por escena y los concatena con FFmpeg.
    Patrón copiado de ShortGPT y MoneyPrinterTurbo.
    """

    def __init__(self):
        self.pexels_key = getattr(config, "PEXELS_API_KEY", "") or ""
        self.pixabay_key = getattr(config, "PIXABAY_API_KEY", "") or ""
        self.ssl_ctx = ssl._create_unverified_context()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    def search_pexels_multi(
        self, query: str, is_short: bool = False, max_results: int = 3
    ) -> List[str]:
        """Busca múltiples clips en Pexels Videos API (EN INGLÉS)."""
        if not self.pexels_key:
            return []

        orientation = "portrait" if is_short else "landscape"
        params = urllib.parse.urlencode({
            "query": query,
            "per_page": 12,
            "orientation": orientation,
        })
        url = f"https://api.pexels.com/videos/search?{params}"
        req = urllib.request.Request(
            url, headers={**self.headers, "Authorization": self.pexels_key}
        )

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status != 200:
                    return []
                data = json.loads(resp.read().decode("utf-8"))
                results = []
                target_w = 1080 if is_short else 1920

                for v in data.get("videos", []):
                    duration = v.get("duration", 0)
                    if duration and duration < 3:
                        continue

                    files = v.get("video_files", [])
                    # Preferir HD MP4
                    hd = [
                        f for f in files
                        if f.get("file_type") == "video/mp4"
                        and (f.get("width", 0) >= 1280 or f.get("height", 0) >= 1280)
                    ]
                    if hd:
                        chosen = sorted(
                            hd, key=lambda x: abs((x.get("width") or 0) - target_w)
                        )[0]
                        link = chosen.get("link")
                    else:
                        mp4 = [f for f in files if f.get("file_type") == "video/mp4"]
                        link = mp4[0].get("link") if mp4 else None

                    if link and link not in results:
                        results.append(link)

                    if len(results) >= max_results:
                        break

                return results
        except Exception as e:
            logger.debug("Pexels multi-search error para '%s': %s", query, e)
            return []

    def search_pixabay_multi(
        self, query: str, is_short: bool = False, max_results: int = 2
    ) -> List[str]:
        """Busca múltiples clips en Pixabay Videos API."""
        if not self.pixabay_key:
            return []

        params = urllib.parse.urlencode({
            "key": self.pixabay_key,
            "q": query,
            "video_type": "film",
            "per_page": 8,
        })
        url = f"https://pixabay.com/api/videos/?{params}"
        req = urllib.request.Request(url, headers=self.headers)

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status != 200:
                    return []
                data = json.loads(resp.read().decode("utf-8"))
                results = []

                for hit in data.get("hits", []):
                    duration = hit.get("duration", 0)
                    if duration and duration < 3:
                        continue
                    v_data = hit.get("videos", {})
                    for size_key in ["large", "medium", "small"]:
                        if size_key in v_data and v_data[size_key].get("url"):
                            url_clip = v_data[size_key]["url"]
                            if url_clip not in results:
                                results.append(url_clip)
                            break
                    if len(results) >= max_results:
                        break

                return results
        except Exception as e:
            logger.debug("Pixabay multi-search error para '%s': %s", query, e)
            return []

    def download_clip(self, url: str, output_path: Path) -> Optional[str]:
        """Descarga un clip de video individual."""
        try:
            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=75) as resp:
                if resp.status == 200:
                    with open(output_path, "wb") as f:
                        shutil.copyfileobj(resp, f, length=262144)
                    if output_path.stat().st_size > 50000:
                        return str(output_path)
                    else:
                        output_path.unlink(missing_ok=True)
        except Exception as e:
            logger.debug("Error descargando clip %s: %s", url[:60], e)
            try:
                output_path.unlink(missing_ok=True)
            except Exception:
                pass
        return None

    def concat_clips_ffmpeg(
        self, clip_paths: List[str], output_path: str
    ) -> Optional[str]:
        """Concatena clips con FFmpeg (concat demuxer, sin re-encode)."""
        if not clip_paths:
            return None

        if len(clip_paths) == 1:
            shutil.move(clip_paths[0], output_path)
            return output_path

        out_dir = Path(output_path).parent
        concat_list = out_dir / "_concat_travel.txt"

        with open(concat_list, "w", encoding="utf-8") as f:
            for cp in clip_paths:
                safe_path = str(Path(cp).resolve()).replace("\\", "/")
                f.write(f"file '{safe_path}'\n")

        # Intentar primero sin re-encode (rápido)
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_path),
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, timeout=120, text=True
            )
            if Path(output_path).exists() and Path(output_path).stat().st_size > 50000:
                return output_path
        except Exception:
            pass

        # Fallback: re-encode (más lento pero funciona con clips de diferentes codecs)
        cmd_re = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:-1:-1",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(output_path),
        ]

        try:
            subprocess.run(cmd_re, capture_output=True, timeout=300, text=True)
        except Exception as e:
            logger.warning("FFmpeg concat falló: %s", e)
            # Último recurso: usar solo el primer clip
            if clip_paths:
                shutil.move(clip_paths[0], output_path)

        # Limpiar archivos temporales
        try:
            concat_list.unlink(missing_ok=True)
        except Exception:
            pass

        return output_path if Path(output_path).exists() else None

    def fetch_scene_footage(
        self,
        pexels_query: str,
        scene_num: int,
        scenes_dir: Path,
        is_short: bool = False,
    ) -> Optional[Any]:
        """
        Busca y descarga hasta 2 clips de video REAL HD (par A/B) para una escena de viaje,
        permitiendo cortes dinámicos limpios en VideoAssembler sin re-codificación previa.
        """
        # Buscar clips en Pexels (prioridad) + Pixabay (respaldo)
        clip_urls = self.search_pexels_multi(pexels_query, is_short=is_short, max_results=3)

        if len(clip_urls) < 2:
            pixabay_clips = self.search_pixabay_multi(
                pexels_query, is_short=is_short, max_results=2
            )
            clip_urls.extend(pixabay_clips)

        if not clip_urls:
            logger.info("Sin video real para '%s'. Se usará imagen como fallback.", pexels_query)
            return None

        # Descargar hasta 2 clips distintos para corte dinámico A/B
        downloaded: List[str] = []
        slots = [
            scenes_dir / f"scene_{scene_num:02d}_a.mp4",
            scenes_dir / f"scene_{scene_num:02d}_b.mp4",
        ]
        for url in clip_urls[:4]:
            if len(downloaded) >= 2:
                break
            target_file = slots[len(downloaded)]
            result = self.download_clip(url, target_file)
            if result and Path(result).exists():
                downloaded.append(str(result))

        if not downloaded:
            return None

        total_kb = sum(Path(p).stat().st_size // 1024 for p in downloaded if Path(p).exists())
        print(f"   🎬 [Video Real HD] Escena {scene_num}: {len(downloaded)} clips Pexels/Pixabay ({total_kb} KB)")

        if len(downloaded) >= 2:
            return (downloaded[0], downloaded[1])
        return downloaded[0]

    def fetch_aesthetic_shots(
        self,
        shots_info: List[dict],
        scenes_dir: Path,
        destination_name: str = "",
        country: str = "",
    ) -> List[dict]:
        """
        Descarga clips individuales de alta estética en 9:16 vertical para cada parte turística del sitio.
        Aplica DEDUPLICACIÓN ESTRICTA para garantizar que CADA TOMA sea un video diferente del destino.
        Si alguna toma falla, usa búsquedas alternativas temáticas y fallback fotográfico 8K con Ken Burns.
        """
        downloaded_shots = []
        scenes_dir.mkdir(parents=True, exist_ok=True)
        used_clip_urls = set()

        clean_dest = destination_name.split(" - ")[0].split(",")[0].strip()

        for idx, shot in enumerate(shots_info, start=1):
            query = shot.get("query", "")
            target_dur = float(shot.get("duration", 3.4))
            part_label = shot.get("label", f"PARTE {idx}")
            part_detail = shot.get("detail", "")
            is_final = (idx == len(shots_info))

            # 1. Construir lista de queries temáticas alternativas para esta parte específica
            candidate_queries = [query]
            part_lower = part_label.lower()

            if any(w in part_lower for w in ["panorám", "aére", "vista", "drone"]):
                candidate_queries.extend([
                    f"{clean_dest} aerial drone view",
                    f"{clean_dest} landscape panorama",
                    f"{country} travel aerial drone view" if country else "aerial travel drone landscape",
                    "luxury travel destination aerial drone",
                ])
            elif any(w in part_lower for w in ["calle", "arquitect", "casco", "históri"]):
                candidate_queries.extend([
                    f"{clean_dest} historic streets walking",
                    f"{clean_dest} village houses architecture",
                    f"{country} historic streets walking" if country else "historic old town streets walking",
                    "mediterranean ancient streets architecture walking",
                ])
            elif any(w in part_lower for w in ["natur", "agua", "playa", "mar", "lago", "costa"]):
                candidate_queries.extend([
                    f"{clean_dest} crystal clear water beach",
                    f"{clean_dest} nature landscape scenic",
                    f"{country} beach turquoise water scenic" if country else "tropical beach clear water ocean",
                    "paradise turquoise ocean waves beach",
                ])
            elif any(w in part_lower for w in ["gastro", "terraza", "restauran", "comida", "cafe"]):
                candidate_queries.extend([
                    f"{clean_dest} luxury restaurant terrace view",
                    f"{clean_dest} outdoor dining cafe balcony",
                    f"{country} terrace cafe dining view" if country else "luxury terrace outdoor restaurant view",
                    "romantic dinner terrace scenic view travel",
                ])
            elif any(w in part_lower for w in ["atardecer", "sunset", "golden", "hora dorada"]):
                candidate_queries.extend([
                    f"{clean_dest} sunset golden hour sea",
                    f"{clean_dest} sunset scenic viewpoint",
                    f"{country} sunset golden hour travel" if country else "sunset golden hour travel scenic",
                    "luxury sunset balcony viewpoint sea",
                ])
            else:
                candidate_queries.extend([
                    f"{clean_dest} travel vacation luxury",
                    f"{clean_dest} beautiful scenic view",
                    f"{country} luxury resort vacation" if country else "luxury travel vacation scenic",
                    "cinematic travel landscape slow motion",
                ])

            downloaded = None
            chosen_url = None

            # 2. Búsqueda en Pexels Videos vertical (portrait) con deduplicación
            for q in candidate_queries:
                clip_urls = self.search_pexels_multi(q, is_short=True, max_results=6)
                fresh_urls = [u for u in clip_urls if u not in used_clip_urls]
                if fresh_urls:
                    for u in fresh_urls:
                        temp_dl = scenes_dir / f"_temp_aesthetic_{idx:02d}.mp4"
                        res = self.download_clip(u, temp_dl)
                        if res and Path(res).exists() and Path(res).stat().st_size > 50000:
                            downloaded = str(res)
                            chosen_url = u
                            used_clip_urls.add(u)
                            break
                if downloaded:
                    break

            # 3. Si no hay clips en Pexels, buscar en Pixabay Videos con deduplicación
            if not downloaded:
                for q in candidate_queries:
                    pix_urls = self.search_pixabay_multi(q, is_short=True, max_results=5)
                    fresh_pix = [u for u in pix_urls if u not in used_clip_urls]
                    if fresh_pix:
                        for u in fresh_pix:
                            temp_dl = scenes_dir / f"_temp_aesthetic_{idx:02d}.mp4"
                            res = self.download_clip(u, temp_dl)
                            if res and Path(res).exists() and Path(res).stat().st_size > 50000:
                                downloaded = str(res)
                                chosen_url = u
                                used_clip_urls.add(u)
                                break
                    if downloaded:
                        break

            # 4. Fallback: fotografía ultra-HD 8K (será animada con Ken Burns dinámico)
            if not downloaded:
                img_path = scenes_dir / f"aesthetic_shot_{idx:02d}.png"
                try:
                    from pipeline.image_generator import ImageGenerator
                    img_gen = ImageGenerator()
                    img_gen.is_short = True
                    img_gen._target_width = config.SHORTS_WIDTH
                    img_gen._target_height = config.SHORTS_HEIGHT
                    prompt = f"hyperrealistic cinematic travel commercial photograph of {destination_name} {part_label} {part_detail}, golden hour lighting, 8k resolution, Hasselblad quality"
                    img_gen.generate_image(prompt, str(img_path))
                    if img_path.exists():
                        downloaded = str(img_path)
                except Exception as err:
                    logger.warning("Fallo fallback fotográfico para parte %d: %s", idx, err)

            if downloaded:
                is_vid = downloaded.lower().endswith((".mp4", ".mov", ".webm"))
                downloaded_shots.append({
                    "path": downloaded,
                    "duration": target_dur,
                    "is_video": is_vid,
                    "part_num": idx,
                    "total_parts": len(shots_info),
                    "part_label": part_label,
                    "part_detail": part_detail,
                    "is_final": is_final,
                })
                tipo_str = "🎥 Video Real HD" if is_vid else "🖼️ Foto 8K (Ken Burns)"
                print(f"   ✓ [Parte {idx}/{len(shots_info)} • {part_label}] {tipo_str}: '{part_detail}'")
            else:
                print(f"   ⚠️ [Parte {idx}/{len(shots_info)}] No se pudo obtener medio para '{part_label}'")

        return downloaded_shots


# ═══════════════════════════════════════════════════════════════
# AGENTE 5: TravelMonetizerAgent
# ═══════════════════════════════════════════════════════════════
class TravelMonetizerAgent:
    """
    Genera metadatos SEO para YouTube y SUBIR_A_YOUTUBE.txt.
    Hereda el filtro anti-IA del StealthHumanAuditorAgent existente.
    """

    TRAVEL_EMOJIS = ["✈️", "🌍", "🏨", "🗺️", "🌴", "⛱️", "🏝️", "🌋", "🏔️", "🧳"]

    def generate_metadata(self, story: dict, topic_info: dict) -> dict:
        title = story.get("titulo", topic_info.get("protagonista", "Viaje Secreto"))
        destination = topic_info.get("destination", {})
        is_short = topic_info.get("is_short", False)
        cat_name = topic_info.get("category_name", "Viajes")

        emoji = random.choice(self.TRAVEL_EMOJIS)

        # Título YouTube
        if is_short:
            yt_title = f"{emoji} {title} #Shorts"
            if len(yt_title) > 100:
                yt_title = f"{emoji} {title[:82]}... #Shorts"
        else:
            yt_title = f"{emoji} {title}"
            if len(yt_title) > 95:
                yt_title = f"{emoji} {title[:88]}..."

        # Descripción
        hook = destination.get("hook", "")
        name = destination.get("name", "este destino")
        country = destination.get("country", "")

        desc_parts = []
        if hook:
            desc_parts.append(hook)
        desc_parts.extend([
            "",
            f"🌍 Descubre los secretos de {name}, {country}.",
            f"Un viaje cinematográfico que te dejará sin palabras.",
            "",
            "═══════════════════════════════════════",
            f"📍 Destino: {name}",
            f"🗺️ País: {country}",
            f"📂 Categoría: {cat_name}",
            "═══════════════════════════════════════",
            "",
            "🔔 Suscríbete para más destinos increíbles cada semana.",
            "👍 Dale LIKE si este lugar te dejó con la boca abierta.",
            "",
            "#viajes #travel #turismo #destinos #explora",
            f"#{name.lower().replace(' ', '').replace('-', '')}",
            f"#{country.lower().replace(' ', '')}",
        ])

        # Tags
        base_tags = [
            "viajes", "travel", "turismo", "destinos",
            name.lower(), country.lower(),
            "hoteles", "destinos secretos", "guia de viaje",
            "documentales de viajes", "lugares increíbles",
            cat_name.lower(),
        ]
        # Filtrar tags vacíos
        base_tags = [t for t in base_tags if t.strip()]

        return {
            "titulo_youtube": yt_title,
            "descripcion": "\n".join(desc_parts),
            "tags": base_tags[:20],
            "categoria": "Viajes y eventos",
            "categoria_id": "19",
        }

    def create_upload_file(
        self, output_dir: Path, metadata: dict, is_short: bool = False
    ) -> Optional[Path]:
        """Crea SUBIR_A_YOUTUBE.txt con filtro anti-IA."""
        try:
            from pipeline.youtube_swarm import YouTubeSwarm

            swarm = YouTubeSwarm()
            clean_title = swarm.stealth_agent.purge_ai_traces(
                metadata.get("titulo_youtube", "")
            )
            clean_desc = swarm.stealth_agent.purge_ai_traces(
                metadata.get("descripcion", "")
            )
            tags = metadata.get("tags", [])
            clean_tags = [
                swarm.stealth_agent.purge_ai_traces(t)
                for t in tags
                if swarm.stealth_agent.purge_ai_traces(t)
            ]

            card_path = swarm.stealth_agent.generate_human_upload_card(
                output_dir=output_dir,
                title=clean_title,
                description=clean_desc,
                tags=clean_tags,
                category_name=metadata.get("categoria", "Viajes y eventos"),
                category_id=metadata.get("categoria_id", "19"),
                is_short=is_short,
                topic=clean_title,
            )

            # Crear copia LISTO_PARA_SUBIR.txt
            alt = output_dir / "LISTO_PARA_SUBIR.txt"
            try:
                shutil.copy2(str(card_path), str(alt))
            except Exception:
                pass

            return card_path
        except Exception as e:
            logger.warning("Fallback para archivo de subida: %s", e)
            return self._create_basic_upload_file(output_dir, metadata)

    def _create_basic_upload_file(self, output_dir: Path, metadata: dict) -> Path:
        """Fallback: crea archivo de subida básico sin YouTubeSwarm."""
        card_path = output_dir / "SUBIR_A_YOUTUBE.txt"
        lines = [
            "╔══════════════════════════════════════════════════╗",
            "║  📤 LISTO PARA SUBIR A YOUTUBE STUDIO           ║",
            "╚══════════════════════════════════════════════════╝",
            "",
            f"TÍTULO: {metadata.get('titulo_youtube', '')}",
            "",
            "DESCRIPCIÓN:",
            metadata.get("descripcion", ""),
            "",
            f"TAGS: {', '.join(metadata.get('tags', []))}",
            "",
            f"CATEGORÍA: {metadata.get('categoria', 'Viajes y eventos')} (ID: {metadata.get('categoria_id', '19')})",
        ]
        with open(card_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return card_path


# ═══════════════════════════════════════════════════════════════
# ORQUESTADOR PRINCIPAL: TravelSwarm
# ═══════════════════════════════════════════════════════════════
class TravelSwarm:
    """
    Orquestador principal del Módulo 4 de Viajes.
    Coordina los 6 agentes para producir videos completos.
    """

    def __init__(self):
        self.brain = TravelBrain()
        self.curator = TravelCuratorAgent(self.brain)
        self.script_agent = TravelScriptAgent()
        self.auditor = TravelAuditorCriticAgent()
        self.video_hunter = CinematicVideoHunterAgent()
        self.monetizer = TravelMonetizerAgent()

    def generate_travel_video(
        self,
        category: Optional[str] = None,
        is_short: bool = False,
        music_path: Optional[str] = None,
    ) -> dict:
        """
        Genera un video de viajes completo desde cero.
        Reutiliza VoiceGenerator, SubtitleGenerator y VideoAssembler existentes.
        """
        start_time = time.time()
        video_type = "SHORT" if is_short else "LARGO"
        num_scenes = 3 if is_short else 6

        print(f"\n{'═' * 65}")
        print(f"🌍  MÓDULO 4: VIAJES & HOTELES  |  {video_type}")
        print(f"{'═' * 65}")

        # ── Paso 1: Seleccionar Destino ──
        topic_info = self.curator.curate(category=category, is_short=is_short)
        destination = topic_info["destination"]
        print(f"✈️  Destino: {destination['name']}, {destination['country']}")
        print(f"📂  Categoría: {topic_info['category_name']}")
        print(f"🎯  Hook: {destination.get('hook', 'N/A')[:60]}...")

        # ── Paso 2: Generar y Auditar Guión ──
        print(f"\n📝 [1/6] Generando guión cinematográfico de viajes con enjambre de agentes...")
        story = self.script_agent.generate_script(topic_info, num_scenes=num_scenes)
        story = self.auditor.audit_and_refine(story, destination)
        scenes = story.get("escenas", [])
        story_title = story.get("titulo", destination["name"])
        print(f"   ✓ '{story_title}' ({len(scenes)} escenas auditadas y con ritmo humano)")

        # ── Crear Carpeta de Salida ──
        today = datetime.now().strftime("%Y-%m-%d")
        prefix = "SHORT" if is_short else "LARGO"
        slug = re.sub(r"[^\w\s-]", "", destination["name"].lower())
        slug = re.sub(r"[-\s]+", "-", slug).strip("-")[:30]
        folder_name = f"{today}_{prefix}_viaje_{slug}"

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

        story.setdefault("category", "viajes")
        with open(output_folder / "story.json", "w", encoding="utf-8") as f:
            json.dump(story, f, ensure_ascii=False, indent=2)

        # ── Paso 3: Buscar Videos REALES ──
        print(f"\n🎬 [2/6] Buscando videos REALES en Pexels/Pixabay (keywords EN INGLÉS)...")
        media_paths: List[str] = []

        for idx, scene in enumerate(scenes, 1):
            pexels_query = scene.get("pexels_query", "")
            if not pexels_query:
                keywords = destination.get("keywords_en", [])
                pexels_query = keywords[(idx - 1) % len(keywords)] if keywords else destination["name"]

            # GARANTÍA DE COHERENCIA VISUAL: El nombre del destino SIEMPRE debe estar en el query
            dest_short = destination["name"].split(" - ")[0].split(",")[0].strip()
            first_word = dest_short.split()[0].lower()
            if first_word not in pexels_query.lower() and len(first_word) > 2:
                pexels_query = f"{dest_short.split()[0]} {pexels_query}"

            print(f"   🔍 Escena {idx}: buscando '{pexels_query}'")
            media = self.video_hunter.fetch_scene_footage(
                pexels_query, idx, scenes_dir, is_short=is_short
            )

            if media:
                media_paths.append(media)
            else:
                # Fallback: generar imagen con ImageGenerator
                print(f"   🖼️ [Fallback Escena {idx}] Generando ilustración...")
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
                    prompt = f"cinematic travel photography, {visual_desc}, golden hour, professional documentary, 8k"
                    img_gen.generate_image(prompt, str(img_path))
                    if img_path.exists():
                        media_paths.append(str(img_path))
                    else:
                        logger.warning("Fallback de imagen también falló para escena %d", idx)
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
        video_real_count = sum(1 for p in flat_media if p.endswith(".mp4"))
        img_count = sum(1 for p in flat_media if p.endswith((".png", ".jpg")))
        print(f"   ✓ {video_real_count} clips de video real HD (cortes dinámicos A/B) + {img_count} ilustraciones")

        # ── Paso 4: Generar Narración de Voz ──
        print(f"\n🔊 [3/6] Generando narración Edge TTS...")
        from pipeline.voice_generator import VoiceGenerator

        voice_gen = VoiceGenerator()
        audio_paths, word_boundaries = voice_gen.generate_narration(scenes, str(audio_dir))
        print(f"   ✓ {len(audio_paths)} archivos de audio narrados")

        # ── Paso 5: Subtítulos ──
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
        print(f"\n🎥 [5/6] Renderizando video con FFmpeg...")
        import importlib
        try:
            import pipeline.video_assembler as va_mod
            importlib.reload(va_mod)
            VideoAssembler = va_mod.VideoAssembler
        except Exception:
            from pipeline.video_assembler import VideoAssembler

        assembler = VideoAssembler()
        if is_short:
            assembler.video_width = config.SHORTS_WIDTH
            assembler.video_height = config.SHORTS_HEIGHT
            assembler.subtitle_font_size = getattr(config, "SHORTS_SUBTITLE_FONT_SIZE", 48)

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
        print("   ✓ Video final renderizado")

        # ── Paso 7: Miniatura ──
        thumbnail_path = output_folder / "thumbnail.png"
        try:
            from pipeline.image_generator import ImageGenerator

            img_gen = ImageGenerator()
            first_desc = destination.get("keywords_en", ["travel"])[0]
            img_gen.generate_thumbnail(story_title, first_desc, str(thumbnail_path))

            from pipeline.thumbnail_designer import ThumbnailDesigner

            td = ThumbnailDesigner()
            final_thumb = output_folder / "thumbnail_final.png"
            td.create_high_ctr_thumbnail(
                str(thumbnail_path), story_title, str(final_thumb), is_short=is_short
            )
            if final_thumb.exists():
                shutil.copy2(str(final_thumb), str(thumbnail_path))
        except Exception as th_err:
            logger.debug("Error generando miniatura: %s", th_err)

        # ── Paso 8: Metadatos SEO + SUBIR_A_YOUTUBE.txt ──
        print(f"\n📊 [6/6] Generando metadatos SEO y tarjeta de subida...")
        metadata = self.monetizer.generate_metadata(story, topic_info)

        with open(output_folder / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        self.monetizer.create_upload_file(output_folder, metadata, is_short=is_short)
        print("   ✓ SUBIR_A_YOUTUBE.txt generado (0 menciones de IA)")

        # ── Registrar en el Cerebro ──
        self.brain.record_video(
            destination["name"], story_title, topic_info["category"], is_short
        )

        # ── Copiar a videos_para_subir ──
        upload_dest = Path(config.VIDEOS_PARA_SUBIR) / folder_name
        upload_dest.mkdir(parents=True, exist_ok=True)
        for fname in [
            "video.mp4", "thumbnail.png", "thumbnail_final.png",
            "subtitles.srt", "metadata.json",
            "SUBIR_A_YOUTUBE.txt", "LISTO_PARA_SUBIR.txt",
            "FICHA_TIKTOK.txt", "FICHA_INSTAGRAM_REELS.txt",
        ]:
            src = output_folder / fname
            if src.exists():
                shutil.copy2(str(src), str(upload_dest / fname))

        elapsed = time.time() - start_time
        mins = int(elapsed // 60)
        secs = elapsed % 60
        time_str = f"{mins}m {secs:.1f}s" if mins > 0 else f"{secs:.1f}s"

        print(f"\n{'═' * 65}")
        print(f"✅ ¡Video de viaje {video_type} completado en {time_str}!")
        print(f"   ✈️ Destino: {destination['name']}, {destination['country']}")
        print(f"   📂 Carpeta: {upload_dest}")
        print(f"   🎬 Clips reales: {video_real_count} | Ilustraciones: {img_count}")
        print(f"{'═' * 65}\n")

        return {
            "type": video_type,
            "title": story_title,
            "youtube_title": metadata.get("titulo_youtube", story_title),
            "folder": str(upload_dest),
            "time": elapsed,
            "destination": destination["name"],
            "category": topic_info["category_name"],
            "protagonista": destination["name"],
        }

    def run_daily_travel_production(
        self,
        num_largos: int = 2,
        num_shorts: int = 2,
        music_path: Optional[str] = None,
    ) -> List[dict]:
        """Producción diaria completa de videos de viajes."""
        total = num_largos + num_shorts

        print("\n" + "█" * 65)
        print("█                                                               █")
        print("█   🌍  MÓDULO 4: VIAJES & HOTELES — PRODUCCIÓN DIARIA         █")
        print(f"█   📅  {datetime.now().strftime('%A %d de %B, %Y'): <52}█")
        print(f"█   🎥  {num_largos} largos + {num_shorts} shorts = {total} videos de viajes        █")
        print("█                                                               █")
        print("█" * 65 + "\n")

        results: List[dict] = []
        counter = 0

        # Videos largos
        for i in range(num_largos):
            counter += 1
            print(f"\n🎬 Video {counter}/{total}")
            try:
                res = self.generate_travel_video(is_short=False, music_path=music_path)
                results.append(res)
            except KeyboardInterrupt:
                print("\n⚠️ Producción interrumpida.")
                break
            except Exception as e:
                print(f"\n❌ Error generando largo {i + 1}: {e}")
                results.append({"type": "LARGO", "title": "ERROR", "error": str(e)})

        # Shorts
        for i in range(num_shorts):
            counter += 1
            print(f"\n📱 Video {counter}/{total}")
            try:
                res = self.generate_travel_video(is_short=True, music_path=music_path)
                results.append(res)
            except KeyboardInterrupt:
                print("\n⚠️ Producción interrumpida.")
                break
            except Exception as e:
                print(f"\n❌ Error generando short {i + 1}: {e}")
                results.append({"type": "SHORT", "title": "ERROR", "error": str(e)})

        # Resumen
        successful = [r for r in results if "error" not in r]
        print(f"\n✅ Producción de viajes completada: {len(successful)}/{total} videos")
        for r in successful:
            print(f"   {'📱' if r['type'] == 'SHORT' else '🖥️'} [{r['type']}] {r['title']}")

        return results

    def _create_location_badge_png(
        self,
        text: str,
        output_path: Path,
        destination_name: Optional[str] = None,
        country: Optional[str] = None,
    ) -> Path:
        """Crea un badge transparente de ubicación estilo editorial de lujo con pin vectorial y tipografía de alta fidelidad."""
        return self._create_promo_shot_overlay_png(
            output_path=output_path,
            destination_name=destination_name or text,
            country=country or "",
            part_num=1,
            total_parts=5,
            part_label="DESTINO EXCLUSIVO",
            part_detail="",
            is_final=False,
            include_lower_third=False,
        )

    def _create_promo_shot_overlay_png(
        self,
        output_path: Path,
        destination_name: str,
        country: str,
        part_num: int = 1,
        total_parts: int = 5,
        part_label: str = "VISTAS PANORÁMICAS",
        part_detail: str = "",
        is_final: bool = False,
        include_lower_third: bool = True,
    ) -> Path:
        """
        Crea un overlay gráfico transparente en 1080x1920 con estética de anuncio publicitario de turismo de lujo:
        1. Header superior con badge de ubicación, pin rojo luminoso y píldora dorada de país.
        2. Lower-third inferior con la parte turística que se está mostrando (ej: 01 | Vistas Panorámicas).
        """
        from PIL import Image, ImageDraw, ImageFont, ImageFilter

        w, h = 1080, 1920
        overlay_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        # Tipografías disponibles
        font_title = None
        font_sub = None
        font_detail = None
        font_pill = None

        for f in [
            str(Path(config.BASE_DIR) / "assets" / "fonts" / "Montserrat-Bold.ttf"),
            "C:/Windows/Fonts/bahnschrift.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]:
            if os.path.exists(f):
                try:
                    font_title = ImageFont.truetype(f, 34)
                    break
                except Exception:
                    pass

        for f in [
            str(Path(config.BASE_DIR) / "assets" / "fonts" / "Inter-Bold.ttf"),
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]:
            if os.path.exists(f):
                try:
                    font_sub = ImageFont.truetype(f, 19)
                    font_detail = ImageFont.truetype(f, 24)
                    font_pill = ImageFont.truetype(f, 17)
                    break
                except Exception:
                    pass

        if not font_title:
            font_title = ImageFont.load_default()
        if not font_sub:
            font_sub = ImageFont.load_default()
        if not font_detail:
            font_detail = ImageFont.load_default()
        if not font_pill:
            font_pill = ImageFont.load_default()

        dummy = Image.new("RGBA", (10, 10))
        ddraw = ImageDraw.Draw(dummy)

        # ── 1. HEADER SUPERIOR: Location Badge de Lujo ──
        dest_clean = re.sub(r"[^\w\s-]", "", destination_name).strip()
        country_clean = re.sub(r"[^\w\s-]", "", country).strip() if country else "TURISMO"
        header_text = dest_clean.upper()
        country_upper = country_clean.upper()

        bbox_h = ddraw.textbbox((0, 0), header_text, font=font_title)
        tw_h = bbox_h[2] - bbox_h[0]

        tag_pad_x = 14
        bbox_sub = ddraw.textbbox((0, 0), country_upper, font=font_sub)
        tw_sub = bbox_sub[2] - bbox_sub[0]
        tag_w = tw_sub + tag_pad_x * 2

        subline_str = "•   SPOT TURÍSTICO"
        bbox_subline = ddraw.textbbox((0, 0), subline_str, font=font_sub)
        tw_subline = bbox_subline[2] - bbox_subline[0]

        top_pin_margin = 64
        top_pad_h = 36
        top_card_w = max(tw_h, tag_w + 14 + tw_subline) + top_pin_margin + top_pad_h * 2
        top_card_h = 120
        top_bx = (w - top_card_w) // 2
        top_by = 220

        # Sombra suave superior
        s_pad = 18
        top_shadow = Image.new("RGBA", (top_card_w + s_pad * 2, top_card_h + s_pad * 2), (0, 0, 0, 0))
        sdraw_top = ImageDraw.Draw(top_shadow)
        sdraw_top.rounded_rectangle(
            [s_pad, s_pad, s_pad + top_card_w, s_pad + top_card_h],
            radius=30, fill=(0, 0, 0, 150)
        )
        top_shadow = top_shadow.filter(ImageFilter.GaussianBlur(10))
        overlay_img.paste(top_shadow, (top_bx - s_pad, top_by - s_pad + 5), top_shadow)

        # Tarjeta superior
        top_card = Image.new("RGBA", (top_card_w, top_card_h), (0, 0, 0, 0))
        cdraw_top = ImageDraw.Draw(top_card)
        cdraw_top.rounded_rectangle(
            [0, 0, top_card_w, top_card_h],
            radius=28, fill=(10, 14, 24, 230),
            outline=(255, 184, 0, 210), width=2
        )

        # Pin rojo vibrante con núcleo blanco
        pin_cx = top_pad_h + 16
        pin_cy = top_card_h // 2 - 2
        pin_color = (255, 59, 48, 255)
        cdraw_top.ellipse([pin_cx - 13, pin_cy - 15, pin_cx + 13, pin_cy + 11], fill=pin_color)
        cdraw_top.polygon([(pin_cx - 11, pin_cy + 2), (pin_cx + 11, pin_cy + 2), (pin_cx, pin_cy + 23)], fill=pin_color)
        cdraw_top.ellipse([pin_cx - 5, pin_cy - 7, pin_cx + 5, pin_cy + 2], fill=(255, 255, 255, 255))

        # Texto del destino
        tx = top_pad_h + top_pin_margin
        cdraw_top.text((tx, 20), header_text, font=font_title, fill=(255, 255, 255, 255))

        # Píldora de país
        tag_y = 70
        tag_h = 26
        cdraw_top.rounded_rectangle([tx, tag_y, tx + tag_w, tag_y + tag_h], radius=8, fill=(255, 184, 0, 240))
        cdraw_top.text((tx + tag_pad_x, tag_y + 2), country_upper, font=font_sub, fill=(15, 20, 30, 255))
        cdraw_top.text((tx + tag_w + 14, tag_y + 4), subline_str, font=font_sub, fill=(235, 240, 250, 230))

        overlay_img.paste(top_card, (top_bx, top_by), top_card)

        # ── 2. LOWER-THIRD INFERIOR: Rótulo Publicitario de la Parte Turística ──
        if include_lower_third:
            bot_card_w = 940
            bot_card_h = 138
            bot_bx = (w - bot_card_w) // 2
            bot_by = 1530

            # Sombra inferior
            bot_shadow = Image.new("RGBA", (bot_card_w + s_pad * 2, bot_card_h + s_pad * 2), (0, 0, 0, 0))
            sdraw_bot = ImageDraw.Draw(bot_shadow)
            sdraw_bot.rounded_rectangle(
                [s_pad, s_pad, s_pad + bot_card_w, s_pad + bot_card_h],
                radius=26, fill=(0, 0, 0, 160)
            )
            bot_shadow = bot_shadow.filter(ImageFilter.GaussianBlur(12))
            overlay_img.paste(bot_shadow, (bot_bx - s_pad, bot_by - s_pad + 5), bot_shadow)

            # Tarjeta inferior
            bot_card = Image.new("RGBA", (bot_card_w, bot_card_h), (0, 0, 0, 0))
            cdraw_bot = ImageDraw.Draw(bot_card)
            cdraw_bot.rounded_rectangle(
                [0, 0, bot_card_w, bot_card_h],
                radius=24, fill=(10, 14, 24, 230),
                outline=(255, 184, 0, 210), width=2
            )

            # Acento visual lateral izquierdo dorado
            cdraw_bot.rounded_rectangle([0, 0, 10, bot_card_h], radius=5, fill=(255, 184, 0, 255))

            pad_x = 34
            if is_final:
                pill_text = "✈️ VIAJE SOÑADO"
                label_text = "¿CUÁNDO VIAJAMOS?"
                detail_text = part_detail or "Guarda este destino para tu próxima escapada 📌"
            else:
                pill_text = f"PARTE {part_num:02d} / {total_parts:02d}"
                label_text = part_label.upper()
                detail_text = part_detail or "Un rincón imprescindible que debes visitar"

            # Píldora de número de parte
            bbox_p = ddraw.textbbox((0, 0), pill_text, font=font_pill)
            pill_w = (bbox_p[2] - bbox_p[0]) + 20
            pill_h = 24
            cdraw_bot.rounded_rectangle([pad_x, 22, pad_x + pill_w, 22 + pill_h], radius=7, fill=(255, 184, 0, 240))
            cdraw_bot.text((pad_x + 10, 23), pill_text, font=font_pill, fill=(15, 20, 30, 255))

            # Título de categoría (label) al lado de la píldora
            cdraw_bot.text((pad_x + pill_w + 14, 23), label_text, font=font_sub, fill=(255, 215, 0, 255))

            # Detalle principal en blanco brillante
            cdraw_bot.text((pad_x, 66), detail_text, font=font_detail, fill=(255, 255, 255, 255))

            overlay_img.paste(bot_card, (bot_bx, bot_by), bot_card)

        overlay_img.save(str(output_path), format="PNG")
        return output_path

    def _render_aesthetic_video_ffmpeg(
        self,
        shots: List[dict],
        overlay_paths: List[Path],
        music_path: Optional[str],
        output_path: Path,
        total_duration: float,
    ) -> None:
        """
        Ensambla el Spot Turístico Publicitario multi-toma en FFmpeg:
        - Múltiples planos cinematográficos diferentes de cada parte del destino.
        - Superposición sincronizada de rótulos publicitarios por cada plano (fade in/out).
        - Color grading 'Dolce Vita' cinematográfico.
        - Ken Burns dinámico para planos con fotografía HD.
        - Banda sonora acústica relajante con calibración anti-zumbidos.
        """
        from pipeline.video_assembler import VideoAssembler
        va = VideoAssembler()
        ffmpeg_exe = va.ffmpeg_exe

        inputs = []
        filter_parts = []
        n_shots = len(shots)

        # Color grading cinematográfico 'Kodak Portra / Dolce Vita' de alta gama publicitaria:
        # Calidez dorada en altas luces, sombras con ligero tinte azulado/teal profundo, curva S luminosa y viñeta sutil
        grade = (
            "eq=contrast=1.10:brightness=0.01:saturation=1.24,"
            "colorbalance=rs=0.04:gs=0.02:bs=-0.03:rh=0.05:gh=0.02:bh=-0.02,"
            "curves=master='0/0 0.25/0.22 0.5/0.51 0.75/0.80 1/1',"
            "vignette=angle=PI/6"
        )

        # Duración de la transición crossfade cinematográfica entre tomas
        xf_dur = 0.35

        # Cada plano tiene 2 inputs: metraje [i*2] y overlay gráfico [i*2 + 1]
        for i, shot in enumerate(shots):
            p = shot["path"]
            dur = shot["duration"]
            is_vid = shot["is_video"]
            ov_path = overlay_paths[i] if i < len(overlay_paths) else overlay_paths[0]

            vid_idx = i * 2
            ov_idx = i * 2 + 1

            if is_vid:
                inputs.extend(["-stream_loop", "-1", "-i", str(p)])
                # Cámara lenta cinemática sutil recortada a la duración exacta del plano
                filter_parts.append(
                    f"[{vid_idx}:v]setpts=1.12*PTS,scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,fps=30,{grade},trim=0:{dur:.2f},setpts=PTS-STARTPTS,setsar=1[vraw{i}]"
                )
            else:
                inputs.extend(["-loop", "1", "-i", str(p)])
                # Ken Burns suave para imágenes fijas recortado a la duración exacta
                filter_parts.append(
                    f"[{vid_idx}:v]scale=1620:2880:force_original_aspect_ratio=increase,"
                    f"crop=1620:2880,zoompan=z='min(zoom+0.0014,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,"
                    f"{grade},trim=0:{dur:.2f},setpts=PTS-STARTPTS,setsar=1[vraw{i}]"
                )

            # Input overlay PNG para esta parte
            inputs.extend(["-loop", "1", "-i", str(ov_path)])

            # Fade in a los 0.15s y fade out a los dur - 0.35s
            fade_out_st = max(0.5, dur - 0.35)
            filter_parts.append(
                f"[{ov_idx}:v]format=rgba,fade=t=in:st=0.15:d=0.3:alpha=1,"
                f"fade=t=out:st={fade_out_st:.2f}:d=0.3:alpha=1,trim=0:{dur:.2f},setpts=PTS-STARTPTS[vov{i}]"
            )

            # Superponer rótulo publicitario sobre el video de esta escena (forzar fps=30 para xfade)
            filter_parts.append(f"[vraw{i}][vov{i}]overlay=0:0,fps=30,settb=AVTB[vshot{i}]")

        # Unir planos con transición Crossfade cinematográfica suave (dissolve)
        if n_shots >= 2:
            prev_v = "[vshot0]"
            offset = shots[0]["duration"] - xf_dur
            for i in range(1, n_shots):
                out_v = f"[vxf{i}]" if i < n_shots - 1 else "[vfinal]"
                filter_parts.append(
                    f"{prev_v}[vshot{i}]xfade=transition=fade:duration={xf_dur}:offset={offset:.3f}{out_v}"
                )
                prev_v = out_v
                if i < n_shots - 1:
                    offset += shots[i]["duration"] - xf_dur
            # Ajustar la duración total restando el tiempo de solapamiento
            total_duration = max(3.0, sum(s["duration"] for s in shots) - (n_shots - 1) * xf_dur)
        else:
            filter_parts.append("[vshot0]copy[vfinal]")

        cmd = [ffmpeg_exe, "-y"]
        cmd.extend(inputs)

        # Mezcla de audio
        if music_path and Path(music_path).is_file():
            music_idx = n_shots * 2
            cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
            audio_fade_st = max(0.5, total_duration - 0.5)
            filter_parts.append(
                f"[{music_idx}:a]highpass=f=100,lowpass=f=13500,atrim=0:{total_duration:.2f},"
                f"afade=t=out:st={audio_fade_st:.2f}:d=0.5,"
                f"loudnorm=I=-14:LRA=7:tp=-1.5,aformat=sample_rates=44100:channel_layouts=stereo[afinal]"
            )
            cmd.extend(["-filter_complex", ";".join(filter_parts)])
            cmd.extend(["-map", "[vfinal]", "-map", "[afinal]"])
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2"])
        else:
            cmd.extend(["-filter_complex", ";".join(filter_parts)])
            cmd.extend(["-map", "[vfinal]"])

        cmd.extend([
            "-c:v", "libx264",
            "-profile:v", "baseline",
            "-level", "4.0",
            "-bf", "0",
            "-preset", "medium",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-t", f"{total_duration:.2f}",
            str(output_path),
        ])

        res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        if res.returncode != 0:
            logger.error("FFmpeg tourist promo render error: %s", res.stderr[-500:])
            raise RuntimeError(f"Error renderizando Spot Turístico: {res.stderr[-300:]}")

    def generate_aesthetic_reel(
        self,
        destination_name: Optional[str] = None,
        custom_query: Optional[str] = None,
        music_path: Optional[str] = None,
    ) -> dict:
        """
        Produce un Spot Turístico Publicitario Multi-Toma (18-20 segundos sin voz).
        Características clave:
        - Muestra 5 o 6 partes DIFERENTES del sitio (panorámica, calles, naturaleza/playa, gastronomía y atardecer).
        - Deduplicación estricta de clips: NUNCA repite el mismo metraje ni la misma imagen.
        - Rótulos publicitarios de lujo dinámicos por cada parte que se muestra (Lower-Thirds informativos).
        - Color grading 'Dolce Vita' cinematográfico en FFmpeg.
        - Banda sonora acústica de viaje relajante sin voz artificial ni zumbidos.
        - Copy publicitario viral en SUBIR_A_YOUTUBE.txt y LISTO_PARA_SUBIR.txt.
        """
        start_time = time.time()
        print(f"\n{'═' * 65}")
        print(f"🎬  MÓDULO 4: SPOT TURÍSTICO PUBLICITARIO (Multi-Toma • Sin Voz)")
        print(f"✨  Formato: 9:16 Vertical • 5-6 Vistas del Sitio • Rótulos Dinámicos • Cero Locución")
        print(f"{'═' * 65}")

        # ── 1. Destino ──
        if destination_name:
            destination = None
            for cat, items in self.brain.destinations.items():
                for it in items:
                    if destination_name.lower() in it.get("name", "").lower():
                        destination = it
                        break
                if destination:
                    break
            if not destination:
                destination = {
                    "name": destination_name,
                    "country": "Mundo",
                    "description": f"Un rincón mágico y exclusivo en {destination_name}",
                    "keywords_en": [f"{destination_name} luxury view travel", f"{destination_name} terrace lake panorama"],
                }
        else:
            # Rota inteligentemente entre destinos de lujo o destinos secretos
            topic_info = self.curator.curate(category="destinos_secretos", is_short=True)
            destination = topic_info["destination"]

        dest_clean = destination["name"].split(" - ")[0].strip()
        country_clean = destination.get("country", "")
        print(f"📍  Destino Promocionado: {dest_clean} ({country_clean})")

        # ── 2. Guión & Metadatos Publicitarios ──
        print("\n📝 [1/5] Diseñando guion publicitario y selección de rincones turísticos...")
        aesthetic_data = self.script_agent.generate_aesthetic_script(destination)
        title = aesthetic_data.get("titulo", f"Descubre {dest_clean}: El Paraíso de {country_clean} ✨ #Shorts #Viajes")
        badge_text = aesthetic_data.get("location_badge", f"📍 {dest_clean}, {country_clean}")
        caption = aesthetic_data.get("caption", "")
        shots = aesthetic_data.get("shots", [])

        if custom_query:
            shots = [
                {"part_num": 1, "label": "VISTAS PANORÁMICAS", "detail": f"Vista panorámica de {custom_query}", "query": f"{custom_query} aerial drone view scenic", "duration": 3.5},
                {"part_num": 2, "label": "CASCO HISTÓRICO", "detail": "Calles mágicas y arquitectura tradicional", "query": f"{custom_query} historic streets architecture walking", "duration": 3.3},
                {"part_num": 3, "label": "NATURALEZA & PAISAJES", "detail": "Aguas cristalinas y naturaleza viva", "query": f"{custom_query} landscape water beach nature scenic", "duration": 3.3},
                {"part_num": 4, "label": "TERRAZAS & GASTRONOMÍA", "detail": "Terrazas exclusivas y sabores locales", "query": f"{custom_query} luxury terrace restaurant outdoor dining", "duration": 3.3},
                {"part_num": 5, "label": "ATARDECER MÁGICO", "detail": "La hora dorada más espectacular", "query": f"{custom_query} sunset golden hour sea viewpoint", "duration": 3.4},
                {"part_num": 6, "label": "¿CUÁNDO VIAJAMOS?", "detail": "Guarda este rincón para tu próxima escapada 📌", "query": f"{custom_query} luxury travel resort vacation", "duration": 3.0},
            ]

        # ── 3. Crear Carpeta de Salida ──
        today = datetime.now().strftime("%Y-%m-%d")
        slug = re.sub(r"[^\w\s-]", "", dest_clean.lower())
        slug = re.sub(r"[-\s]+", "-", slug).strip("-")[:25]
        folder_name = f"{today}_REEL_promo_{slug}"

        output_folder = Path(config.OUTPUT_DIR) / folder_name
        counter = 1
        while output_folder.exists():
            output_folder = Path(config.OUTPUT_DIR) / f"{folder_name}_{counter:02d}"
            counter += 1
        output_folder.mkdir(parents=True, exist_ok=True)
        scenes_dir = output_folder / "scenes"
        scenes_dir.mkdir(exist_ok=True)

        # ── 4. Descargar Clips Reales de Varias Partes del Destino ──
        print(f"\n🎬 [2/5] Buscando metraje de video real HD para {len(shots)} partes del destino...")
        downloaded_shots = self.video_hunter.fetch_aesthetic_shots(
            shots_info=shots,
            scenes_dir=scenes_dir,
            destination_name=dest_clean,
            country=country_clean,
        )

        if not downloaded_shots:
            print("❌ No se pudo descargar clips para el Spot turístico.")
            return {"type": "AESTHETIC_REEL", "error": "Sin medios"}

        total_duration = sum(s["duration"] for s in downloaded_shots)
        print(f"   ✓ {len(downloaded_shots)} partes turísticas listas (Duración total: {total_duration:.1f}s)")

        # ── 5. Generar Rótulos Publicitarios Dinámicos con PIL para Cada Parte ──
        print(f"\n🎨 [3/5] Diseñando rótulos publicitarios cinematográficos para las {len(downloaded_shots)} partes...")
        overlay_paths = []
        for idx, s in enumerate(downloaded_shots, start=1):
            ov_file = scenes_dir / f"promo_overlay_{idx:02d}.png"
            self._create_promo_shot_overlay_png(
                output_path=ov_file,
                destination_name=dest_clean,
                country=country_clean,
                part_num=idx,
                total_parts=len(downloaded_shots),
                part_label=s.get("part_label", f"PARTE {idx}"),
                part_detail=s.get("part_detail", ""),
                is_final=(idx == len(downloaded_shots)),
                include_lower_third=True,
            )
            overlay_paths.append(ov_file)

        # Badge único de respaldo para compatibilidad
        badge_png = output_folder / "location_badge.png"
        self._create_location_badge_png(
            text=badge_text,
            output_path=badge_png,
            destination_name=dest_clean,
            country=country_clean,
        )

        # ── 6. Pista Musical Slow Travel Acústica (Nuevo MusicManager Dinámico) ──
        print("\n🎵 [4/5] Seleccionando banda sonora de viaje (100% acústica instrumental)...")
        if not music_path:
            try:
                import importlib
                import pipeline.music_manager as mm_mod
                importlib.reload(mm_mod)
                music_manager = mm_mod.music_manager
                music_path = music_manager.get_soundtrack(category="viajes", topic=dest_clean)
            except Exception:
                try:
                    from pipeline.music_manager import music_manager
                    music_path = music_manager.get_soundtrack(category="viajes", topic=dest_clean)
                except Exception:
                    music_path = None

        # ── 7. Renderizado FFmpeg con Etalonaje 'Dolce Vita' ──
        print("\n🎥 [5/5] Renderizando spot publicitario con color grading 'Dolce Vita' en FFmpeg...")
        final_video = output_folder / "video.mp4"
        self._render_aesthetic_video_ffmpeg(
            shots=downloaded_shots,
            overlay_paths=overlay_paths,
            music_path=music_path,
            output_path=final_video,
            total_duration=total_duration,
        )

        # ── 8. Tarjeta SUBIR_A_YOUTUBE.txt y LISTO_PARA_SUBIR.txt ──
        metadata = {
            "titulo_youtube": title,
            "descripcion": caption,
            "tags": aesthetic_data.get("tags", ["travel", "turismo", "viajes", "spot publicitario", dest_clean.lower()]),
            "categoria": "Viajes y eventos",
            "categoria_id": "19",
        }
        with open(output_folder / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        self.monetizer.create_upload_file(output_folder, metadata, is_short=True)
        try:
            from pipeline.multi_platform_exporter import export_all_platforms
            export_all_platforms(output_folder, title, category="viajes", extra_description=caption)
        except Exception:
            pass

        # Copiar a videos_para_subir/
        upload_dest = Path(config.VIDEOS_PARA_SUBIR) / folder_name
        upload_dest.mkdir(parents=True, exist_ok=True)
        for fname in [
            "video.mp4", "metadata.json", "SUBIR_A_YOUTUBE.txt", "LISTO_PARA_SUBIR.txt",
            "FICHA_TIKTOK.txt", "FICHA_INSTAGRAM_REELS.txt", "location_badge.png",
        ]:
            src = output_folder / fname
            if src.exists():
                shutil.copy2(str(src), str(upload_dest / fname))

        self.brain.record_video(dest_clean, title, "destinos_secretos", is_short=True)

        elapsed = time.time() - start_time
        print(f"\n{'═' * 65}")
        print(f"✅ ¡Spot Turístico Publicitario Completado en {elapsed:.1f}s!")
        print(f"   📖 Título:   {title}")
        print(f"   📍 Lugar:    {badge_text}")
        print(f"   🎬 Partes:   {len(downloaded_shots)} planos cinematográficos diferentes")
        print(f"   📁 Carpeta:  {upload_dest}")
        print(f"{'═' * 65}\n")

        return {
            "type": "AESTHETIC_REEL",
            "title": title,
            "youtube_title": title,
            "folder": str(upload_dest),
            "time": elapsed,
            "destination": dest_clean,
            "badge": badge_text,
        }


# ═══════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Módulo 4: Viajes, Hoteles y Destinos Secretos — TravelSwarm")
    parser.add_argument("--short", action="store_true", help="Generar un Short (9:16) con narración")
    parser.add_argument("--largo", action="store_true", help="Generar un Documental Largo (16:9)")
    parser.add_argument("--aesthetic", action="store_true", help="Generar un Aesthetic Slow-Travel Reel (Estilo Marco & Flo)")
    parser.add_argument("--category", choices=["hoteles_lujo", "destinos_secretos", "guias_viaje"], default=None)
    parser.add_argument("--destination", type=str, default=None, help="Nombre del destino a generar")
    parser.add_argument("--pack", action="store_true", help="Producción diaria completa (2 Largos + 2 Shorts)")

    args = parser.parse_args()
    swarm = TravelSwarm()

    if args.aesthetic:
        swarm.generate_aesthetic_reel(destination_name=args.destination)
    elif args.pack:
        swarm.run_daily_travel_production()
    elif args.short:
        swarm.generate_travel_video(category=args.category, is_short=True)
    elif args.largo:
        swarm.generate_travel_video(category=args.category, is_short=False)
    else:
        # Por defecto generar Reel Estético si no se especifica
        swarm.generate_aesthetic_reel()
