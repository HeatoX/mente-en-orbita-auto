"""
Motor de Narración Neuronal de Estudio (NeuralVoiceEngine).

- En GPU (Kaggle T4 / CUDA): usa Kokoro-82M (ultra natural, Apache 2.0, <2s por escena)
  + faster-whisper (GPU) para marcas de tiempo exactas palabra por palabra.
- En CPU / fallback: usa Edge-TTS con modulación emocional por escena (intriga, tensión,
  asombro, revelación) y pitch natural (-4Hz, sin artefactos robóticos).
- Aplica automáticamente tu cadena de mastering DSP (Spotify Pedalboard) si está activa.
"""

from __future__ import annotations

import logging
import os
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

# Mantener pitch en +0Hz SIEMPRE: cualquier pitch shift en Edge-TTS activa un vocoder metálico/robótico.
# La expresividad humana se logra con velocidad natural sutil y pausas en el texto.
EMOTION_PROSODY: Dict[str, Tuple[str, str]] = {
    "intriga": ("-2%", "+0Hz"),
    "tension": ("+2%", "+0Hz"),
    "asombro": ("+1%", "+0Hz"),
    "revelacion": ("-1%", "+0Hz"),
}


def _has_cuda() -> bool:
    try:
        import torch  # type: ignore
        return bool(torch.cuda.is_available())
    except Exception:
        return False


class NeuralVoiceEngine:
    """Sintetizador de voz profesional con selección automática GPU (Kokoro) / CPU (Edge-TTS)."""

    def __init__(self, lang_code: str = "e", kokoro_voice: str = "em_alex") -> None:
        self.lang_code = lang_code  # 'e' = Español en Kokoro-82M
        self.kokoro_voice = kokoro_voice
        self._kokoro_pipe = None
        self._whisper_model = None

    def _try_load_kokoro(self) -> bool:
        if self._kokoro_pipe is not None:
            return True
        backend = getattr(config, "VOICE_BACKEND", "auto")
        if backend == "edge_tts" or not _has_cuda():
            return False
        try:
            from kokoro import KPipeline  # type: ignore
            self._kokoro_pipe = KPipeline(lang_code=self.lang_code)
            logger.info("Kokoro-82M cargado en GPU (voz=%s)", self.kokoro_voice)
            return True
        except Exception as exc:
            logger.info("Kokoro no disponible (%s). Usando Edge-TTS con prosodia emocional.", exc)
            return False

    def _extract_word_timestamps(self, audio_path: str) -> List[Dict[str, Any]]:
        """Extrae timestamps exactos por palabra con faster-whisper en GPU."""
        try:
            if self._whisper_model is None:
                from faster_whisper import WhisperModel  # type: ignore
                self._whisper_model = WhisperModel("small", device="cuda" if _has_cuda() else "cpu", compute_type="float16" if _has_cuda() else "int8")
            segments, _ = self._whisper_model.transcribe(audio_path, language="es", word_timestamps=True)
            words: List[Dict[str, Any]] = []
            for seg in segments:
                for w in (seg.words or []):
                    tok = (w.word or "").strip()
                    if tok:
                        words.append({
                            "text": tok,
                            "offset": round(float(w.start), 3),
                            "duration": round(max(0.12, float(w.end) - float(w.start)), 3),
                        })
            return words
        except Exception as exc:
            logger.debug("faster-whisper no disponible (%s).", exc)
            return []

    def _apply_studio_mastering(self, audio_path: str) -> str:
        if not getattr(config, "ENABLE_AUDIO_MASTERING", True):
            return audio_path
        try:
            from .audio_mastering import AudioMastering
            mastered = str(Path(audio_path).with_name(Path(audio_path).stem + "_master.wav"))
            am = AudioMastering()
            out = am.master_voice(audio_path, mastered)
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
        """Genera narración y word_boundaries para cada escena."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        # 1) Ruta GPU Neuronal (Kokoro-82M)
        if self._try_load_kokoro():
            try:
                import numpy as np
                import soundfile as sf  # type: ignore

                audio_paths: List[str] = []
                all_boundaries: List[List[Dict[str, Any]]] = []
                for idx, scene in enumerate(scenes, start=1):
                    text = clean_narration_text(scene.get("narracion", ""))
                    emotion = str(scene.get("emocion_voz", "intriga")).lower()
                    speed = 1.06 if emotion in {"tension", "asombro"} else 0.98
                    chunks = []
                    for _, _, audio in self._kokoro_pipe(text, voice=self.kokoro_voice, speed=speed):
                        chunks.append(audio)
                    wav_file = str(out_path / f"scene_{idx:02d}.wav")
                    sf.write(wav_file, np.concatenate(chunks) if chunks else np.zeros(24000), 24000)
                    wav_file = self._apply_studio_mastering(wav_file)
                    audio_paths.append(wav_file)
                    all_boundaries.append(self._extract_word_timestamps(wav_file))
                return audio_paths, all_boundaries
            except Exception as exc:
                logger.warning("Kokoro falló en tiempo de ejecución (%s). Fallback a Edge-TTS.", exc)

        # 2) Ruta Edge-TTS mejorada con prosodia dinámica por escena
        audio_paths = []
        all_boundaries = []
        for idx, scene in enumerate(scenes, start=1):
            emotion = str(scene.get("emocion_voz", "intriga")).lower()
            rate, pitch = EMOTION_PROSODY.get(emotion, (getattr(config, "EDGE_TTS_RATE", "+2%"), getattr(config, "EDGE_TTS_PITCH", "-4Hz")))
            old_pitch = getattr(config, "EDGE_TTS_PITCH", "-4Hz")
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
