"""
Módulo Generador y Gestor de Preguntas de Quiz / Trivia para CurioBot.

Optimizado para:
1. Consumo 0 de créditos mediante Banco Local Inteligente (data/quiz_bank.json).
2. Generación bajo demanda con Gemini (1 llamada = lote de 5 preguntas) con rotación de claves.
3. Memoria anti-repetición en data/memory.json.
"""

import json
import logging
import random
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import google.generativeai as genai
except ImportError:
    genai = None

import config

logger = logging.getLogger("CurioBot.QuizGenerator")


class QuizGenerator:
    """Gestor inteligente de preguntas de Trivia / Quiz."""

    def __init__(self, bank_path: Optional[str] = None):
        self.bank_path = Path(bank_path or (Path(config.BASE_DIR) / "data" / "quiz_bank.json"))
        self.memory_path = Path(config.BASE_DIR) / "data" / "memory.json"
        self.bank_data: Dict[str, Any] = self._load_bank()

    def _load_bank(self) -> Dict[str, Any]:
        if self.bank_path.is_file():
            try:
                with open(self.bank_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning("Error cargando banco de quiz: %s", e)
        return {"preguntas": []}

    def _load_used_ids(self) -> List[str]:
        if self.memory_path.is_file():
            try:
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    mem = json.load(f)
                    return mem.get("quiz_usados", [])
            except Exception:
                pass
        return []

    def _record_used_id(self, quiz_id: str) -> None:
        try:
            mem: Dict[str, Any] = {}
            if self.memory_path.is_file():
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    mem = json.load(f)
            used = mem.get("quiz_usados", [])
            if quiz_id not in used:
                used.append(quiz_id)
            mem["quiz_usados"] = used
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(mem, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning("No se pudo guardar quiz_id en memoria: %s", e)

    def get_question_from_bank(self, category: Optional[str] = None) -> Dict[str, Any]:
        """Obtiene una pregunta del banco local sin gastar ningún crédito de API."""
        all_q = self.bank_data.get("preguntas", [])
        if not all_q:
            raise ValueError("El banco de preguntas está vacío.")

        used_ids = set(self._load_used_ids())
        available = [q for q in all_q if q.get("id") not in used_ids]

        # Si ya se usaron todas, reiniciar memoria para permitir nuevo ciclo
        if not available:
            logger.info("Todas las preguntas del banco han sido usadas. Reiniciando ciclo anti-repetición.")
            available = all_q
            try:
                if self.memory_path.is_file():
                    with open(self.memory_path, "r", encoding="utf-8") as f:
                        mem = json.load(f)
                    mem["quiz_usados"] = []
                    with open(self.memory_path, "w", encoding="utf-8") as f:
                        json.dump(mem, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

        if category:
            cat_filtered = [q for q in available if category.lower() in q.get("categoria", "").lower()]
            if cat_filtered:
                available = cat_filtered

        chosen = random.choice(available)
        self._record_used_id(chosen.get("id", ""))
        return chosen

    def generate_questions_with_ai(self, count: int = 5, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Genera un lote de nuevas preguntas con Gemini en UNA sola llamada
        para maximizar el ahorro de créditos y las añade al banco local.
        """
        if genai is None:
            raise ImportError("google-generativeai no está instalado")

        active_key = config.get_active_gemini_key()
        if not active_key:
            raise ValueError("No hay clave de Gemini API configurada")

        genai.configure(api_key=active_key, transport="rest")

        cat_instruction = f"de la categoría '{category}'" if category else "de ciencia extrema, enigmas arqueológicos, misterios de la Tierra o animales asombrosos"

        prompt = f"""Actúa como un experto en crear contenido viral de alta retención para YouTube Shorts y TikTok.
Genera un lote de exactamente {count} preguntas de opción múltiple con 4 respuestas {cat_instruction}.

Reglas obligatorias:
1. El hook de la pregunta debe ser intrigante, misterioso y despertar curiosidad inmediata.
2. Cada pregunta debe tener exactamente 4 opciones de respuesta cortas y claras (A, B, C, D).
3. 'indice_correcto' debe ser un entero del 0 al 3 que indique cuál de las 4 opciones es la correcta (0=A, 1=B, 2=C, 3=D). Aleatoriza los índices para que no siempre sea 0.
4. 'explicacion' debe contener 1 o 2 oraciones fascinantes con el dato real o científico que explique la respuesta.
5. 'visual_query': 3 a 5 palabras clave en inglés para buscar video o fotografía de fondo en Pexels / Wikimedia.
6. 'flux_prompt': Descripción cinematográfica detallada en inglés estilo 8k documentary photograph para generar la imagen de fondo con IA si no hay video.

Responde ÚNICAMENTE con un JSON con la siguiente estructura exacta:
{{
  "preguntas": [
    {{
      "categoria": "Misterios Arqueológicos",
      "pregunta": "¿Qué estructura...?",
      "opciones": ["Opción 1", "Opción 2", "Opción 3", "Opción 4"],
      "indice_correcto": 1,
      "explicacion": "Dato fascinante...",
      "visual_query": "ancient ruins desert sunset",
      "flux_prompt": "Cinematic documentary photograph of..."
    }}
  ]
}}
"""

        all_keys = config.get_all_gemini_keys()
        total_keys = max(1, len(all_keys))

        model_candidates = [
            "models/gemini-flash-latest",
            "models/gemini-3.5-flash-lite",
            getattr(config, "GEMINI_MODEL", "models/gemini-3.6-flash"),
        ]
        model_candidates = list(dict.fromkeys(model_candidates))

        for key_attempt in range(total_keys):
            active_key = config.get_active_gemini_key()
            try:
                genai.configure(api_key=active_key, transport="rest")
            except Exception:
                pass

            for attempt, model_name in enumerate(model_candidates, start=1):
                try:
                    model = genai.GenerativeModel(
                        model_name=model_name,
                        generation_config={
                            "temperature": 0.75,
                            "top_p": 0.95,
                            "response_mime_type": "application/json",
                        }
                    )
                    response = model.generate_content(prompt)
                    if not response or not response.text:
                        continue

                    text = response.text.strip()
                    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
                    clean_json = m.group(1).strip() if m else text
                    data = json.loads(clean_json)

                    new_questions = data.get("preguntas", [])
                    if not new_questions:
                        continue

                    # Asignar IDs y agregar al banco local
                    timestamp = int(time.time())
                    for i, q in enumerate(new_questions):
                        q["id"] = f"quiz_ai_{timestamp}_{i+1:02d}"

                    # Guardar en banco
                    self.bank_data.setdefault("preguntas", []).extend(new_questions)
                    with open(self.bank_path, "w", encoding="utf-8") as f:
                        json.dump(self.bank_data, f, ensure_ascii=False, indent=2)

                    logger.info("Generadas %d nuevas preguntas con Gemini (%s - Clave #%d).", len(new_questions), model_name, key_attempt + 1)
                    return new_questions

                except Exception as exc:
                    err_str = str(exc).lower()
                    logger.warning("Error Quiz con %s (Clave #%d): %s", model_name, key_attempt + 1, exc)
                    if any(w in err_str for w in ["429", "quota", "resourceexhausted", "limit"]):
                        if hasattr(config, "rotate_gemini_key"):
                            config.rotate_gemini_key()
                        break

        # Si la IA falla, recurrir al banco local existente
        logger.warning("Fallo en generación con IA. Usando pregunta del banco local.")
        return [self.get_question_from_bank(category=category)]

    def get_question(self, use_ai: bool = False, category: Optional[str] = None) -> Dict[str, Any]:
        """Punto de entrada principal: obtiene una pregunta (banco local o IA)."""
        if use_ai:
            questions = self.generate_questions_with_ai(count=5, category=category)
            if questions:
                chosen = questions[0]
                self._record_used_id(chosen.get("id", ""))
                return chosen
        return self.get_question_from_bank(category=category)
