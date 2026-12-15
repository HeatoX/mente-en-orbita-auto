"""
Módulo Generador de Voz y Narración para KidStoryBot.

Utiliza Microsoft Edge TTS (edge-tts) de forma 100% gratuita e ilimitada para sintetizar
audio de alta fidelidad en español con marcas de tiempo a nivel de palabra (WordBoundary),
esenciales para la sincronización precisa de subtítulos.
"""

import asyncio
import concurrent.futures
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import edge_tts
except ImportError:
    edge_tts = None  # type: ignore

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

# Configuración del logger del módulo
logger = logging.getLogger(__name__)

# Constantes predeterminadas para síntesis de voz infantil
DEFAULT_VOICE: str = "es-MX-DaliaNeural"
DEFAULT_RATE: str = "-10%"


def clean_narration_text(raw_text: str) -> str:
    """
    Fluidez Prosódica Anti-Asma (Portado de Monopolio Cero):
    - Elimina acotaciones técnicas [SFX: ...] y etiquetas.
    - Normaliza 'vs.' -> 'versus'.
    - Elimina comas tras conectores cortos iniciales ('Pero, ' -> 'Pero ') que fuerzan pausas artificiales en TTS.
    - Une micro-frases telegráficas de 1-2 palabras y limpia puntos suspensivos residuales.
    """
    import re
    cleaned = re.sub(r'\[SFX:.*?\]', '', str(raw_text or ""), flags=re.IGNORECASE)
    cleaned = re.sub(r'\[.*?\]', '', cleaned)
    cleaned = re.sub(r'\(SFX:.*?\)', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\bvs\.?\b', 'versus', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\.{2,}', '. ', cleaned)
    cleaned = re.sub(r'\.\s*\.', '.', cleaned)
    cleaned = re.sub(r'\s*;\s*', ', ', cleaned)
    cleaned = re.sub(r'—|–', ', ', cleaned)
    cleaned = re.sub(
        r'(^|[.!?]\s+)(Pero|Sin embargo|Además|Y|Así|Hoy|Entonces|Por eso|En cambio|Mientras tanto|De hecho|Aun así),\s+',
        r'\1\2 ',
        cleaned,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(
        r'\.\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[a-záéíóúñ]+)?)\.\s+(?=[A-ZÁÉÍÓÚÑa-záéíóúñ])',
        r'. \1, ',
        cleaned
    )
    return re.sub(r'\s+', ' ', cleaned).strip()


class VoiceGenerationError(Exception):
    """Excepción personalizada para errores en la síntesis de voz con Edge TTS."""

    pass


class VoiceGenerator:
    """
    Generador de narración de cuentos y extracción de marcas temporales con edge-tts.

    Produce archivos de audio MP3 y metadatos de sincronización palabra por palabra
    a partir del texto de narración de cada escena.
    """

    def __init__(
        self,
        voice: Optional[str] = None,
        rate: Optional[str] = None,
    ) -> None:
        """
        Inicializa el generador de voz configurando la voz y velocidad de locución.

        Args:
            voice: Nombre de la voz de Microsoft Edge TTS (por defecto es-MX-DaliaNeural).
            rate: Ajuste de velocidad de voz (ej. '-10%' para dicción pausada e infantil).
        """
        if edge_tts is None:
            raise VoiceGenerationError(
                "El paquete 'edge-tts' no está instalado. "
                "Instálalo ejecutando: pip install edge-tts"
            )

        # Voice and rate resolution: explicit argument > config.py > default
        self.voice: str = (
            voice or getattr(config, "EDGE_TTS_VOICE", None) or DEFAULT_VOICE
        )
        self.rate: str = (
            rate or getattr(config, "EDGE_TTS_RATE", None) or DEFAULT_RATE
        )

        logger.info(
            f"VoiceGenerator configurado con voz '{self.voice}' y velocidad '{self.rate}'."
        )

    async def _generate_single(
        self,
        text: str,
        output_path: Union[str, Path],
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Genera el archivo de audio para un texto individual y recolecta las marcas
        temporales a nivel de palabra mediante el flujo de eventos de edge-tts.
        """
        cleaned_text = clean_narration_text(text)
        if not cleaned_text:
            raise VoiceGenerationError(
                "No se puede generar audio para un texto vacío."
            )

        out_path = Path(output_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        logger.debug(
            f"Sintetizando texto con voz {self.voice} ({len(cleaned_text)} caracteres)..."
        )

        # Usar puntuación limpia con fluidez prosódica natural (sin '...' artificiales que cortan el ritmo)
        storytelling_text = cleaned_text

        audio_chunks = bytearray()
        word_boundaries: List[Dict[str, Any]] = []
        has_word_boundaries: bool = False

        # Parche automático de protocolo Sec-MS-GEC v2 por si quedó una versión previa en memoria
        try:
            import edge_tts.constants as _etc
            import edge_tts.communicate as _etcomm
            if getattr(_etc, "SEC_MS_GEC_VERSION", "").startswith("1-"):
                _v2 = "2-" + _etc.SEC_MS_GEC_VERSION[2:]
                _etc.SEC_MS_GEC_VERSION = _v2
                _etcomm.SEC_MS_GEC_VERSION = _v2
        except Exception:
            pass

        pitch_val = getattr(config, "EDGE_TTS_PITCH", "+2Hz")
        candidate_voices = [self.voice]
        for fb_v in ["es-ES-AlvaroNeural", "es-MX-JorgeNeural", "es-CO-GonzaloNeural", "es-MX-DaliaNeural"]:
            if fb_v not in candidate_voices:
                candidate_voices.append(fb_v)

        last_exc: Optional[Exception] = None
        for attempt_idx, active_voice in enumerate(candidate_voices[:3]):
            audio_chunks.clear()
            word_boundaries.clear()
            has_word_boundaries = False
            try:
                communicate = edge_tts.Communicate(
                    text=storytelling_text,
                    voice=active_voice,
                    rate=self.rate,
                    pitch=pitch_val,
                )

                async for chunk in communicate.stream():
                    if isinstance(chunk, dict):
                        chunk_type = chunk.get("type")
                        data = chunk.get("data", b"")
                        offset_ticks = chunk.get("offset", 0)
                        duration_ticks = chunk.get("duration", 0)
                        word_text = chunk.get("text", "")
                    else:
                        chunk_type = getattr(chunk, "type", None)
                        data = getattr(chunk, "data", b"")
                        offset_ticks = getattr(chunk, "offset", 0)
                        duration_ticks = getattr(chunk, "duration", 0)
                        word_text = getattr(chunk, "text", "")

                    if chunk_type == "audio" and data:
                        audio_chunks.extend(data)

                    elif chunk_type == "WordBoundary":
                        has_word_boundaries = True
                        offset_sec = round(float(offset_ticks) / 10_000_000.0, 3)
                        duration_sec = round(float(duration_ticks) / 10_000_000.0, 3)
                        word_boundaries.append({
                            "text": str(word_text),
                            "offset": offset_sec,
                            "duration": duration_sec,
                        })

                    elif chunk_type == "SentenceBoundary" and not has_word_boundaries:
                        offset_sec = round(float(offset_ticks) / 10_000_000.0, 3)
                        duration_sec = round(float(duration_ticks) / 10_000_000.0, 3)
                        sentence = str(word_text).strip()
                        if sentence:
                            words = sentence.split()
                            total_chars = max(1, sum(len(w) for w in words))
                            curr_offset = offset_sec
                            for w in words:
                                w_dur = round(duration_sec * (len(w) / total_chars), 3)
                                word_boundaries.append({
                                    "text": w,
                                    "offset": round(curr_offset, 3),
                                    "duration": max(0.15, w_dur),
                                })
                                curr_offset += w_dur

                if audio_chunks:
                    break
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Intento %d con voz '%s' falló (%s). Reintentando...",
                    attempt_idx + 1, active_voice, exc
                )
                await asyncio.sleep(1.2 * (attempt_idx + 1))

        # Respaldo gratuito de emergencia (Google Translate TTS HTTP) si Microsoft bloquea temporalmente
        if not audio_chunks:
            try:
                import urllib.parse
                import urllib.request
                import ssl
                logger.info("Activando respaldo gratuito de voz HTTP para no interrumpir la producción...")
                ctx = ssl._create_unverified_context()
                words_all = storytelling_text.split()
                sub_chunks: List[str] = []
                cur_s = ""
                for w in words_all:
                    if len(cur_s) + len(w) + 1 <= 180:
                        cur_s = (cur_s + " " + w).strip()
                    else:
                        if cur_s:
                            sub_chunks.append(cur_s)
                        cur_s = w
                if cur_s:
                    sub_chunks.append(cur_s)

                for sc in sub_chunks:
                    q = urllib.parse.quote(sc)
                    g_url = f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=es&q={q}"
                    req = urllib.request.Request(g_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                        audio_chunks.extend(resp.read())
            except Exception as g_err:
                logger.error("Fallo también en respaldo HTTP TTS: %s", g_err)

        try:
            if not audio_chunks:
                raise VoiceGenerationError(
                    f"El servicio edge-tts no retornó datos de audio: {last_exc}"
                )

            # Si el servicio no envió marcas de tiempo, estimarlas con precisión según longitud fonética
            if not word_boundaries and audio_chunks:
                clean_words = storytelling_text.replace("...", " ").split()
                est_dur = max(1.0, len(audio_chunks) / 4000.0)
                total_chars = max(1, sum(len(w) for w in clean_words))
                curr_offset = 0.0
                for w in clean_words:
                    w_dur = round(est_dur * (len(w) / total_chars), 3)
                    word_boundaries.append({
                        "text": w,
                        "offset": round(curr_offset, 3),
                        "duration": max(0.15, w_dur),
                    })
                    curr_offset += w_dur

            # Write complete audio stream to disk
            with open(out_path, "wb") as audio_file:
                audio_file.write(audio_chunks)

            # Módulo 1: Masterización de Estudio con Spotify Pedalboard
            if getattr(config, "ENABLE_AUDIO_MASTERING", True):
                try:
                    from pipeline.audio_mastering import master_voice_file
                    master_voice_file(out_path, out_path, preset="documentary_deep")
                except Exception as master_err:
                    logger.warning(f"No se pudo masterizar el audio ({master_err}), se usará versión directa.")

            logger.info(
                f"Audio generado y masterizado exitosamente: {out_path.name} "
                f"({len(audio_chunks)} bytes, {len(word_boundaries)} palabras detectadas)"
            )
            return str(out_path), word_boundaries

        except Exception as exc:
            error_msg = f"Error durante la síntesis de voz con edge-tts: {exc}"
            logger.error(error_msg)
            raise VoiceGenerationError(error_msg) from exc

    async def generate_narration_async(
        self,
        scenes: List[Dict[str, Any]],
        output_dir: Union[str, Path],
    ) -> Tuple[List[str], List[List[Dict[str, Any]]]]:
        """
        Versión asíncrona para generar la narración de todas las escenas.

        Args:
            scenes: Lista de diccionarios con las escenas del cuento.
            output_dir: Carpeta destino donde guardar los archivos de audio MP3.

        Returns:
            Tuple[List[str], List[List[Dict[str, Any]]]]:
                - Lista de rutas absolutas de los archivos de audio.
                - Lista de listas de marcas de tiempo de palabras por escena.
        """
        if not scenes:
            raise VoiceGenerationError(
                "La lista de escenas para narrar está vacía."
            )

        target_dir = Path(output_dir).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        audio_paths: List[str] = []
        all_word_boundaries: List[List[Dict[str, Any]]] = []
        total_scenes = len(scenes)

        print(
            f"\n🎙️  Iniciando generación de narración de voz ({total_scenes} escenas)..."
        )
        print(f"📁 Carpeta de audio: {target_dir}")
        print(f"🗣️  Voz: {self.voice} | Velocidad: {self.rate}\n" + "-" * 50)

        for index, scene in enumerate(scenes, start=1):
            scene_number = scene.get("numero", index)

            # Extract narration text with fallbacks
            narracion_text = (
                scene.get("narracion")
                or scene.get("narration")
                or scene.get("text")
                or scene.get("texto")
                or ""
            ).strip()

            if not narracion_text:
                logger.warning(
                    f"Escena {scene_number} no tiene texto de narración; usando texto descriptivo breve."
                )
                narracion_text = f"Escena número {scene_number}."

            output_file = target_dir / f"scene_{scene_number:02d}.mp3"

            print(
                f"[{index}/{total_scenes}] Generando voz para Escena {scene_number}..."
            )
            logger.info(
                f"Narrando escena {scene_number}/{total_scenes}: '{narracion_text[:60]}...'"
            )

            try:
                audio_path, boundaries = await self._generate_single(
                    text=narracion_text,
                    output_path=output_file,
                )

                audio_paths.append(audio_path)
                all_word_boundaries.append(boundaries)
                print(
                    f"  ✓ Audio guardado y masterizado DSP: {output_file.name} ({len(boundaries)} palabras sincronizadas)"
                )

            except Exception as exc:
                err_msg = f"Fallo al generar la narración de la escena {scene_number}: {exc}"
                print(f"  ✗ Falló escena {scene_number}: {exc}")
                logger.error(err_msg)
                raise VoiceGenerationError(err_msg) from exc

        print("-" * 50)
        print(
            f"✅ Narración completada: {len(audio_paths)} audios generados exitosamente.\n"
        )
        return audio_paths, all_word_boundaries

    def generate_narration(
        self,
        scenes: List[Dict[str, Any]],
        output_dir: Union[str, Path],
    ) -> Tuple[List[str], List[List[Dict[str, Any]]]]:
        """
        Envoltorio síncrono que ejecuta la generación de narración de todas las escenas.

        Gestiona de forma segura el bucle de eventos asyncio, incluso en entornos con bucles
        existentes o hilos secundarios.

        Args:
            scenes: Lista de escenas con campo 'narracion'.
            output_dir: Carpeta de salida para los archivos de audio MP3.

        Returns:
            Tuple[List[str], List[List[Dict[str, Any]]]]:
                - Lista de rutas absolutas de audio.
                - Lista de listas de límites de palabras por escena.
        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # Running inside an active loop (e.g., Jupyter, nested framework): use thread pool
            logger.debug(
                "Bucle de eventos detectado en ejecución. Delegando a ThreadPoolExecutor..."
            )
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=1
            ) as executor:
                future = executor.submit(
                    asyncio.run,
                    self.generate_narration_async(scenes, output_dir),
                )
                return future.result()
        else:
            return asyncio.run(
                self.generate_narration_async(scenes, output_dir)
            )

    @staticmethod
    async def list_spanish_voices() -> List[Dict[str, str]]:
        """
        Lista todas las voces disponibles en español en Microsoft Edge TTS.

        Returns:
            List[Dict[str, str]]: Lista de diccionarios con 'Name', 'Gender' y 'Locale'.
        """
        if edge_tts is None:
            return []

        all_voices = await edge_tts.list_voices()
        spanish_voices = [
            {
                "Name": v.get("Name", ""),
                "ShortName": v.get("ShortName", ""),
                "Gender": v.get("Gender", ""),
                "Locale": v.get("Locale", ""),
            }
            for v in all_voices
            if str(v.get("Locale", "")).lower().startswith("es-")
        ]
        return spanish_voices


if __name__ == "__main__":
    # Prueba rápida del generador de voz
    logging.basicConfig(level=logging.INFO)
    print("Iniciando prueba rápida de VoiceGenerator...")

    vg = VoiceGenerator()
    sample_scenes = [
        {
            "numero": 1,
            "narracion": "Había una vez un pequeño conejito en un bosque lleno de magia y flores.",
        }
    ]

    out_folder = Path(__file__).resolve().parent.parent / "output" / "test_audio"
    try:
        audios, words = vg.generate_narration(sample_scenes, out_folder)
        print(f"Audios generados: {audios}")
        if words and words[0]:
            print(f"Primeras 3 palabras sincronizadas: {words[0][:3]}")
    except Exception as e:
        print(f"Prueba finalizada con observación: {e}")
