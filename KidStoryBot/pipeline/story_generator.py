"""
Módulo Generador de Guiones Documentales y Curiosidades para KidStoryBot (CurioBot).

Utiliza Google Gemini con transporte REST para redactar narraciones fascinantes,
intrigantes y virales sobre ciencia, naturaleza extrema, misterios y tops,
con descripciones visuales en inglés optimizadas para fotografía hiperrealista 8K.
"""

import json
import logging
import re
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
from typing import Any, Dict, Optional

try:
    import google.generativeai as genai
    from google.api_core.exceptions import GoogleAPIError
except ImportError:
    genai = None  # type: ignore
    GoogleAPIError = Exception  # type: ignore

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger(__name__)


class StoryGenerationError(Exception):
    """Excepción para errores ocurridos durante la generación del guión."""
    pass


class StoryGenerator:
    """
    Generador de guiones documentales y de curiosidades utilizando Google Gemini.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> None:
        if genai is None:
            raise ImportError(
                "La biblioteca 'google-generativeai' no está instalada. "
                "Instálala con: pip install google-generativeai"
            )

        self.api_key: str = (api_key or config.GEMINI_API_KEY or "").strip()
        if not self.api_key:
            raise ValueError(
                "No se ha configurado la clave GEMINI_API_KEY."
            )

        self.model_name = model_name or getattr(config, "GEMINI_MODEL", "models/gemini-3.7-flash")

        try:
            genai.configure(api_key=self.api_key, transport="rest")
            self.model = genai.GenerativeModel(
                model_name=self.model_name,
                generation_config={
                    "temperature": 0.7,
                    "top_p": 0.95,
                    "top_k": 40,
                },
            )
            logger.info("StoryGenerator inicializado con modelo: %s (modo documental)", self.model_name)
        except Exception as exc:
            raise StoryGenerationError(
                f"Error al inicializar el cliente de Gemini: {exc}"
            ) from exc

    def _extract_json(self, raw_text: str) -> Dict[str, Any]:
        """Extrae y decodifica un objeto JSON a partir de la respuesta textual de Gemini."""
        cleaned_text = raw_text.strip()
        markdown_match = re.search(
            r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned_text, re.IGNORECASE
        )
        if markdown_match:
            cleaned_text = markdown_match.group(1).strip()
        else:
            brace_match = re.search(r"(\{[\s\S]*\})", cleaned_text)
            if brace_match:
                cleaned_text = brace_match.group(1).strip()

        try:
            parsed_data = json.loads(cleaned_text)
        except json.JSONDecodeError as json_err:
            logger.error("Fallo al decodificar JSON: %s", raw_text)
            raise StoryGenerationError(
                f"La respuesta de Gemini no contiene un formato JSON válido: {json_err}"
            ) from json_err

        if not isinstance(parsed_data, dict):
            raise StoryGenerationError(
                f"Se esperaba un dict, se obtuvo {type(parsed_data).__name__}."
            )

        return parsed_data

    def _validate_story_structure(self, story_data: Dict[str, Any]) -> None:
        """Verifica que el diccionario contenga título, escenas y campos obligatorios."""
        if "titulo" not in story_data:
            story_data["titulo"] = "Misterios y Curiosidades del Mundo"

        if "moraleja" not in story_data and "resumen_impactante" in story_data:
            story_data["moraleja"] = story_data["resumen_impactante"]
        elif "moraleja" not in story_data:
            story_data["moraleja"] = "La realidad siempre supera a la ficción."

        scenes = story_data.get("escenas")
        if not isinstance(scenes, list) or len(scenes) == 0:
            raise StoryGenerationError(
                "El campo 'escenas' debe ser una lista con al menos una escena."
            )

        for idx, scene in enumerate(scenes, start=1):
            if not isinstance(scene, dict):
                raise StoryGenerationError(f"La escena {idx} no es un diccionario.")

            desc_a = scene.get("descripcion_visual_a")
            desc_b = scene.get("descripcion_visual_b")
            desc_orig = scene.get("descripcion_visual")

            if not desc_a and not desc_orig:
                raise StoryGenerationError(f"La escena {idx} carece de descripción visual.")

            if not desc_a and desc_orig:
                scene["descripcion_visual_a"] = desc_orig
            if not desc_b:
                scene["descripcion_visual_b"] = scene.get("descripcion_visual_a", desc_orig)
            if not desc_orig:
                scene["descripcion_visual"] = scene["descripcion_visual_a"]

            if "numero" not in scene:
                scene["numero"] = idx
            if "duracion_estimada" not in scene:
                scene["duracion_estimada"] = 10
            if "wiki_query" not in scene:
                scene["wiki_query"] = scene.get("video_query", "")
            if "nasa_query" not in scene:
                scene["nasa_query"] = ""
            if "camara" not in scene:
                scene["camara"] = "zoom_in_dramatico" if idx == 1 else "paneo_cinematografico"
            if "sfx" not in scene:
                scene["sfx"] = "sub_bass_drop" if idx == 1 else "whoosh"
            if "narracion" not in scene:
                raise StoryGenerationError(f"La escena {idx} carece del campo 'narracion'.")

            narr_text = str(scene.get("narracion") or "").strip()
            if not narr_text or narr_text.lower() == "none":
                raise StoryGenerationError(f"La narración de la escena {idx} está vacía.")
            scene["narracion"] = narr_text

            vis_text = str(scene.get("descripcion_visual") or "").strip()
            if not vis_text or vis_text.lower() == "none":
                raise StoryGenerationError(f"La descripción visual de la escena {idx} está vacía.")
            scene["descripcion_visual"] = vis_text

    def generate_story(
        self,
        topic: str,
        num_scenes: Optional[int] = None,
        anti_repetition_context: Optional[str] = None,
        character_dna: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Genera un guión documental / curiosidades de alto impacto en formato JSON.
        """
        if not topic or not topic.strip():
            raise ValueError("El tema no puede estar vacío.")

        total_scenes = num_scenes or config.SCENES_PER_STORY
        memory_section = f"\n{anti_repetition_context}\n" if anti_repetition_context else ""

        is_short_mode = total_scenes <= 3
        words_guide = (
            "entre 18 y 24 palabras por escena (frases cortas, contundentes y de ritmo acelerado para YouTube Shorts)"
            if is_short_mode
            else "entre 26 y 34 palabras por escena (narración envolvente, cinematográfica y rica en datos)"
        )

        visual_subject_rule = (
            f"\n   - SUJETO VISUAL CENTRAL OBLIGATORIO: En todas las escenas ilustra con exactitud: '{character_dna.strip()}'."
            if character_dna
            else ""
        )

        # Detección de Estilo Visual Maestro Inteligente y Confiable
        topic_lower = topic.lower()

        # Detección de entorno terrestre / subterráneo / biológico (anula falso positivo de "planeta Tierra")
        is_subterranean = any(w in topic_lower for w in ["cueva", "caverna", "subterraneo", "subterráneo", "gruta", "fumarola", "mina", "cenote"])
        is_marine = any(w in topic_lower for w in ["oceano", "mar", "marino", "medusa", "tiburon", "abismo", "fosa", "submarino", "criatura", "abisal", "arrecife", "calamar", "pulpo", "kraken"])
        is_terrestrial = is_subterranean or any(w in topic_lower for w in ["selva", "bosque", "desierto", "volcán", "volcan", "montaña", "rio", "río", "lago", "tierra", "fosil", "fósil", "reptil", "insecto", "artrópodo", "animal", "planta", "hongo", "pirámide", "búnker", "bunker", "isla", "catacumba"])

        if is_subterranean:
            default_style = "National Geographic subterranean exploration photography, dramatic cave lighting, deep cavern limestone and stalactites, glowing sulfur pool, mysterious geological textures, razor sharp 8k documentary still"
            style_category = "SUBTERRANEAN_CAVE"
        elif is_marine:
            default_style = "BBC Blue Planet underwater macro photography, bioluminescent rim lighting, dark oceanic abyss, hyper-detailed natural biology, crisp focus, 8k documentary still"
            style_category = "DEEP_SEA_NATURE"
        elif not is_terrestrial and any(w in topic_lower for w in ["agujero negro", "galaxia", "telescopio james webb", "telescopio hubble", "nebulosa", "astronomia", "astronomía", "astrofísica", "exoplaneta", "estrella de neutrones", "supernova", "jupiter", "marte", "saturno", "cosmos", "espacio exterior"]):
            default_style = "James Webb deep space photography, dark cinematic sci-fi, Unreal Engine 5 hyper-realistic CGI render, volumetric starlight, deep cosmos, 8k, award-winning astrophotography"
            style_category = "COSMIC_SPACE"
        else:
            default_style = "National Geographic investigative documentary still, 35mm film grain, moody volumetric fog, eerie atmospheric lighting, cinematic color grading, authentic archival photography, 8k resolution"
            style_category = "DARK_MYSTERY_HISTORY"

        prompt = f"""Actúa como el Director Cinematográfico y Guionista Principal de canales documentales de élite como Duno Space, universapiens, National Geographic y Kurzgesagt.
Tu misión es crear un STORYBOARD CINEMATOGRÁFICO DE ALTA RETENCIÓN para YouTube Shorts/Documentales sobre misterios, ciencia y naturaleza.
NUNCA uses tono infantil, ni infantilices el contenido, ni hables con diminutivos. La narración debe ser madura, magnética, misteriosa y fascinante.

Tema a desarrollar: "{topic.strip()}"
Categoría visual detectada: {style_category}
Estilo visual maestro predeterminado: "{default_style}"
Idioma de narración: Español
{memory_section}
REGLAS ESTRICTAS DE STORYBOARD Y COHERENCIA VISUAL INQUEBRANTABLE:
1. ESTRUCTURA DRAMÁTICA DE RETENCIÓN EXTREMA (4 ACTOS):
   - ACTO 1 (Escena 1 - El Gancho Hipnótico): Los primeros 2 segundos DEBEN congelar el scroll con un enigma inquietante o dato imposible.
   - ACTO 2 (Escena 2 - La Anomalía): Qué desconcertó a la ciencia o testigos. El enigma inexplicable.
   - ACTO 3 (Escena 3 - El Mecanismo o Revelación): La explicación científica o el clímax del misterio.
   - ACTO 4 (Última Escena - Cierre Hipnótico): Paradoja o pregunta que obligue a comentar en el video.
2. NARRACIÓN CONCISA: Cada escena debe contener exactamente {words_guide}. Frases de alto impacto, directas, sin relleno.
3. COHERENCIA VISUAL TOTAL (VISUAL-FIRST):
   - Cada escena DEBE ilustrar EXACTAMENTE lo que se menciona en la narración de esa misma escena.
   - REGLA ANTI-METÁFORAS FUERA DE CONTEXTO:
     * Si el tema es TERRESTRE, SUBTERRÁNEO O BIOLÓGICO (ej: {topic.strip()}):
       - PROHIBIDO saltar al espacio exterior, galaxias, nebulosas, planetas o lunas extraterrestres como metáfora de 'mundos alienígenas'.
       - TODAS las escenas DEBEN transcurrir en el hábitat y entorno real del tema (la cueva, la roca, el lago, la fauna cavernícola, los científicos explorando con linternas).
       - 'nasa_query' DEBE SER UNA CADENA VACÍA ("") a menos que el tema sea 100% sobre astronomía o el cosmos.
   - DIVERSIDAD VISUAL ESCENA POR ESCENA (CERO REPETICIÓN):
     * Cada una de las escenas DEBE tener un sujeto visual DIFERENTE. NUNCA busques ni describas la misma criatura o foto dos veces en el mismo video.
     * Varía los encuadres: Escena 1 (Entorno general/paisaje), Escena 2 (Detalle geológico/anomalía), Escena 3 (Macro de criatura o bacteria específica), Escena 4 (Química, agua, minerales), Escena 5 (Explorador o científico en acción), Escena 6 (Vista panorámica final).
   - Cada descripción visual ('descripcion_visual_a') DEBE estar en INGLÉS y describir con precisión cinematográfica: sujeto central exacto, entorno, iluminación dramática, lente de cámara (ej: 35mm, macro, drone shot) y atmósfera.{visual_subject_rule}
4. ARCHIVO REAL Y FUENTES DOCUMENTALES:
   - 'wiki_query': Nombre histórico, geográfico o científico EXACTO en inglés/latín para buscar fotos auténticas en Wikimedia Commons / Wikipedia (ej: 'Movile cave', 'Cryptops speleorex', 'Armadillidium tabacarui', 'Nepomorpha', 'Waitomo Caves').
   - 'video_query': Términos visuales exactos en inglés para metraje real (ej: 'underground cave dark water', 'cave stalactite close up', 'subterranean exploration torch').
   - 'nasa_query': SOLO si el tema es astronomía cósmica; en temas terrestres dejar VACÍO ("").
5. CÁMARA Y EFECTOS DE SONIDO (SFX):
   - 'camara': 'zoom_in_dramatico', 'paneo_cinematografico', 'primer_plano_push', o 'zoom_out_revelacion'.
   - 'sfx': 'sub_bass_drop' (en Escena 1 para el gancho), 'whoosh' (para transiciones), 'sonar_ping', o 'deep_drone'.
6. NÚMERO DE ESCENAS: Genera EXACTAMENTE {total_scenes} escenas.

DEBES RESPONDER EXCLUSIVAMENTE CON UN OBJETO JSON VÁLIDO con la siguiente estructura:
REGLA DE TÍTULOS (el campo 'titulo' DEBE seguir una de estas fórmulas de alto CTR):
- "Lo Que Encontraron en [LUGAR] Dejó al Mundo en Shock"
- "El [OBJETO/CRIATURA] Que la Ciencia NO Puede Explicar"
- "Nadie Debería Haber Abierto [LUGAR/OBJETO]"
- "[LUGAR/OBJETO]: El Secreto Que Ocultaron Durante [X] Años"
- "¿Por Qué Nadie Puede Entrar a [LUGAR]?"
- "Lo Que Vive en [LUGAR] Es Más Aterrador de Lo Que Crees"
- "El Misterio de [OBJETO] Que Lleva [X] Años Sin Resolver"
- "El [HALLAZGO] Que Nadie Puede Explicar"
- "[LUGAR]: Lo Que Oculta Este Lugar Te Dejará Sin Palabras"
- "¿Qué Pasaría Si [EVENTO EXTREMO]?"
El título NUNCA debe ser genérico como "Misterios del Mundo" o "Curiosidades". Debe ser ESPECÍFICO al tema.
{{
  "titulo": "Título de alto CTR para YouTube",
  "moraleja": "Conclusión intrigante o paradoja final",
  "estilo_maestro": "{default_style}",
  "escenas": [
    {{
      "numero": 1,
      "narracion": "Texto en español con gancho hipnótico...",
      "descripcion_visual_a": "Cinematic shot in English matching the narration, dramatic volumetric lighting, 8k...",
      "descripcion_visual_b": "Close up alternative angle in English...",
      "wiki_query": "Entidad exacta para fotos reales de archivo",
      "nasa_query": "Objeto astronómico si aplica o vacio",
      "camara": "zoom_in_dramatico",
      "sfx": "sub_bass_drop",
      "duracion_estimada": 8
    }}
  ]
}}
"""

        import time
        all_keys = config.get_all_gemini_keys()
        total_keys = max(1, len(all_keys))

        model_pool = [
            "models/gemini-flash-latest",
            "models/gemini-3.5-flash-lite",
            self.model_name,
            getattr(config, "GEMINI_MODEL", "models/gemini-3.6-flash"),
        ]
        model_pool = list(dict.fromkeys(model_pool))
        last_error = None

        for key_attempt in range(total_keys):
            active_key = config.get_active_gemini_key()
            try:
                genai.configure(api_key=active_key, transport="rest")
            except Exception:
                pass

            for current_model in model_pool:
                try:
                    logger.info("Enviando solicitud de guión a Gemini con %s (Clave #%d/%d)...", current_model, key_attempt + 1, total_keys)
                    active_gen = genai.GenerativeModel(
                        model_name=current_model,
                        generation_config={
                            "temperature": 0.7,
                            "top_p": 0.95,
                            "top_k": 40,
                            "response_mime_type": "application/json",
                        }
                    )
                    response = active_gen.generate_content(prompt)

                    if not response or not response.text:
                        raise StoryGenerationError(
                            "Gemini devolvió una respuesta vacía o bloqueada."
                        )

                    story_data = self._extract_json(response.text)
                    self._validate_story_structure(story_data)

                    logger.info(
                        "Documental '%s' generado exitosamente con %d escenas (Clave #%d).",
                        story_data.get("titulo"),
                        len(story_data.get("escenas", [])),
                        key_attempt + 1,
                    )
                    return story_data

                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)
                    logger.warning("Error con %s (Clave #%d/%d): %s", current_model, key_attempt + 1, total_keys, err_str[:80])

                    # Si es cuota agotada (429), rotar inmediatamente a la siguiente clave
                    if any(w in err_str.lower() for w in ["429", "quota", "perday", "resourceexhausted", "limit"]):
                        if hasattr(config, "rotate_gemini_key"):
                            config.rotate_gemini_key()
                        break

        raise StoryGenerationError(f"Error al comunicarse con Gemini tras probar todas las claves ({total_keys} claves): {last_error}") from last_error

    def generate_random_topic(self) -> str:
        """Solicita a Gemini una premisa o misterio fascinante aleatorio."""
        prompt = (
            "Sugiere un misterio fascinante, un animal asombroso, una curiosidad científica extrema "
            "o un secreto oculto del mundo para un video viral de YouTube (estilo National Geographic / Dross / Kurzgesagt). "
            "Debe tener un gancho irresistible. Responde ÚNICAMENTE con el título o premisa en una sola línea."
        )
        try:
            response = self.model.generate_content(prompt)
            if response and response.text:
                topic = response.text.strip().strip('"').strip("'")
                topic = re.sub(r"^[\d\.\-\s]+", "", topic).strip()
                return topic
        except Exception as e:
            logger.warning("Fallo al obtener tema aleatorio: %s", e)
        return "Los mayores misterios ocultos en las profundidades del océano"
