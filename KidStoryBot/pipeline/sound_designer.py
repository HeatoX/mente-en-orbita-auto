"""
Módulo de Diseño de Sonido y Auto-Foley Cinemático para KidStoryBot.

Genera de forma automática una pista de efectos de sonido (SFX) sincronizada
con los cortes de escena y momentos de alta tensión dramática:
- Whooshes y barridos sónicos en transiciones de escena.
- Golpes de bajo cinemáticos (Sub-Booms e Impactos) en el gancho y clímax.
- Risers de tensión previos a revelaciones.
"""

import logging
import math
import os
from pathlib import Path
from typing import List, Optional, Tuple, Union
import numpy as np

try:
    from pedalboard.io import AudioFile
    AUDIO_FILE_AVAILABLE = True
except ImportError:
    AUDIO_FILE_AVAILABLE = False

logger = logging.getLogger("KidStoryBot.SoundDesigner")


class SoundDesigner:
    """
    Motor de Foley y Efectos de Sonido Cinemáticos automáticos.
    Diseña y sincroniza una pista de audio estéreo de alta fidelidad (44.1 kHz)
    utilizando síntesis de sonido procedural y archivos de assets locales.
    """

    def __init__(self, sample_rate: int = 44100):
        self.sr = sample_rate
        self.sfx_dir = Path(__file__).resolve().parent.parent / "assets" / "sfx"

    def synthesize_whoosh(self, duration: float = 0.6) -> np.ndarray:
        """Sintetiza un whoosh cinemático estéreo con paneo dinámico y barrido de filtro."""
        n_samples = int(self.sr * duration)
        t = np.linspace(0, duration, n_samples, endpoint=False)

        # Envolvente suave asimétrica (subida rápida, caída exponencial)
        peak_t = duration * 0.45
        env = np.where(
            t < peak_t,
            0.5 * (1 - np.cos(np.pi * t / peak_t)),
            np.exp(-6.0 * (t - peak_t) / (duration - peak_t))
        )

        # Ruido blanco con modulación de frecuencia y armónicos
        noise = np.random.uniform(-0.5, 0.5, n_samples)
        freq_sweep = 200.0 + 1200.0 * (t / duration) ** 2
        carrier = np.sin(2 * np.pi * freq_sweep * t)

        base_mono = (0.7 * noise + 0.3 * carrier) * env

        # Paneo estéreo de izquierda a derecha
        pan = np.linspace(0.2, 0.8, n_samples)
        left = base_mono * np.cos(pan * np.pi / 2)
        right = base_mono * np.sin(pan * np.pi / 2)

        stereo = np.vstack([left, right]).astype(np.float32)
        max_val = np.max(np.abs(stereo))
        if max_val > 0:
            stereo /= max_val
        return stereo

    def synthesize_cinematic_boom(self, duration: float = 1.8) -> np.ndarray:
        """Sintetiza un impacto de bajo profundo (Sub-bass boom) con decaimiento de película."""
        n_samples = int(self.sr * duration)
        t = np.linspace(0, duration, n_samples, endpoint=False)

        # Barrido de frecuencia descendente (85 Hz -> 28 Hz)
        freq = 30.0 + 55.0 * np.exp(-4.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / self.sr

        # Envolvente de decaimiento natural
        env = np.exp(-2.2 * t)
        punch_env = np.exp(-15.0 * t)

        fundamental = np.sin(phase)
        sub = np.sin(phase * 0.5) * 0.4
        transient_click = np.random.uniform(-0.3, 0.3, n_samples) * punch_env

        mono = (fundamental + sub + transient_click) * env

        # Suave ensanchamiento estéreo
        left = mono * 0.95
        right = mono * 1.05
        stereo = np.vstack([left, right]).astype(np.float32)
        max_val = np.max(np.abs(stereo))
        if max_val > 0:
            stereo /= max_val
        return stereo

    def synthesize_riser(self, duration: float = 1.2) -> np.ndarray:
        """Sintetiza un barrido ascendente (Riser) para acumulación de misterio o tensión."""
        n_samples = int(self.sr * duration)
        t = np.linspace(0, duration, n_samples, endpoint=False)

        # Subida exponencial de frecuencia
        freq = 150.0 + 800.0 * (t / duration) ** 2.5
        phase = 2 * np.pi * np.cumsum(freq) / self.sr

        env = (t / duration) ** 2  # Aumento progresivo de volumen
        noise = np.random.uniform(-0.3, 0.3, n_samples) * env
        tone = np.sin(phase) * env

        mono = 0.6 * tone + 0.4 * noise
        stereo = np.vstack([mono, mono]).astype(np.float32)
        max_val = np.max(np.abs(stereo))
        if max_val > 0:
            stereo /= max_val
        return stereo

    def _load_sfx_asset(self, filenames: List[str], max_duration: float = 2.2) -> Optional[np.ndarray]:
        """Carga un archivo MP3/WAV real de Foley desde assets/sfx/ a estéreo 44.1kHz float32."""
        if not AUDIO_FILE_AVAILABLE:
            return None
        for fname in filenames:
            fpath = self.sfx_dir / fname
            if fpath.exists() and fpath.stat().st_size > 1000:
                try:
                    with AudioFile(str(fpath)).resampled_to(self.sr) as af:
                        max_frames = min(af.frames, int(self.sr * max_duration))
                        audio = af.read(max_frames)
                        if audio.shape[0] == 1:
                            audio = np.vstack([audio, audio])
                        elif audio.shape[0] > 2:
                            audio = audio[:2, :]
                        peak = np.max(np.abs(audio))
                        if peak > 0:
                            audio = (audio / peak).astype(np.float32)
                        return audio
                except Exception:
                    continue
        return None

    def build_sfx_soundtrack(
        self,
        scene_durations: List[float],
        total_duration: float,
        output_path: Union[str, Path],
        volume: float = 0.55,
    ) -> str:
        """
        Ensambla y renderiza la pista completa de efectos de sonido en WAV estéreo.
        Utiliza los efectos Foley reales de estudio en assets/sfx/ (portados de Monopolio Cero)
        con fallback automático a síntesis procedural.
        """
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        total_samples = int(self.sr * max(total_duration, sum(scene_durations) + 2.0))
        master_track = np.zeros((2, total_samples), dtype=np.float32)

        def overlay_clip(clip: np.ndarray, start_sec: float, gain: float = 1.0):
            start_idx = max(0, int(start_sec * self.sr))
            if start_idx >= total_samples:
                return
            available_samples = min(clip.shape[1], total_samples - start_idx)
            master_track[:, start_idx:start_idx + available_samples] += clip[:, :available_samples] * gain

        # Cargar Foley sutil desde assets/sfx/ (con fallback procedural limpio)
        whoosh_clip = self._load_sfx_asset(["el_whoosh_soft.mp3", "whoosh.mp3"], 0.65)
        if whoosh_clip is None:
            whoosh_clip = self.synthesize_whoosh(duration=0.50)

        boom_clip = self._load_sfx_asset(["braam.mp3", "reveal_sting.mp3"], 1.8)
        if boom_clip is None:
            boom_clip = self.synthesize_cinematic_boom(duration=1.6)

        # Regla de Oro (Monopolio Cero Sound Master):
        # Proteger los primeros 3.5s sin efectos encima del gancho vocal para que la voz y la música entren con máxima seriedad.
        current_time = 0.0
        for i, dur in enumerate(scene_durations):
            current_time += dur
            if i < len(scene_durations) - 1 and current_time >= 3.5:
                whoosh_start = max(0.0, current_time - 0.20)
                overlay_clip(whoosh_clip, start_sec=whoosh_start, gain=0.18)

                # En el corte hacia la escena final (clímax), añadir un sub-drop profundo casi imperceptible
                if i == len(scene_durations) - 2:
                    overlay_clip(boom_clip, start_sec=current_time - 0.05, gain=0.22)

        # Normalizar si excede 1.0 pero preservar niveles sutiles si son menores
        max_peak = np.max(np.abs(master_track))
        if max_peak > 1.0:
            master_track /= max_peak

        # Aplicar volumen general de mezcla ultra-sobrio (apenas un susurro cinemático en los cortes)
        master_track *= min(0.12, float(volume) * 0.22)

        # Guardar pista SFX
        try:
            if AUDIO_FILE_AVAILABLE:
                with AudioFile(str(out_p), "w", self.sr, 2) as f:
                    f.write(master_track)
            else:
                import wave
                with wave.open(str(out_p), "wb") as wf:
                    wf.setnchannels(2)
                    wf.setsampwidth(2)
                    wf.setframerate(self.sr)
                    int16_data = (master_track * 32767).astype(np.int16)
                    interleaved = np.empty((total_samples * 2,), dtype=np.int16)
                    interleaved[0::2] = int16_data[0]
                    interleaved[1::2] = int16_data[1]
                    wf.writeframes(interleaved.tobytes())

            logger.info(f"Pista SFX generada exitosamente: {out_p.name} ({total_duration:.1f}s)")
            return str(out_p)

        except Exception as e:
            logger.error(f"Error al escribir pista SFX: {e}")
            raise


# Instancia singleton
sound_designer = SoundDesigner()


def generate_sfx_track(
    scene_durations: List[float],
    total_duration: float,
    output_path: Union[str, Path],
    volume: float = 0.5,
) -> str:
    """Función helper para generar la pista de efectos de sonido."""
    return sound_designer.build_sfx_soundtrack(scene_durations, total_duration, output_path, volume)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Probar motor de diseño de sonido.")
    parser.add_argument("--test", action="store_true", help="Generar una pista de prueba SFX")
    args = parser.parse_args()

    if args.test:
        print("\n🎬 --- PRUEBA MÓDULO 2: DISEÑO DE SONIDO Y AUTO-FOLEY ---")
        test_dir = Path("output/_test_sfx")
        test_dir.mkdir(parents=True, exist_ok=True)
        out_wav = test_dir / "sfx_prueba.wav"

        # Simular un video con 4 escenas (duraciones: 4s, 5s, 6s, 5s = 20s total)
        scenes = [4.0, 5.0, 6.0, 5.0]
        print(f"1. Creando pista SFX sincronizada para {len(scenes)} escenas ({sum(scenes)}s)...")
        res = generate_sfx_track(scenes, sum(scenes), out_wav, volume=0.6)

        assert Path(res).exists() and Path(res).stat().st_size > 10000
        print(f"2. Pista de sonido creada: {res} ({Path(res).stat().st_size} bytes)")
        print("✅ ¡MÓDULO 2 VERIFICADO EXITOSAMENTE!\n")
    else:
        print("Usa --test para ejecutar la verificación del diseño de sonido.")
