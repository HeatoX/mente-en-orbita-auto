"""
Guionista Cinematográfico de 2 Agentes (Guionista + Crítico de Retención).

Mejoras clave sobre story_generator.py:
- Divide cada escena en 2-3 planos visuales cronometrados (1 corte cada 3-4s).
- Cada plano especifica si requiere VIDEO IA (LTX-Video/Wan), STOCK REAL exacto o ARCHIVO (NASA/Wiki),
  con `palabras_prohibidas` para bloquear metraje genérico sin relación con lo narrado.
- Agente 2 (Crítico) puntúa el gancho (1-10), elimina clichés de IA, valida open loops
  y asegura un cierre en bucle (loop) para Shorts.
- Soporta Google Gemini (google-genai / google-generativeai con rotación de claves) + fallback automático a Groq.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

try:
    import config
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("KidStoryBot.ProScriptwriter")

BANNED_AI_CLICHES = [
    "en un mundo donde",
    "alguna vez te has preguntado",
    "prepárate para descubrir",
    "acompáñanos en este viaje",
    "hoy vamos a explorar",
    "bienvenidos a un nuevo video",
    "en este video veremos",
    "sin lugar a dudas",
    "en conclusión",
    "cabe destacar",
]


def _extract_json_block(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    md = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if md:
        cleaned = md.group(1).strip()
    else:
        br = re.search(r"(\{[\s\S]*\})", cleaned)
        if br:
            cleaned = br.group(1).strip()
    return json.loads(cleaned)


class ProScriptwriter:
    """Generador y auditor de guiones virales de alta retención."""

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> None:
        self.gemini_api_key = (gemini_api_key or config.get_active_gemini_key() or "").strip()
        self.groq_api_key = (groq_api_key or os.getenv("GROQ_API_KEY", "") or getattr(config, "GROQ_API_KEY", "")).strip()
        self.model_name = model_name or getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest")

    def _call_llm(self, prompt: str, temperature: float = 0.75) -> str:
        """Llama a Gemini (con rotación de claves) y usa Groq Llama 3.3 70B como respaldo automático."""
        last_err: Optional[Exception] = None

        # 1. Intentar con Gemini (SDK nuevo google-genai primero, luego google-generativeai)
        keys = config.get_all_gemini_keys()
        if self.gemini_api_key and self.gemini_api_key not in keys:
            keys.insert(0, self.gemini_api_key)

        for key in keys:
            # 1a. SDK moderno google-genai
            try:
                from google import genai as genai_new  # type: ignore
                from google.genai import types as genai_types  # type: ignore
                client = genai_new.Client(api_key=key, http_options=genai_types.HttpOptions(api_version="v1beta", timeout=45_000))
                clean_model = self.model_name.replace("models/", "")
                resp = client.models.generate_content(
                    model=clean_model,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=temperature,
                        response_mime_type="application/json",
                    ),
                )
                if resp and getattr(resp, "text", None):
                    return resp.text
            except ImportError:
                pass
            except Exception as exc:
                last_err = exc
                if "429" in str(exc) or "quota" in str(exc).lower():
                    logger.warning("Cuota Gemini agotada en clave, rotando...")
                    continue

        # 1b. Reintento inteligente multi-clave y multi-modelo con espera automática ante 429 RPM / 503 / SSL
        import time as _time
        models_try = list(dict.fromkeys([self.model_name, "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash"]))
        for round_idx in range(3):
            for m_name in models_try:
                for key in keys:
                    try:
                        import warnings
                        warnings.filterwarnings("ignore", category=FutureWarning)
                        import google.generativeai as genai_old  # type: ignore
                        genai_old.configure(api_key=key, transport="rest")
                        model = genai_old.GenerativeModel(
                            model_name=m_name,
                            generation_config={
                                "temperature": temperature,
                                "response_mime_type": "application/json",
                            },
                        )
                        resp = model.generate_content(prompt)
                        if resp and getattr(resp, "text", None):
                            return resp.text
                    except Exception as exc:
                        last_err = exc
                        err_s = str(exc)
                        logger.warning("Fallo Gemini (%s, ronda %d): %s", m_name, round_idx + 1, err_s[:140])
                        if "404" in err_s or "NOT_FOUND" in err_s:
                            break  # Pasar al siguiente modelo
                        continue
            # Si falló por 429 RPM (límite 5/min) o red transitoria, esperar 15s antes de la siguiente ronda
            if round_idx < 2:
                wait_s = 15 * (round_idx + 1)
                logger.info("⏳ Esperando %ds por límite RPM/red antes de reintentar Gemini...", wait_s)
                _time.sleep(wait_s)

        # 2. Fallback automático a Groq (gratis y ultrarrápido)
        if self.groq_api_key:
            try:
                import requests
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "temperature": temperature,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": "Eres un director documental y guionista viral. Responde SOLO en JSON válido."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    timeout=60,
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
            except Exception as exc:
                last_err = exc
                logger.error("Fallback Groq también falló: %s", exc)

        raise RuntimeError(f"No se pudo generar el guión con ningún proveedor LLM: {last_err}")

    def _build_writer_prompt(
        self,
        topic: str,
        is_short: bool,
        num_scenes: int,
        anti_repetition_context: str = "",
        format_style: str = "documental",
    ) -> str:
        beats_per_scene = 2 if is_short else 3
        total_words = (
            "110-135 palabras totales (estrictamente 42-52 segundos de narración; cada escena máximo 16-20 palabras)"
            if is_short
            else "780-950 palabras totales (5.5-6.8 minutos de documental atrapante en 3 actos)"
        )
        loop_rule = (
            "CIERRE COMPLETO + CTA (OBLIGATORIO): La última escena DEBE primero dar una conclusión clara, satisfactoria "
            "e impactante a la historia (jamás dejarla a medias), y DESPUÉS cerrar con esta frase exacta: "
            "'¿Qué otro enigma quieres que investiguemos? Déjalo en los comentarios y suscríbete.'"
            if format_style not in {"short_tech_ciencia", "short_quiz"}
            else (
                "CIERRE COMPLETO + CTA (OBLIGATORIO): La última escena DEBE concluir bien la historia y DESPUÉS cerrar con: "
                "'¿Qué avance tecnológico quieres que analicemos después? Déjalo en los comentarios y suscríbete.'"
                if format_style == "short_tech_ciencia"
                else "CIERRE COMPLETO + CTA (OBLIGATORIO): La última escena DEBE dar las respuestas y DESPUÉS cerrar con: "
                "'¿Cuántas acertaste? Déjalo en los comentarios y suscríbete para el próximo reto.'"
            )
        )

        # Inyectar aprendizajes reales del Super Analista Diario (growth_brain.json) + semanal
        growth_block = ""
        try:
            _gb_p = Path(__file__).resolve().parents[1] / "data" / "growth_brain.json"
            if _gb_p.is_file():
                _gb = json.loads(_gb_p.read_text(encoding="utf-8")).get("ai_recommendations") or {}
                if _gb:
                    growth_block += (
                        "\nINTELIGENCIA DIARIA DE AUDIENCIA REAL DEL CANAL (APLICAR):\n"
                        f"- Mejora de hoy: {_gb.get('daily_action_summary', '')}\n"
                        f"- Fórmulas de título ganadoras: {_gb.get('winning_title_formulas', [])}\n"
                        f"- Temas/ángulos a potenciar: {_gb.get('topics_to_double_down', [])}\n"
                        f"- Ángulos débiles a evitar: {_gb.get('angles_to_avoid', [])}\n"
                    )
        except Exception:
            pass
        try:
            from pipeline.growth_analyst import load_insights
            ins = load_insights()
            if ins and not growth_block:
                top_titles = [v.get("title", "") for v in (ins.get("top_shorts") or [])[:3] if v.get("title")]
                patterns = ins.get("winning_hook_patterns") or []
                avoid = ins.get("avoid_angles") or []
                directive = ins.get("editorial_directive") or ""
                if top_titles or directive:
                    growth_block = (
                        "\nINTELIGENCIA DE AUDIENCIA REAL DEL CANAL (APLICAR):\n"
                        f"- Directiva semanal: {directive}\n"
                        f"- Títulos que mejor funcionaron: {top_titles}\n"
                        f"- Patrones de gancho ganadores: {patterns}\n"
                        f"- Ángulos con bajo rendimiento a evitar: {avoid}\n"
                    )
        except Exception:
            pass

        return f"""Actúa como un director y guionista de documentales virales (nivel National Geographic, Veritasium, Kurzgesagt y LEMMiNO).
Escribe un guión profesional en español sobre: "{topic}"
Formato: {"YouTube Short / TikTok / Reel vertical (9:16)" if is_short else "Mini-Documental YouTube (16:9)"} | Estilo: {format_style}
Extensión total de narración: {total_words}.
Número exacto de escenas: {num_scenes}, y cada escena debe dividirse en exactamente {beats_per_scene} planos visuales ('planos') sincronizados con lo que se dice en ese instante.

{anti_repetition_context}
{growth_block}

REGLAS INQUEBRANTABLES DE CALIDAD:
1. HOOK INSTANTÁNEO (0-3s): Empieza en medio de la acción o con un dato perturbador/verificable. PROHIBIDO usar clichés como: {', '.join(BANNED_AI_CLICHES[:6])}.
2. RELACIÓN VISUAL 100% LITERAL: Cada plano visual DEBE mostrar EXACTAMENTE el objeto, criatura, lugar o fenómeno que el narrador menciona en esa frase. CERO clips genéricos (nada de paisajes random, oficinas, personas caminando sin sentido).
3. VISUALES 100% VIDEO REAL HD (CERO fotos estáticas ni clips genéricos):
   - Usa "stock_real" o "archivo_real" en TODOS los planos (corremos en CPU optimizada para VIDEO HD real de NASA + Pexels + Pixabay).
   - En cada plano incluye "video_queries": una lista de exactamente 3 búsquedas en inglés ordenadas de la más literal a la más atmosférica (ej. ["black hole accretion disk space", "deep space galaxy rotation", "dark nebula stars cosmos"]).
   - En cada plano incluye "nasa_query": 2-3 palabras en inglés para la biblioteca 4K de la NASA (si el plano es espacial/cósmico/científico/Tierra desde órbita; sino deja "").
   - En cada plano mantén "video_query" igual a la primera query de "video_queries".
   - En cada escena añade "hud_dato": un dato científico impactante y real de 2-4 palabras en MAYÚSCULAS para mostrar en pantalla tipo telemetría (ej. "100 MILLONES °C", "250M AÑOS LUZ", "4,000 M PROFUNDIDAD"), o "" si no aplica.
4. {loop_rule}
5. PROSODIA HABLADA: Frases claras, rítmicas, sin acotaciones entre corchetes dentro de 'narracion'. Usa emoción por escena ('emocion_voz'): intriga | asombro | tension | revelacion.

Devuelve ÚNICAMENTE este JSON válido:
{{
  "titulo": "Título cinematográfico (máx 65 caracteres)",
  "categoria": "{format_style}",
  "estilo_maestro": "Descripción en inglés de la paleta cromática, cámara, lentes e iluminación fija para TODO el video (ej. 35mm documentary film, moody cyan-amber teal grading, volumetric lighting, ultra sharp 8k)",
  "hook_resumen": "Resumen en 1 línea del gancho inicial",
  "escenas": [
    {{
      "numero": 1,
      "narracion": "Texto exacto que leerá el narrador en esta escena...",
      "emocion_voz": "intriga",
      "hud_dato": "250M AÑOS LUZ",
      "sfx": "braam",
      "camara": "zoom_in_dramatico",
      "planos": [
        {{
          "sub_numero": 1,
          "frase_ancla": "Fragmento de la narración que corresponde a este plano",
          "tipo_visual": "stock_real",
          "descripcion_visual": "Ultra-detailed 8k documentary still prompt in English matching the exact subject",
          "video_query": "black hole accretion disk space",
          "video_queries": ["black hole accretion disk space", "deep space galaxy rotation", "dark nebula stars cosmos"],
          "nasa_query": "black hole",
          "wiki_query": "Exact scientific/historical entity name in English or empty",
          "palabras_prohibidas": ["generic", "cartoon", "office", "fitness"]
        }}
      ]
    }}
  ],
  "seo": {{
    "titulo_youtube": "Título de alto CTR sin clickbait barato",
    "descripcion": "Descripción optimizada con resumen intrigante y hashtags",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
    "comentario_fijado": "Pregunta polarizante o dato extra para disparar comentarios"
  }}
}}"""

    def _critique_and_polish(self, draft: Dict[str, Any], is_short: bool) -> Dict[str, Any]:
        """Agente 2: Crítico de retención que audita clichés, fuerza del hook y coherencia visual."""
        full_text = " ".join(s.get("narracion", "") for s in draft.get("escenas", [])).lower()
        found_cliches = [c for c in BANNED_AI_CLICHES if c in full_text]

        critic_prompt = f"""Actúa como un editor jefe de retención en YouTube (experto en AVD >85% y narrativa visual).
Audita el siguiente guión JSON para un video {"Short vertical" if is_short else "Documental 16:9"}:

{json.dumps(draft, ensure_ascii=False)}

Clichés detectados automáticamente: {found_cliches}

TU TAREA:
1. Evalúa el Hook de la Escena 1 del 1 al 10.
2. Verifica que CADA plano tenga relación LITERAL con su 'frase_ancla' (no imágenes genéricas).
3. Elimina cualquier cliché de IA y fortalece verbos e imágenes mentales.
4. Si el score es menor a 8 O hay clichés O los planos son genéricos, devuelve el JSON COMPLETO MEJORADO con la misma estructura exacta.
5. Añade el campo raíz "auditoria": {{"hook_score": 9, "mejoras_aplicadas": ["..."]}}.

Responde ÚNICAMENTE con el JSON completo válido."""

        try:
            raw = self._call_llm(critic_prompt, temperature=0.45)
            polished = _extract_json_block(raw)
            if isinstance(polished, dict) and polished.get("escenas"):
                return polished
        except Exception as exc:
            logger.warning("Agente crítico falló (%s), usando borrador original.", exc)
        return draft

    def _normalize_for_legacy_pipeline(self, story: Dict[str, Any]) -> Dict[str, Any]:
        """
        Garantiza 100% compatibilidad con VisualDirector, VideoAssembler y VoiceGenerator actuales,
        conservando además la lista detallada de `planos` para el nuevo motor multi-plano.
        """
        master_style = story.get("estilo_maestro", "")
        for idx, scene in enumerate(story.get("escenas", []), start=1):
            scene.setdefault("numero", idx)
            scene.setdefault("estilo_maestro", master_style)
            scene["hud_dato"] = str(scene.get("hud_dato") or "").strip()[:32]
            planos = scene.get("planos") or []
            if planos:
                for p in planos:
                    vqs = p.get("video_queries")
                    if not isinstance(vqs, list):
                        vqs = []
                    primary_q = str(p.get("video_query") or "").strip()
                    if primary_q and primary_q not in vqs:
                        vqs.insert(0, primary_q)
                    p["video_queries"] = [str(q).strip() for q in vqs if str(q).strip()][:4]
                    if p["video_queries"] and not primary_q:
                        p["video_query"] = p["video_queries"][0]
                    p["nasa_query"] = str(p.get("nasa_query") or "").strip()
                p0 = planos[0]
                scene.setdefault("descripcion_visual_a", p0.get("descripcion_visual") or p0.get("prompt_video_ia", ""))
                scene.setdefault("video_query", p0.get("video_query", ""))
                scene.setdefault("nasa_query", p0.get("nasa_query", ""))
                scene.setdefault("wiki_query", p0.get("wiki_query", ""))
                scene.setdefault("prompt_video_ia", p0.get("prompt_video_ia", ""))
                scene.setdefault("tipo_visual", p0.get("tipo_visual", "stock_real"))
                if len(planos) > 1:
                    scene.setdefault("descripcion_visual_b", planos[1].get("descripcion_visual") or planos[1].get("prompt_video_ia", ""))
        # Garantizar que la última escena cierre con el llamado a la acción sincronizado con la tarjeta final
        scenes = story.get("escenas") or []
        if scenes:
            last_narr = str(scenes[-1].get("narracion", "")).strip()
            if "comentarios" not in last_narr.lower():
                cat = str(story.get("categoria", "")).lower()
                if "tech" in cat:
                    cta_line = "¿Qué avance tecnológico quieres que analicemos después? Déjalo en los comentarios y suscríbete."
                elif "quiz" in cat:
                    cta_line = "¿Cuántas acertaste? Déjalo en los comentarios y suscríbete para el próximo reto."
                else:
                    cta_line = "¿Qué otro enigma quieres que investiguemos? Déjalo en los comentarios y suscríbete."
                sep = " " if last_narr.endswith((".", "!", "?")) else ". "
                scenes[-1]["narracion"] = f"{last_narr}{sep}{cta_line}".strip()
        story.setdefault("moraleja", story.get("hook_resumen", "La realidad supera a la ficción."))
        return story

    def generate_script(
        self,
        topic: str,
        is_short: bool = True,
        num_scenes: Optional[int] = None,
        anti_repetition_context: str = "",
        format_style: str = "documental",
        run_critic: bool = True,
    ) -> Dict[str, Any]:
        """Genera un guión de nivel profesional con 2 agentes."""
        scenes_count = num_scenes or (7 if is_short else 12)
        writer_prompt = self._build_writer_prompt(
            topic=topic,
            is_short=is_short,
            num_scenes=scenes_count,
            anti_repetition_context=anti_repetition_context,
            format_style=format_style,
        )
        logger.info("Agente 1 (Guionista) redactando '%s' (%d escenas)...", topic, scenes_count)
        raw_draft = self._call_llm(writer_prompt, temperature=0.78)
        draft = _extract_json_block(raw_draft)

        if run_critic:
            logger.info("Agente 2 (Crítico de Retención) auditando y puliendo guión...")
            draft = self._critique_and_polish(draft, is_short=is_short)

        return self._normalize_for_legacy_pipeline(draft)
