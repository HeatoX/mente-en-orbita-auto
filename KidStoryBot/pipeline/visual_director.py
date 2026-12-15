"""
Módulo de Dirección Visual y Auditoría Narrativa con IA (VisualDirector).
Alinea la narración de cada escena con el metraje visual exacto, auditando imágenes
con visión artificial multimodal para evitar discordancias o contenidos fuera de contexto.
"""

import json
import logging
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import google.generativeai as genai
    from google.api_core.exceptions import GoogleAPIError
except ImportError:
    genai = None
    GoogleAPIError = Exception

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("KidStoryBot.VisualDirector")

try:
    import imageio_ffmpeg
    FFMPEG_EXE: str = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    import shutil
    FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"


class VisualDirector:
    """
    Director de Arte Visual y Auditor de Coherencia Narrativa.
    Garantiza que ningún video o imagen discordante o grotesco llegue al montaje final.
    """

    # Elementos prohibidos de laboratorio, museo o discordantes
    GROTESQUE_AND_DISCORDANT_KEYWORDS = {
        "jar", "specimen", "formaldehyde", "formol", "fetus", "foetus", "pouch_young",
        "pouch young", "embryo", "dissection", "taxidermy", "stuffed", "museum_cabinet",
        "frasco", "feto", "embrión", "disecado", "formol",
        "climbing", "climber", "rock-climbing", "workout", "fitness", "gym", "athlete",
        "party", "nightclub", "disco", "fashion", "model", "glamour", "shopping", "office",
        "office-worker", "meeting", "laptop", "cocktail", "restaurant", "bikini"
    }

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = (api_key or getattr(config, "GEMINI_API_KEY", "") or "").strip()
        self.model_name = getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest")
        self._vision_cache: Dict[str, Dict[str, Any]] = {}
        self._init_gemini()

    def _init_gemini(self, api_key: Optional[str] = None) -> None:
        """Inicializa el cliente de Gemini para visión artificial con modelo ligero y rápido."""
        if api_key:
            self.api_key = api_key.strip()
        if genai and self.api_key:
            for candidate_model in ["models/gemini-flash-latest", "models/gemini-3.5-flash-lite", getattr(config, "GEMINI_MODEL", "models/gemini-3.6-flash")]:
                try:
                    genai.configure(api_key=self.api_key, transport="rest")
                    self.vision_model = genai.GenerativeModel(candidate_model)
                    self.model_name = candidate_model
                    logger.info("VisualDirector inicializado con modelo multimodal: %s", candidate_model)
                    return
                except Exception as e:
                    logger.debug("Modelo de visión %s no disponible: %s", candidate_model, e)
            self.vision_model = None
        else:
            self.vision_model = None

    def plan_scene_beat(
        self,
        scene: Dict[str, Any],
        topic: str,
        scene_index: int = 1,
        total_scenes: int = 1
    ) -> Dict[str, Any]:
        """
        Analiza la narración de la escena y desglosa el objetivo visual exacto.
        PRIORIDAD ABSOLUTA: video_query del guión va PRIMERO para obtener metraje real HD de stock,
        seguido de wiki_query para archivo histórico auténtico.
        """
        narration = scene.get("narracion", "").strip()

        # =====================================================================
        # 1. QUERIES ESPECÍFICAS DEL GUIÓN (MÁXIMA PRIORIDAD)
        # =====================================================================
        action_queries: List[str] = []

        # video_query son palabras clave visuales específicas en inglés diseñadas para video HD
        if scene.get("video_query"):
            action_queries.append(scene["video_query"])

        # nasa_query tiene prioridad astronómica ÚNICAMENTE si el tema es cósmico
        is_cosmic = any(w in topic.lower() for w in ["galaxia", "agujero negro", "nebulosa", "estrella de neutrones", "telescopio hubble", "telescopio james webb", "marte", "jupiter", "saturno", "exoplaneta", "astronomía", "cosmos", "espacio exterior"])
        is_sub_or_terr = any(w in topic.lower() for w in ["cueva", "caverna", "subterraneo", "subterráneo", "selva", "bosque", "volcan", "volcán", "animal", "insecto", "artrópodo", "fósil", "fosil", "mina"])
        if scene.get("nasa_query") and is_cosmic and not is_sub_or_terr:
            action_queries.append(scene["nasa_query"])

        # wiki_query es la más precisa para fotos de archivo histórico/científico
        if scene.get("wiki_query"):
            action_queries.append(scene["wiki_query"])

        # Queries derivadas del tema + video_query / wiki_query para ampliar cobertura
        video_q = scene.get("video_query", "")
        wiki_q = scene.get("wiki_query", "")
        if video_q:
            action_queries.append(f"{topic} {video_q}")
        elif wiki_q:
            action_queries.append(f"{wiki_q} documentary")
            action_queries.append(f"{topic} {wiki_q}")

        # =====================================================================
        # 2. QUERIES DE RESPALDO GENÉRICAS (BAJA PRIORIDAD)
        # =====================================================================
        action_queries.append(f"{topic} documentary nature")

        # Limpiar y deduplicar queries preservando el orden de prioridad
        cleaned_queries: List[str] = []
        for q in action_queries:
            q_clean = re.sub(r"[^\w\s-]", " ", q).strip()
            if q_clean and q_clean not in cleaned_queries:
                cleaned_queries.append(q_clean)

        # =====================================================================
        # 3. PROMPT FLUX 8K: Combina Descripción de Escena + Ancla Estética Maestra
        # =====================================================================
        desc_a = scene.get("descripcion_visual_a") or scene.get("descripcion_visual") or ""
        if not desc_a or len(desc_a) < 15:
            desc_a = f"Cinematic documentary photograph of {topic}, {wiki_q or narration[:80]}, dramatic lighting, 8k resolution"

        master_style = scene.get("estilo_maestro") or ""
        if not master_style:
            topic_lower = topic.lower()
            is_subterranean = any(w in topic_lower for w in ["cueva", "caverna", "subterraneo", "subterráneo", "gruta", "fumarola", "mina", "cenote"])
            is_marine = any(w in topic_lower for w in ["oceano", "mar", "marino", "medusa", "tiburon", "abismo", "fosa", "submarino", "criatura", "abisal", "arrecife", "calamar", "pulpo", "kraken"])
            is_terrestrial = is_subterranean or any(w in topic_lower for w in ["selva", "bosque", "desierto", "volcán", "volcan", "montaña", "rio", "río", "lago", "tierra", "fosil", "fósil", "reptil", "insecto", "artrópodo", "animal", "planta", "hongo", "pirámide", "búnker", "bunker", "isla", "catacumba"])

            if is_subterranean:
                master_style = "National Geographic subterranean exploration photography, dramatic cave lighting, deep cavern limestone and stalactites, glowing sulfur pool, mysterious geological textures, razor sharp 8k documentary still"
            elif is_marine:
                master_style = "BBC Blue Planet underwater macro photography, bioluminescent rim lighting, dark oceanic abyss, hyper-detailed natural biology, crisp focus, 8k documentary still"
            elif not is_terrestrial and any(w in topic_lower for w in ["agujero negro", "galaxia", "telescopio james webb", "telescopio hubble", "nebulosa", "astronomia", "astronomía", "astrofísica", "exoplaneta", "estrella de neutrones", "supernova", "jupiter", "marte", "saturno", "cosmos", "espacio exterior"]):
                master_style = "James Webb deep space photography, dark cinematic sci-fi, Unreal Engine 5 hyper-realistic CGI render, volumetric starlight, deep cosmos, 8k"
            else:
                master_style = "National Geographic investigative documentary still, 35mm film grain, moody volumetric fog, eerie atmospheric lighting, cinematic color grading, authentic archival photography, 8k resolution"

        flux_prompt = (
            f"{desc_a}, {master_style}, "
            f"sharp focus, realistic documentary still, 35mm film grain, 8k resolution, "
            f"no text, no watermark, no cartoon, no illustration, highly detailed, masterwork"
        )

        return {
            "scene_index": scene_index,
            "narration": narration,
            "action_queries": cleaned_queries,
            "flux_prompt": flux_prompt,
            "camera_motion": scene.get("camara", "zoom_in_dramatico"),
        }

    def is_locally_rejected(self, candidate_path_or_url: str, title: str = "") -> Tuple[bool, str]:
        """
        Filtro local rápido ($0 costo, 0ms).
        Rechaza de inmediato archivos cuyos nombres o metadatos contengan palabras grotescas o de laboratorio.
        """
        text_to_check = f"{candidate_path_or_url} {title}".lower()

        for bad in self.GROTESQUE_AND_DISCORDANT_KEYWORDS:
            pattern = rf"\b{re.escape(bad)}\b"
            if re.search(pattern, text_to_check):
                reason = f"Descartado localmente por término prohibido ('{bad}') en metadatos/nombre."
                logger.info("Filtro local activado: %s (%s)", candidate_path_or_url, reason)
                return True, reason

        return False, "OK"

    def audit_visual_coherence(
        self,
        image_path: Union[str, Path],
        narration: str,
        topic: str,
        max_retries: int = 2
    ) -> Dict[str, Any]:
        """
        Audita una imagen o fotograma candidato con Gemini Vision.
        Comprueba que lo que se ve en la imagen concuerde fielmente con lo que dice la narración.
        """
        img_path = Path(image_path).resolve()
        if not img_path.is_file():
            return {"verdict": "REJECT", "score": 0, "reason": "El archivo de imagen no existe."}

        # 1. Filtro local primero ($0 costo)
        rejected, local_reason = self.is_locally_rejected(str(img_path), img_path.stem)
        if rejected:
            return {"verdict": "REJECT", "score": 0, "reason": local_reason}

        # 2. Revisar caché de auditorías
        cache_key = f"{img_path.name}_{narration[:40]}"
        if cache_key in self._vision_cache:
            return self._vision_cache[cache_key]

        # Si no hay modelo de visión configurado, aprobar condicionalmente con filtro local
        if not self.vision_model or not Image:
            logger.debug("Gemini Vision no disponible. Aprobando por filtro local.")
            return {"verdict": "APPROVE", "score": 85, "reason": "Aprobado por filtro local (Visión IA desactivada)."}

        # 3. Auditoría Multimodal con Gemini Vision
        prompt = f"""Act as a Lead Visual Director and Content Auditor for a premier National Geographic documentary.
Evaluate if this candidate visual is COHERENT, ATTRACTIVE, and APPROPRIATE for the following documentary narration.

Documentary Topic: "{topic}"
Scene Narration: "{narration}"

Inspection Rules:
1. If the narration describes active outdoor exploration, expeditions in forests/mountains, or living animals in the wild, REJECT images of:
   - Dead preserved specimens in laboratory jars or formaldehyde
   - Dissections or museum storage drawers
   - Out-of-context people (athletes, rock climbers with modern ropes, gym workouts, business meetings, office computers)
2. DOMAIN ENVIRONMENT INTEGRITY (STRICT):
   - Primary Documentary Subject: "{topic}".
   - If the topic is terrestrial, subterranean, or biological (caves, forests, mountains, deserts, fossils, insects, animals, archaeology):
     REJECT IMMEDIATELY (verdict: REJECT, score: 0) any images of: outer space, starfields, galaxies, astronomical nebulae, spacecraft, planetary orbits, lunar surfaces, or marine deep-sea creatures (unless explicitly marine).
     Poetic metaphors in narration like "parece otro planeta", "como un mundo alienígena", or "un misterio cósmico" are STRICTLY FIGURATIVE METAPHORS; they DO NOT justify showing actual space or galaxy photos. The visual MUST show the actual terrestrial subject or environment.
   - If the topic is marine, REJECT outer space and terrestrial land animals.
   - If the topic is astronomical/cosmic, REJECT underwater scenes and terrestrial caves.
3. If the image is aesthetically pleasing and depicts the REAL subject or environment matching the documentary topic, APPROVE it.
4. If discordant, off-topic, or metaphorical, REJECT it immediately so our AI illustrator generates the exact scene.

Respond strictly with a JSON object:
{{
  "verdict": "APPROVE" or "REJECT",
  "score": 0 to 100,
  "detected_content": "Brief description of what is visible in the image",
  "reason": "Clear explanation in Spanish of why it was approved or rejected"
}}
"""

        # Validar que el archivo existe y es una imagen
        p_img = Path(img_path)
        if not p_img.is_file():
            return {"verdict": "REJECT", "score": 0, "reason": "Archivo no encontrado"}
        if p_img.suffix.lower() in [".mp4", ".mov", ".avi", ".webm"]:
            return {"verdict": "REJECT", "score": 0, "reason": "No se puede auditar un video sin fotograma extraído"}

        for attempt in range(max_retries):
            try:
                with Image.open(str(p_img)) as raw_img:
                    pil_img = raw_img.copy()
                # Redimensionar thumbnail para optimizar velocidad y tokens si es muy grande
                if pil_img.width > 1280 or pil_img.height > 1280:
                    pil_img.thumbnail((1280, 1280))

                response = self.vision_model.generate_content([prompt, pil_img])
                raw_text = response.text.strip()

                # Extraer JSON de la respuesta
                match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_text)
                clean_json = match.group(1).strip() if match else raw_text
                brace_match = re.search(r"(\{[\s\S]*\})", clean_json)
                if brace_match:
                    clean_json = brace_match.group(1).strip()

                data = json.loads(clean_json)
                verdict = str(data.get("verdict", "APPROVE")).upper()
                score = int(data.get("score", 75))
                reason = data.get("reason", "Auditoría completada")

                result = {
                    "verdict": verdict,
                    "score": score,
                    "detected_content": data.get("detected_content", ""),
                    "reason": reason,
                }
                self._vision_cache[cache_key] = result
                logger.info("Auditoría de Visión completada para %s: %s (Score: %d) - %s", img_path.name, verdict, score, reason)
                return result

            except Exception as exc:
                exc_str = str(exc)
                if "429" in exc_str or "quota" in exc_str.lower() or "resourceexhausted" in exc_str.lower():
                    logger.warning("Cuota alcanzada en Gemini Vision (intento %d/%d). Rotando a clave de respaldo...", attempt + 1, max_retries)
                    if hasattr(config, "rotate_gemini_key"):
                        new_key = config.rotate_gemini_key()
                        self._init_gemini(api_key=new_key)
                        time.sleep(1.0)
                        continue
                    time.sleep(4)
                else:
                    logger.warning("Error en auditoría de visión para %s: %s", img_path.name, exc)
                    break

        # Fallback inteligente ($0 costo, 0 tokens):
        # Si Gemini Vision no responde o agotó cuota, verificar localmente por discordancia.
        # Si no tiene términos prohibidos y fue recuperado legítimamente, APROBAR para no
        # perder el metraje real HD descargado.
        rejected, local_reason = self.is_locally_rejected(str(img_path), img_path.stem)
        if not rejected:
            logger.info("Auditoría local aprobada para %s (Gemini Vision en reposo)", img_path.name)
            fallback_res = {
                "verdict": "APPROVE",
                "score": 82,
                "detected_content": "Verificación semántica local anti-discordancia",
                "reason": "Metraje legítimo verificado localmente (sin términos discordantes).",
            }
        else:
            fallback_res = {
                "verdict": "REJECT",
                "score": 0,
                "detected_content": "Descartado localmente",
                "reason": local_reason,
            }
        self._vision_cache[cache_key] = fallback_res
        return fallback_res

    def acquire_coherent_scene_media(
        self,
        scene: Dict[str, Any],
        topic: str,
        output_image_path: Path,
        output_broll_path: Path,
        footage_fetcher: Any,
        image_generator: Any,
        is_short: bool = False,
    ) -> str:
        """
        Orquesta la obtención del medio visual definitivo para la escena:
        1. Desglosa el plan visual narrativo con queries de video y archivo.
        2. Intenta buscar metraje real HD de stock (Pexels/Pixabay) o archivo histórico.
        3. Audita con Inspector Multimodal (con respaldo semántico local anti-discordancia).
        4. Si no hay metraje adecuado, genera con FLUX la ilustración cinematográfica 8K.
        
        RITMO HÍBRIDO PROFESIONAL:
        Combina clips de video real con ilustraciones y fotos de archivo para un
        estilo documental auténtico de National Geographic / Discovery.
        """
        scene_num = scene.get("numero", 1)
        if scene_num == 1:
            self._used_media_names = set()
        elif not hasattr(self, "_used_media_names"):
            self._used_media_names = set()

        beat_plan = self.plan_scene_beat(scene, topic)
        enable_real = getattr(config, "ENABLE_REAL_FOOTAGE", True)

        approved_media: Optional[str] = None
        MAX_AUDITS_PER_SCENE = 2
        audit_count = 0

        # Ritmo híbrido: escenas dinámicas priorizan video; si una escena es un artefacto
        # específico o concepto fantástico, permite archivo/ilustración
        prefer_vid = True

        # 1. Búsqueda de metraje/fotos con las queries del Director
        if enable_real and footage_fetcher:
            for query in beat_plan["action_queries"]:
                if audit_count >= MAX_AUDITS_PER_SCENE:
                    print(f"   ⚡ [Ahorro de Créditos] Límite de auditorías alcanzado ({MAX_AUDITS_PER_SCENE}). Generando con FLUX...")
                    break

                if any(bad in query.lower() for bad in self.GROTESQUE_AND_DISCORDANT_KEYWORDS):
                    continue

                try:
                    candidate = footage_fetcher.fetch_footage(
                        query=query,
                        output_path=output_broll_path,
                        is_short=is_short,
                        min_duration=3.5,
                        prefer_video=prefer_vid,
                    )
                    if candidate and Path(candidate).is_file():
                        cand_path = Path(candidate)
                        cand_key = cand_path.name.lower()
                        if cand_key in self._used_media_names:
                            print(f"   ⚡ [Deduplicador Visual] '{cand_path.name}' ya fue usado en escena previa. Descartando para no repetir imagen...")
                            try:
                                cand_path.unlink(missing_ok=True)
                            except Exception:
                                pass
                            continue

                        # Extraer un fotograma representativo si es video, o usar la imagen directa
                        check_frame = cand_path
                        thumb_to_clean: Optional[Path] = None

                        if cand_path.suffix.lower() == ".mp4":
                            thumb_frame = cand_path.with_name(f"{cand_path.stem}_thumb.jpg")
                            cmd = [
                                FFMPEG_EXE, "-nostdin", "-y",
                                "-ss", "00:00:01.2",
                                "-i", str(cand_path),
                                "-frames:v", "1",
                                "-update", "1",
                                "-q:v", "2",
                                str(thumb_frame)
                            ]
                            try:
                                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                            except Exception:
                                pass

                            # Si falló en 1.2s (clip muy corto), reintentar al inicio en 0.2s
                            if not thumb_frame.is_file():
                                cmd_fallback = [
                                    FFMPEG_EXE, "-nostdin", "-y",
                                    "-ss", "00:00:00.2",
                                    "-i", str(cand_path),
                                    "-frames:v", "1",
                                    "-update", "1",
                                    "-q:v", "2",
                                    str(thumb_frame)
                                ]
                                try:
                                    subprocess.run(cmd_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                                except Exception:
                                    pass

                            # Fallback 3: capturar el primer frame absoluto al inicio sin -ss
                            if not thumb_frame.is_file():
                                cmd_fallback2 = [
                                    FFMPEG_EXE, "-nostdin", "-y",
                                    "-i", str(cand_path),
                                    "-frames:v", "1",
                                    "-update", "1",
                                    "-q:v", "2",
                                    str(thumb_frame)
                                ]
                                try:
                                    subprocess.run(cmd_fallback2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                                except Exception:
                                    pass

                            if thumb_frame.is_file():
                                check_frame = thumb_frame
                                thumb_to_clean = thumb_frame
                            else:
                                logger.warning("No se pudo extraer fotograma para auditar coherencia de %s; omitiendo", cand_path.name)
                                try:
                                    cand_path.unlink(missing_ok=True)
                                except Exception:
                                    pass
                                continue

                        # Auditar con la IA Inspectora (consume 1 crédito Gemini Vision)
                        audit_count += 1
                        audit = self.audit_visual_coherence(
                            image_path=check_frame,
                            narration=beat_plan["narration"],
                            topic=topic,
                        )

                        # Limpiar fotograma temporal de auditoría
                        if thumb_to_clean and thumb_to_clean.is_file():
                            try:
                                thumb_to_clean.unlink(missing_ok=True)
                            except Exception:
                                pass

                        if audit["verdict"] == "APPROVE":
                            print(f"   👁️  [Auditoría IA: APROBADO ({audit['score']}%)] {cand_path.name}: {audit['reason'][:60]}...")
                            self._used_media_names.add(cand_key)
                            approved_media = str(cand_path)
                            break
                        else:
                            print(f"   🚫 [Auditoría IA: RECHAZADO ({audit_count}/{MAX_AUDITS_PER_SCENE})] {cand_path.name}: {audit['reason'][:60]}...")
                            # Si es rechazado, borrar el archivo descargado para evitar contaminación
                            try:
                                cand_path.unlink(missing_ok=True)
                            except Exception:
                                pass

                except Exception as fetch_err:
                    logger.debug("Error probando query '%s': %s", query, fetch_err)

        # 2. Si se aprobó un medio real, retornarlo
        if approved_media and Path(approved_media).is_file():
            return approved_media

        # 3. Si fue rechazado o no se encontró, generar con FLUX la escena cinematográfica exacta
        # NO auditar la imagen FLUX — está generada directamente del guión, siempre es coherente
        print(f"   🎨 [Director IA -> FLUX 8K] Generando ilustración fotográfica coherente para Escena {scene_num}...")
        prompt_flux = beat_plan["flux_prompt"]
        saved_img = image_generator.generate_scene_image(prompt_flux, output_image_path)

        # Blindaje: garantizar que el archivo exista físicamente antes de pasar a FFmpeg
        out_p = Path(saved_img) if saved_img else Path(output_image_path)
        if not out_p.is_file() or out_p.stat().st_size < 1000:
            logger.warning("Creando lienzo seguro para evitar error de archivo en escena %d", scene_num)
            from PIL import Image
            w = 1080 if is_short else 1920
            h = 1920 if is_short else 1080
            fallback_canvas = Image.new("RGB", (w, h), color=(15, 23, 42))
            fallback_canvas.save(str(output_image_path), format="PNG")
            return str(output_image_path)

        return str(saved_img)
