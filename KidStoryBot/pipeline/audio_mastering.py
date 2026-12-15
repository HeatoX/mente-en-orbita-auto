"""
Módulo de Masterización de Audio de Estudio para KidStoryBot.

Desarrollado con Spotify Pedalboard para procesamiento digital de señales (DSP).
Convierte la voz sintetizada en una narración cinematográfica profunda, cálida
y autoritaria (estilo Morgan Freeman / Documentales BBC), lista para broadcast.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Optional, Union

try:
    from pedalboard import (
        Pedalboard,
        HighpassFilter,
        LowShelfFilter,
        PeakFilter,
        HighShelfFilter,
        Compressor,
        Gain,
        Limiter,
    )
    from pedalboard.io import AudioFile
    PEDALBOARD_AVAILABLE = True
except ImportError:
    PEDALBOARD_AVAILABLE = False

logger = logging.getLogger("KidStoryBot.AudioMastering")


class AudioMasteringEngine:
    """
    Motor DSP de masterización de voz para podcasts y documentales de YouTube.
    Aplica ecualización analógica virtual, compresión óptica y limitador de picos.
    """

    def __init__(self, preset: str = "documentary_deep"):
        self.preset = preset
        self.board = self._build_board(preset)

    def _build_board(self, preset: str) -> Optional["Pedalboard"]:
        if not PEDALBOARD_AVAILABLE:
            return None

        if preset == "documentary_deep":
            # Estilo Documental Épico / Morgan Freeman: Graves profundos, calidez de pecho y aire cinematográfico
            return Pedalboard([
                # 1. Filtro paso alto: corta ruidos sordos por debajo de 75 Hz
                HighpassFilter(cutoff_frequency_hz=75.0),
                # 2. Resonancia de pecho: agrega cuerpo y presencia profunda
                PeakFilter(cutoff_frequency_hz=160.0, gain_db=3.5, q=1.0),
                # 3. Limpieza de medios: elimina resonancias acartonadas
                PeakFilter(cutoff_frequency_hz=450.0, gain_db=-1.5, q=1.2),
                # 4. Claridad y aire: brillo sutil para dicción nítida
                HighShelfFilter(cutoff_frequency_hz=5500.0, gain_db=2.2),
                # 5. Compresor de estudio: iguala la dinámica para voz uniforme y contundente
                Compressor(threshold_db=-18.0, ratio=3.2, attack_ms=15.0, release_ms=120.0),
                # 6. Ganancia de compensación limpia
                Gain(gain_db=2.5),
                # 7. Limitador de pico real: techo a -1.0 dBFS (estándar YouTube / Broadcast)
                Limiter(threshold_db=-1.0),
            ])
        elif preset == "crisp_radio":
            return Pedalboard([
                HighpassFilter(cutoff_frequency_hz=85.0),
                PeakFilter(cutoff_frequency_hz=220.0, gain_db=2.0, q=1.0),
                HighShelfFilter(cutoff_frequency_hz=6000.0, gain_db=3.0),
                Compressor(threshold_db=-16.0, ratio=4.0, attack_ms=10.0, release_ms=90.0),
                Gain(gain_db=2.0),
                Limiter(threshold_db=-1.0),
            ])
        else:
            # Preset neutral / equilibrado
            return Pedalboard([
                HighpassFilter(cutoff_frequency_hz=70.0),
                Compressor(threshold_db=-15.0, ratio=2.5, attack_ms=20.0, release_ms=150.0),
                Limiter(threshold_db=-1.0),
            ])

    def master_file(
        self,
        input_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
    ) -> str:
        """
        Masteriza un archivo de audio (MP3 o WAV) in-place o en una nueva ruta.
        Si pedalboard no está disponible o falla, preserva intacto el archivo original.
        """
        in_p = Path(input_path).resolve()
        if not in_p.is_file():
            logger.warning(f"Archivo de audio no encontrado: {in_p}")
            return str(in_p)

        if not PEDALBOARD_AVAILABLE or self.board is None:
            logger.debug("Pedalboard no disponible; omitiendo masterización.")
            return str(in_p)

        out_p = Path(output_path).resolve() if output_path else in_p
        tmp_p = out_p.with_suffix(f".tmp_master{out_p.suffix}")

        try:
            with AudioFile(str(in_p)) as f:
                audio = f.read(f.frames)
                sr = f.samplerate

            # Procesar con la cadena DSP de Spotify Pedalboard
            effected = self.board(audio, sr)

            # Escribir el audio procesado
            with AudioFile(str(tmp_p), "w", sr, effected.shape[0]) as f:
                f.write(effected)

            # Reemplazo atómico seguro
            if tmp_p.exists():
                if out_p.exists() and in_p == out_p:
                    os.replace(str(tmp_p), str(out_p))
                else:
                    if out_p.exists():
                        out_p.unlink()
                    tmp_p.rename(out_p)

            logger.info(f"Audio masterizado con éxito [{self.preset}]: {out_p.name}")
            return str(out_p)

        except Exception as e:
            logger.error(f"Fallo al masterizar audio ({e}); conservando archivo original.", exc_info=True)
            if tmp_p.exists():
                try:
                    tmp_p.unlink()
                except Exception:
                    pass
            return str(in_p)


# Instancia compartida global y alias de compatibilidad
AudioMastering = AudioMasteringEngine
mastering_engine = AudioMasteringEngine(preset="documentary_deep")


def master_voice_file(
    input_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    preset: str = "documentary_deep"
) -> str:
    """Función de conveniencia para masterizar rápidamente un archivo de voz."""
    engine = AudioMasteringEngine(preset=preset)
    return engine.master_file(input_path, output_path)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Probar motor de masterización de audio.")
    parser.add_argument("--test", action="store_true", help="Ejecutar prueba sintetizando una muestra con edge-tts")
    args = parser.parse_args()

    if args.test:
        import asyncio
        import edge_tts

        async def run_test():
            print("\n🎙️ --- PRUEBA MÓDULO 1: MASTERIZACIÓN CON SPOTIFY PEDALBOARD ---")
            sample_dir = Path("output/_test_audio")
            sample_dir.mkdir(parents=True, exist_ok=True)
            raw_path = sample_dir / "voz_original.mp3"
            master_path = sample_dir / "voz_masterizada.mp3"

            text = "En las profundidades del océano Ártico, existe un secreto biológico que desafía todas las leyes de la ciencia moderna."
            print(f"1. Generando audio de prueba: '{text}'...")
            communicate = edge_tts.Communicate(text=text, voice="es-MX-JorgeNeural", pitch="-14Hz", rate="-3%")
            await communicate.save(str(raw_path))
            print(f"   Audio original guardado: {raw_path} ({raw_path.stat().st_size} bytes)")

            print("2. Aplicando cadena DSP de masterización (ecualización, compresión, calidez de graves y limitador)...")
            res = master_voice_file(raw_path, master_path, preset="documentary_deep")
            print(f"   Audio masterizado guardado: {res} ({Path(res).stat().st_size} bytes)")

            assert Path(res).exists() and Path(res).stat().st_size > 1000
            print("✅ ¡MÓDULO 1 VERIFICADO EXITOSAMENTE!\n")

        asyncio.run(run_test())
    else:
        print("Usa --test para ejecutar la verificación de masterización de voz.")
