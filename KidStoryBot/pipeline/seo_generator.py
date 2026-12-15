"""
Módulo Generador de Metadatos SEO para YouTube en KidStoryBot.

Utiliza la API de Google Gemini para producir títulos de alto impacto, descripciones
completas con marcas de tiempo y llamados a la acción, etiquetas optimizadas
y categorización adaptada al nicho infantil y educativo de YouTube.
"""

import json
import logging
import re
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
from typing import Any, Dict, List, Optional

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

# Configure module logger
logger = logging.getLogger(__name__)


class SEOGenerationError(Exception):
    """Excepción personalizada para fallos en la generación de metadatos SEO."""

    pass


class SEOGenerator:
    """
    Generador de metadatos optimizados para YouTube (título, descripción, tags, categoría)
    diseñados específicamente para el público infantil y educativo en español.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> None:
        """
        Inicializa el generador SEO configurando la API de Google Gemini.

        Args:
            api_key: Clave opcional de API de Gemini. Si no se suministra,
                     se utiliza GEMINI_API_KEY desde config.py.
            model_name: Nombre del modelo de Gemini a utilizar (por defecto gemini-2.5-flash).

        Raises:
            ImportError: Si la librería google-generativeai no está disponible.
            ValueError: Si la clave de API está vacía o no fue provista.
        """
        if genai is None:
            raise ImportError(
                "La biblioteca 'google-generativeai' no está instalada. "
                "Por favor instálala ejecutando: pip install google-generativeai"
            )

        self.api_key: str = (api_key or config.GEMINI_API_KEY or "").strip()
        if not self.api_key:
            raise ValueError(
                "No se ha configurado la clave GEMINI_API_KEY. "
                "Por favor define la variable de entorno GEMINI_API_KEY o proporciónala en config.py."
            )

        self.model_name = model_name or getattr(config, "GEMINI_MODEL", "models/gemini-3.7-flash")

        try:
            genai.configure(api_key=self.api_key, transport="rest")
            self.model = genai.GenerativeModel(
                model_name=self.model_name,
                generation_config={
                    "temperature": 0.6,
                    "top_p": 0.9,
                },
            )
            logger.info("SEOGenerator inicializado con modelo: %s", self.model_name)
        except Exception as exc:
            raise SEOGenerationError(
                f"Error al inicializar el cliente de Gemini para SEO: {exc}"
            ) from exc

    def _extract_json(self, raw_text: str) -> Dict[str, Any]:
        """
        Limpia y decodifica la respuesta JSON generada por Gemini.

        Args:
            raw_text: Texto recibido de la API.

        Returns:
            Dict[str, Any]: Estructura parseada con los metadatos SEO.

        Raises:
            SEOGenerationError: Si no es posible extraer un JSON válido.
        """
        cleaned_text = raw_text.strip()

        # Handle markdown blocks if present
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
            data = json.loads(cleaned_text)
        except json.JSONDecodeError as json_err:
            logger.error("Fallo al decodificar JSON SEO. Contenido recibido:\n%s", raw_text)
            raise SEOGenerationError(
                f"La respuesta de metadatos SEO no contiene un JSON válido: {json_err}"
            ) from json_err

        if not isinstance(data, dict):
            raise SEOGenerationError(
                f"Se esperaba un objeto JSON (dict) para SEO, pero se obtuvo {type(data).__name__}."
            )

        return data

    def _validate_metadata(self, metadata: Dict[str, Any]) -> None:
        """
        Verifica que los metadatos generados contengan todos los atributos requeridos.

        Args:
            metadata: Diccionario generado para YouTube.

        Raises:
            SEOGenerationError: Si faltan campos o las listas están vacías.
        """
        required_fields = {"titulo_youtube", "descripcion", "tags", "categoria"}
        missing_fields = required_fields - set(metadata.keys())

        if missing_fields:
            raise SEOGenerationError(
                f"Faltan campos obligatorios en los metadatos SEO: {', '.join(missing_fields)}"
            )

        if not str(metadata["titulo_youtube"]).strip():
            raise SEOGenerationError("El título de YouTube generado está vacío.")

        if not str(metadata["descripcion"]).strip():
            raise SEOGenerationError("La descripción generada está vacía.")

        tags = metadata.get("tags")
        if not isinstance(tags, list) or len(tags) < 5:
            raise SEOGenerationError(
                "El campo 'tags' debe ser una lista con al menos 10-15 etiquetas relevantes."
            )

    def _build_timestamps_guide(self, story: Dict[str, Any]) -> str:
        """
        Calcula una plantilla de marcas de tiempo basada en la duración estimada de cada escena.

        Args:
            story: Diccionario con la historia y sus escenas.

        Returns:
            str: Texto formateado con tiempos y nombres de escena para YouTube.
        """
        scenes = story.get("escenas", [])
        if not scenes:
            return "0:00 - Introducción y Enigma\n0:05 - Investigación y Hechos\n0:50 - Conclusión"

        lines: List[str] = []
        cumulative_seconds = 0

        for scene in scenes:
            num = scene.get("numero", 1)
            duration = int(scene.get("duracion_estimada", 8))
            mins = cumulative_seconds // 60
            secs = cumulative_seconds % 60
            if num == 1:
                label = "El Gancho del Enigma"
            elif num == len(scenes):
                label = "La Revelación Final"
            else:
                label = f"Investigación - Parte {num}"
            lines.append(f"{mins:02d}:{secs:02d} - {label}")
            cumulative_seconds += duration

        mins_end = cumulative_seconds // 60
        secs_end = cumulative_seconds % 60
        lines.append(f"{mins_end:02d}:{secs_end:02d} - Conclusión y Pregunta Abierta")

        return "\n".join(lines)

    def generate_metadata(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """
        Genera los metadatos optimizados para YouTube para un cuento generado.

        Args:
            story: Diccionario devuelto por StoryGenerator (con 'titulo', 'moraleja', 'escenas').

        Returns:
            Dict[str, Any]: Diccionario con:
                - titulo_youtube: Título con emojis y formato de búsqueda.
                - descripcion: Descripción completa con sinopsis, marcas de tiempo, hashtags y CTA.
                - tags: Lista de 15 a 20 etiquetas de alta búsqueda en español.
                - categoria: 'Education'.

        Raises:
            SEOGenerationError: Si ocurre un error al invocar la API o al procesar la respuesta.
        """
        if not isinstance(story, dict):
            raise ValueError("El argumento 'story' debe ser un diccionario válido.")

        story_title = story.get("titulo", "Cuento Infantil")
        moral = story.get("moraleja", "Un mensaje de amistad y bondad")
        scenes = story.get("escenas", [])

        # Build estimated timestamps
        timestamps_reference = self._build_timestamps_guide(story)

        prompt = f"""Eres un estratega maestro en SEO y viralidad de canales de YouTube en el nicho de CURIOSIDADES, CIENCIA, ANIMALES ASOMBROSOS, SECRETOS OCULTOS Y DOCUMENTALES (estilo National Geographic, Kurzgesagt, DrossRotzank, Genial).

Tu misión es crear metadatos de ALTO IMPACTO (CTR superior al 12%) para este documental:

DATOS DEL TEMA:
- Tema/Título base: "{story_title}"
- Dato impactante/Premisa: "{moral}"
- Número de escenas: {len(scenes)}
- Capítulos y marcas de tiempo:
{timestamps_reference}

REQUISITOS ESTRICTOS DE VIRALIDAD:
1. "titulo_youtube":
   - Debe comenzar con un emoji de intriga o impacto (ej: 😱, 🤯, 🌊, 👁️, ⚡, 🪐, 🏛️).
   - Título irresistible con gancho de curiosidad extrema en español (ej: "¡5 Criaturas Que Parecen De Otro Planeta!", "El Secreto Oculto Que Nadie Te Cuenta", "Qué Pasa Realmente Si...").
   - Sufijo opcional: " | Documental" o " | Misterios del Mundo".
   - Máximo 95 caracteres. Cero tono infantil, cero cursilería.

2. "descripcion":
   - Gancho inicial contundente que plantee la incógnita en 2 líneas.
   - Sinopsis intrigante que despierte el deseo de ver el video completo.
   - Incluye los Capítulos / Marcas de tiempo exactas provistas arriba.
   - Llamado a la acción (CTA): "Suscríbete y activa la campanita 🔔 para no perderte ningún misterio de la ciencia y el universo".
   - 6 a 8 hashtags virales (#Documentales, #Curiosidades, #Ciencia, #Misterio, #AnimalesAsombrosos, #SecretosDelMundo, #Naturaleza).

3. "tags":
   - 15 a 20 etiquetas en español de alto volumen de búsqueda en YouTube sobre ciencia, documentales, misterios, animales, curiosidades y tops.

4. "categoria":
   - "Science & Technology" o "Education".

RESPONDE EXCLUSIVAMENTE CON UN OBJETO JSON VÁLIDO:
{{
  "titulo_youtube": "😱 Título de Alto CTR | Misterios del Mundo",
  "descripcion": "Descripción intrigante con hook, sinopsis, marcas de tiempo, llamada a suscribirse y hashtags.",
  "tags": [
    "documentales en español",
    "curiosidades del mundo",
    "ciencia fascinante",
    "animales asombrosos",
    "secretos ocultos",
    "misterios sin resolver",
    "datos curiosos",
    "tops del mundo"
  ],
  "categoria": "Science & Technology"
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
                    logger.info("Solicitando metadatos SEO a Gemini con %s (Clave #%d/%d)...", current_model, key_attempt + 1, total_keys)
                    active_gen = genai.GenerativeModel(
                        model_name=current_model,
                        generation_config={
                            "temperature": 0.7,
                            "top_p": 0.95,
                            "top_k": 40,
                            "response_mime_type": "application/json"
                        }
                    )
                    response = active_gen.generate_content(prompt)

                    if not response or not response.text:
                        raise SEOGenerationError(
                            "Gemini devolvió una respuesta vacía al generar metadatos SEO."
                        )

                    metadata = self._extract_json(response.text)
                    self._validate_metadata(metadata)

                    if "categoria" not in metadata or not metadata["categoria"]:
                        metadata["categoria"] = "Science & Technology"

                    logger.info(
                        "Metadatos SEO generados exitosamente. Título: '%s' (Clave #%d)",
                        metadata.get("titulo_youtube"),
                        key_attempt + 1,
                    )
                    return metadata

                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)
                    logger.warning("Error SEO con %s (Clave #%d): %s", current_model, key_attempt + 1, err_str[:80])

                    # Si es cuota agotada (429), rotar a clave de respaldo
                    if any(w in err_str.lower() for w in ["429", "quota", "perday", "resourceexhausted", "limit"]):
                        if hasattr(config, "rotate_gemini_key"):
                            config.rotate_gemini_key()
                        break

        # Si todas las llamadas a la API fallan o la cuota está agotada, generar metadatos locales de alta calidad
        logger.warning("Generando metadatos SEO locales como respaldo tras agotar intentos de API...")
        print("\n   ⚡ Generando metadatos SEO locales optimizados...")
        t_base = story.get("titulo", "Misterios y Curiosidades del Mundo")
        mor_base = story.get("moraleja", "La realidad siempre supera a la ficción.")
        return {
            "titulo_youtube": f"😱 {t_base} | Misterios del Mundo",
            "descripcion": (
                f"{t_base}\n\n"
                f"{mor_base}\n\n"
                "Suscríbete y activa la campanita 🔔 para no perderte ningún misterio de la ciencia, historia y naturaleza.\n\n"
                "#Documentales #Curiosidades #Ciencia #Misterio #SecretosDelMundo #Naturaleza #DatosCuriosos"
            ),
            "tags": [
                "documentales en español",
                "curiosidades del mundo",
                "ciencia fascinante",
                "secretos ocultos",
                "misterios sin resolver",
                "datos curiosos",
                "naturaleza extrema",
                "tops del mundo"
            ],
            "categoria": "Science & Technology"
        }


if __name__ == "__main__":
    # Sample run for demonstration
    sample_story = {
        "titulo": "El Conejito Saltarín y la Zanahoria Gigante",
        "moraleja": "Compartir con los amigos multiplica la alegría.",
        "escenas": [
            {
                "numero": 1,
                "narracion": "En un bosque verde vivía Lucas el conejito.",
                "duracion_estimada": 8,
            },
            {
                "numero": 2,
                "narracion": "Un día encontró una zanahoria dorada enorme.",
                "duracion_estimada": 8,
            },
            {
                "numero": 3,
                "narracion": "Intentó jalarla él solo pero era muy pesada.",
                "duracion_estimada": 7,
            },
            {
                "numero": 4,
                "narracion": "Llamó a su amiga la ardilla y al pequeño erizo.",
                "duracion_estimada": 8,
            },
            {
                "numero": 5,
                "narracion": "Juntos unieron fuerzas y lograron sacarla del suelo.",
                "duracion_estimada": 8,
            },
            {
                "numero": 6,
                "narracion": "Compartieron una merienda deliciosa bajo el atardecer.",
                "duracion_estimada": 9,
            },
        ],
    }

    try:
        seo_gen = SEOGenerator()
        result = seo_gen.generate_metadata(sample_story)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as err:
        print(f"Nota: Prueba no ejecutada o con error: {err}")
