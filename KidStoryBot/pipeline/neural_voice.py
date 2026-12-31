"""
Motor de Narración Neuronal de Estudio (NeuralVoiceEngine).

Jerarquía de máxima naturalidad humana ($0):
1. Gemini 2.5 Flash Human TTS (voz 'Enceladus' por defecto) con dirección emocional por escena
   y rotación automática de claves Gemini. Funciona en GitHub Actions y PC local sin GPU.
2. Kokoro-82M en GPU (si está disponible y Gemini TTS falla).
3. Edge-TTS limpio a +0Hz (sin pitch-shift metálico) como respaldo de emergencia.
- Aplica mastering DSP de estudio (Spotify Pedalboard) automáticamente.
"""

from __future__ import annotations

import logging
import os
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

from .voice_generator import VoiceGenerator, clean_narration_text

logger = logging.getLogger("KidStoryBot.NeuralVoice")

# Mantener pitch en +0Hz SIEMPRE para el fallback de Edge-TTS (cero artefactos metálicos)
EMOTION_PROSODY: Dict[str, Tuple[str, str]] = {
    "intriga": ("-2%", "+0Hz"),
    "tension": ("+2%", "+0Hz"),
    "asombro": ("+1%", "+0Hz"),
    "revelacion": ("-1%", "+0Hz"),
}

GEMINI_EMOTION_DIRECTIONS: Dict[str, str] = {
    "intriga": "tono documental cinematográfico, intrigante, cálido y 100% humano, con pausas naturales de suspenso",
    "tension": "tono documental envolvente con tensión creciente, ritmo ágil y dicción humana nítida",
    "asombro": "tono documental fascinante y expresivo de descubrimiento científico, cálido y natural",
    "revelacion": "tono documental profundo, revelador y reflexivo, con cadencia humana pausada",
}


def _has_cuda() -> bool:
    try:
        import torch  # type: ignore
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _estimate_word_boundaries(text: str, duration_sec: float) -> List[Dict[str, Any]]:
    """Calcula marcas de tiempo proporcionales a la longitud de cada palabra para subtítulos Karaoke."""
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    weights = [max(2, len(w)) for w in words]
    total_w = float(sum(weights))
    # Pequeño margen inicial/final para calzar el habla natural
    usable = max(0.5, duration_sec - 0.16)
    cur = 0.08
    out: List[Dict[str, Any]] = []
    for tok, wt in zip(words, weights):
        dur = max(0.10, usable * (wt / total_w))
        out.append({"text": tok, "offset": round(cur, 3), "duration": round(dur, 3)})
        cur += dur
    return out


_EXHAUSTED_TTS_KEYS: set[str] = set()


class NeuralVoiceEngine:
    """Sintetizador de voz humana profesional: Gemini 2.5 Flash TTS (Enceladus) -> Edge-TTS +0Hz."""

    def __init__(
        self,
        gemini_voice: str = "Enceladus",
        lang_code: str = "e",
        kokoro_voice: str = "em_alex",
    ) -> None:
        self.gemini_voice = os.getenv("GEMINI_TTS_VOICE", gemini_voice).strip() or "Enceladus"
        self.lang_code = lang_code
        self.kokoro_voice = kokoro_voice
        self._whisper_model = None

    def _synthesize_gemini_tts(self, text: str, emotion: str, out_wav: Path) -> Optional[float]:
        """Genera audio humano 24kHz con Gemini 2.5 Flash Preview TTS y devuelve su duración en segundos."""
        keys = [k for k in config.get_all_gemini_keys() if k not in _EXHAUSTED_TTS_KEYS]
        if not keys:
            return None

        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except ImportError:
            logger.debug("google-genai no instalado para Gemini TTS.")
            return None

        direction = GEMINI_EMOTION_DIRECTIONS.get(emotion, GEMINI_EMOTION_DIRECTIONS["intriga"])
        prompt = f"Narra en español neutro latinoamericano con {direction}: {text}"

        for key in keys:
            try:
                client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=45_000))
                resp = client.models.generate_content(
                    model="gemini-2.5-flash-preview-tts",
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                    voice_name=self.gemini_voice
                                )
                            )
                        ),
                    ),
                )
                pcm = resp.candidates[0].content.parts[0].inline_data.data
                if not pcm:
                    continue
                out_wav.parent.mkdir(parents=True, exist_ok=True)
                with wave.open(str(out_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm)
                dur_sec = len(pcm) / float(24000 * 2)
                return dur_sec
            except Exception as exc:
                err_s = str(exc)
                if "429" in err_s or "RESOURCE_EXHAUSTED" in err_s or "GenerateRequestsPerDay" in err_s:
                    _EXHAUSTED_TTS_KEYS.add(key)
                    logger.warning("Gemini TTS cuota agotada en clave (...%s), marcada para el resto del run.", key[-6:])
                else:
                    logger.warning("Gemini TTS falló con una clave (%s), probando respaldo...", err_s[:120])
                continue
        return None

    def _apply_studio_mastering(self, audio_path: str) -> str:
        if not getattr(config, "ENABLE_AUDIO_MASTERING", True):
            return audio_path
        try:
            from .audio_mastering import AudioMasteringEngine
            am = AudioMasteringEngine(preset="documentary_deep")
            out = am.master_file(audio_path, audio_path)
            if out and os.path.isfile(out):
                return out
        except Exception as exc:
            logger.debug("AudioMastering omitido: %s", exc)
        return audio_path

    def generate_narration(
        self,
        scenes: List[Dict[str, Any]],
        output_dir: str,
    ) -> Tuple[List[str], List[List[Dict[str, Any]]]]:
        """Genera narración humana de estudio y word_boundaries para cada escena."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        audio_paths: List[str] = []
        all_boundaries: List[List[Dict[str, Any]]] = []

        for idx, scene in enumerate(scenes, start=1):
            text = clean_narration_text(scene.get("narracion", ""))
            emotion = str(scene.get("emocion_voz", "intriga")).lower()

            # 1) Motor Principal: Gemini 2.5 Flash Human TTS (Enceladus)
            wav_file = out_path / f"scene_{idx:02d}_human.wav"
            dur_sec = self._synthesize_gemini_tts(text, emotion, wav_file)
            if dur_sec and wav_file.is_file():
                final_a = self._apply_studio_mastering(str(wav_file))
                audio_paths.append(final_a)
                all_boundaries.append(_estimate_word_boundaries(text, dur_sec))
                logger.info("🎙️ [Gemini Human TTS: %s] Escena %d/%d generada (%.1fs)", self.gemini_voice, idx, len(scenes), dur_sec)
                continue

            # 2) Fallback limpio: Edge-TTS a +0Hz (sin pitch-shift metálico)
            rate, pitch = EMOTION_PROSODY.get(emotion, ("+0%", "+0Hz"))
            old_pitch = getattr(config, "EDGE_TTS_PITCH", "+0Hz")
            try:
                config.EDGE_TTS_PITCH = pitch
                vg = VoiceGenerator(rate=rate)
                sub_dir = out_path / f"_s{idx:02d}"
                sub_dir.mkdir(exist_ok=True)
                paths, bounds = vg.generate_narration([scene], str(sub_dir))
                final_a = self._apply_studio_mastering(paths[0])
                audio_paths.append(final_a)
                all_boundaries.append(bounds[0] if bounds else [])
            finally:
                config.EDGE_TTS_PITCH = old_pitch

        return audio_paths, all_boundaries
