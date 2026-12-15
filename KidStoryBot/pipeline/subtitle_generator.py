"""
Módulo Generador de Subtítulos (SRT) para KidStoryBot.

Transforma las marcas de tiempo a nivel de palabra generadas por el sintetizador de voz (edge-tts)
o duraciones estimadas de audio en archivos de subtítulos estándar (.srt) optimizados
para lectura fluida infantil con segmentación inteligente en frases de 5 a 8 palabras.
"""

import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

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


class SubtitleGenerationError(Exception):
    """Excepción personalizada para errores en la generación o procesamiento de subtítulos."""

    pass


class SubtitleGenerator:
    """
    Generador de archivos de subtítulos en formato SRT para videos infantiles.

    Soporta:
    - Sincronización precisa basada en WordBoundary de Edge TTS.
    - Segmentación semántica de oraciones (5 a 8 palabras por bloque).
    - Cálculo acumulativo de marcas de tiempo entre escenas consecutivas.
    - Método de respaldo automático ('generate_srt_simple') cuando no hay marcas de palabra.
    """

    def __init__(
        self,
        min_words_per_chunk: int = 2,
        max_words_per_chunk: int = 4,
        max_chars_per_chunk: int = 22,
    ) -> None:
        """
        Inicializa el generador de subtítulos con reglas de legibilidad sutil y moderna.

        Args:
            min_words_per_chunk: Mínimo de palabras por bloque.
            max_words_per_chunk: Máximo de palabras por bloque (4 para lectura ágil sin saturar).
            max_chars_per_chunk: Longitud máxima de caracteres por línea (22 para no apilar líneas).
        """
        self.min_words: int = min_words_per_chunk
        self.max_words: int = max_words_per_chunk
        self.max_chars: int = max_chars_per_chunk

    def _format_time(self, seconds: float) -> str:
        """
        Convierte una marca de tiempo en segundos al formato estándar de SRT: HH:MM:SS,mmm.

        Args:
            seconds: Tiempo transcurrido en segundos (flotante).

        Returns:
            str: Marca de tiempo formateada con milisegundos (ej. '00:01:23,450').
        """
        if seconds < 0:
            seconds = 0.0

        total_ms = int(round(seconds * 1000))
        hours = total_ms // 3600000
        total_ms %= 3600000
        minutes = total_ms // 60000
        total_ms %= 60000
        secs = total_ms // 1000
        millis = total_ms % 1000

        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _group_words_into_chunks(
        self,
        word_boundaries: List[Dict[str, Any]],
    ) -> List[List[Dict[str, Any]]]:
        """
        Agrupa una lista de palabras con marcas de tiempo en bloques legibles de 5 a 8 palabras,
        respetando pausas naturales de puntuación (puntos, comas, signos de exclamación).

        Args:
            word_boundaries: Lista de diccionarios con 'text', 'offset' y 'duration'.

        Returns:
            List[List[Dict[str, Any]]]: Lista de fragmentos de palabras agrupadas.
        """
        if not word_boundaries:
            return []

        chunks: List[List[Dict[str, Any]]] = []
        current_chunk: List[Dict[str, Any]] = []
        sentence_end_punctuation = {".", "!", "?", "...", "…"}
        clause_punctuation = {",", ";", ":", "—", "-"}

        for i, word_item in enumerate(word_boundaries):
            current_chunk.append(word_item)
            word_text = str(word_item.get("text", "")).strip()

            current_char_len = sum(
                len(str(w.get("text", ""))) + 1 for w in current_chunk
            )
            current_count = len(current_chunk)

            # Determine whether to close the current chunk
            ends_sentence = any(
                word_text.endswith(p) for p in sentence_end_punctuation
            )
            ends_clause = any(
                word_text.endswith(p) for p in clause_punctuation
            )

            is_last_word = i == len(word_boundaries) - 1

            should_split = False
            if is_last_word:
                should_split = True
            elif current_count >= self.max_words:
                should_split = True
            elif current_char_len >= self.max_chars:
                should_split = True
            elif ends_sentence and current_count >= 2:
                should_split = True
            elif ends_clause and current_count >= self.min_words:
                should_split = True

            if should_split and current_chunk:
                chunks.append(current_chunk)
                current_chunk = []

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def _get_exact_audio_duration(self, audio_path: Union[str, Path]) -> float:
        """Calcula la duración exacta en segundos de un archivo de audio con FFmpeg."""
        try:
            import imageio_ffmpeg
            import subprocess
            exe = imageio_ffmpeg.get_ffmpeg_exe()
            res = subprocess.run(
                [exe, "-i", str(audio_path)],
                stderr=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                text=True,
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):([\d\.]+)", res.stderr)
            if m:
                return float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))
        except Exception:
            pass
        return 0.0

    def generate_srt(
        self,
        word_boundaries_per_scene: List[List[Dict[str, Any]]],
        scenes: List[Dict[str, Any]],
        output_path: Union[str, Path],
        audio_durations: Optional[List[float]] = None,
        audio_paths: Optional[List[str]] = None,
    ) -> str:
        """
        Genera un archivo SRT sincronizado exactamente con la narración de audio,
        eliminando cualquier desfase entre escenas.
        """
        if not scenes:
            raise SubtitleGenerationError(
                "No se proporcionaron escenas para generar subtítulos."
            )

        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        # Resolver duraciones exactas de audio si no fueron pasadas
        if not audio_durations:
            if audio_paths:
                audio_durations = [self._get_exact_audio_duration(p) for p in audio_paths]
            else:
                # Intentar autodetectar en carpeta audio/ hermana
                audio_dir = out_file.parent / "audio"
                if audio_dir.is_dir():
                    found_audios = sorted(list(audio_dir.glob("scene_*.mp3")))
                    if len(found_audios) == len(scenes):
                        audio_durations = [self._get_exact_audio_duration(p) for p in found_audios]

        # Verify if all word boundary lists are empty; if so, fallback to simple generation
        has_any_boundaries = any(bool(b) for b in word_boundaries_per_scene)
        if not has_any_boundaries:
            logger.warning(
                "No se recibieron marcas de palabras (WordBoundary). "
                "Activando método de estimación simple 'generate_srt_simple'..."
            )
            default_durations = audio_durations or [
                float(s.get("duracion_estimada", 6.0)) for s in scenes
            ]
            return self.generate_srt_simple(
                scenes, default_durations, output_path
            )

        srt_entries: List[str] = []
        subtitle_index = 1
        cumulative_time_offset: float = 0.0

        for scene_idx, scene in enumerate(scenes):
            boundaries = (
                word_boundaries_per_scene[scene_idx]
                if scene_idx < len(word_boundaries_per_scene)
                else []
            )

            # Determine total duration of this scene strictly from real audio
            last_word_time = (
                max(
                    (w.get("offset", 0.0) + w.get("duration", 0.0) for w in boundaries),
                    default=0.0,
                )
                if boundaries
                else 0.0
            )

            if audio_durations and scene_idx < len(audio_durations) and audio_durations[scene_idx] > 0:
                scene_total_duration = audio_durations[scene_idx]
            else:
                scene_total_duration = max(last_word_time + 0.3, 2.0)

            # If this individual scene lacks word boundaries, distribute its narration evenly
            if not boundaries:
                scene_text = (
                    scene.get("narracion")
                    or scene.get("narration")
                    or scene.get("text")
                    or ""
                ).strip()
                if scene_text:
                    simple_entries, _ = self._build_simple_scene_entries(
                        text=scene_text,
                        scene_duration=scene_total_duration,
                        cumulative_offset=cumulative_time_offset,
                        start_index=subtitle_index,
                    )
                    srt_entries.extend(simple_entries)
                    subtitle_index += len(simple_entries)

                cumulative_time_offset += scene_total_duration + 0.8
                continue

            # Group words into readable chunks
            chunks = self._group_words_into_chunks(boundaries)

            for c_idx, chunk in enumerate(chunks):
                chunk_words = [str(w.get("text", "")).strip() for w in chunk]
                chunk_text = " ".join(chunk_words).strip()
                if not chunk_text:
                    continue

                raw_start = float(chunk[0].get("offset", 0.0))
                last_word = chunk[-1]
                raw_end = float(
                    last_word.get("offset", 0.0)
                    + last_word.get("duration", 0.0)
                )

                # Ensure minimum display time for comfortable reading by kids (at least 1.1s)
                min_reading_time = max(1.1, len(chunk_text) * 0.065)
                chunk_end = max(raw_end, raw_start + min_reading_time)

                # If there's a subsequent chunk in this scene, avoid awkward overlap
                if c_idx < len(chunks) - 1:
                    next_start = float(chunks[c_idx + 1][0].get("offset", 0.0))
                    if chunk_end > next_start:
                        chunk_end = max(raw_start + 0.3, next_start - 0.05)

                # Map to global timeline
                global_start = cumulative_time_offset + raw_start
                global_end = cumulative_time_offset + chunk_end

                start_formatted = self._format_time(global_start)
                end_formatted = self._format_time(global_end)

                entry = (
                    f"{subtitle_index}\n"
                    f"{start_formatted} --> {end_formatted}\n"
                    f"{chunk_text}\n"
                )
                srt_entries.append(entry)
                subtitle_index += 1

            # Advance cumulative offset by the scene's total duration + 0.8s breathing pause
            cumulative_time_offset += scene_total_duration + 0.8

        # Write SRT content encoded as UTF-8
        try:
            full_srt_content = "\n".join(srt_entries) + "\n"
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(full_srt_content)

            logger.info(
                f"Subtítulos generados exitosamente en: {out_file} "
                f"({len(srt_entries)} fragmentos, duración total: {self._format_time(cumulative_time_offset)})"
            )
            return str(out_file)

        except Exception as exc:
            error_msg = f"Error al escribir el archivo SRT en '{out_file}': {exc}"
            logger.error(error_msg)
            raise SubtitleGenerationError(error_msg) from exc

    def _build_simple_scene_entries(
        self,
        text: str,
        scene_duration: float,
        cumulative_offset: float,
        start_index: int,
    ) -> Tuple[List[str], int]:
        """
        Construye entradas de subtítulos para una escena repartiendo el tiempo
        proporcionalmente según la longitud de cada fragmento de texto.

        Args:
            text: Texto completo de la narración de la escena.
            scene_duration: Duración total de la escena en segundos.
            cumulative_offset: Desfase acumulativo de tiempo al inicio de la escena.
            start_index: Número de índice inicial para las entradas SRT.

        Returns:
            Tuple[List[str], int]: Lista de entradas formateadas y siguiente índice.
        """
        words = text.split()
        if not words:
            return [], start_index

        # Group words in slices of target size
        chunks: List[List[str]] = []
        chunk_size = self.max_words

        for i in range(0, len(words), chunk_size):
            chunk = words[i : i + chunk_size]
            chunks.append(chunk)

        if not chunks:
            return [], start_index

        total_chars = sum(len(" ".join(c)) for c in chunks)
        current_time = 0.0
        entries: List[str] = []
        current_idx = start_index

        for chunk in chunks:
            chunk_text = " ".join(chunk).strip()
            char_fraction = (
                len(chunk_text) / max(total_chars, 1)
                if total_chars > 0
                else 1.0 / len(chunks)
            )
            chunk_duration = max(1.0, scene_duration * char_fraction)

            start_sec = cumulative_offset + current_time
            end_sec = min(
                cumulative_offset + scene_duration,
                cumulative_offset + current_time + chunk_duration,
            )

            # Ensure start is before end
            if end_sec <= start_sec:
                end_sec = start_sec + 1.0

            start_fmt = self._format_time(start_sec)
            end_fmt = self._format_time(end_sec)

            entry = (
                f"{current_idx}\n"
                f"{start_fmt} --> {end_fmt}\n"
                f"{chunk_text}\n"
            )
            entries.append(entry)
            current_idx += 1
            current_time += chunk_duration

        return entries, current_idx

    def generate_srt_simple(
        self,
        scenes: List[Dict[str, Any]],
        audio_durations: List[float],
        output_path: Union[str, Path],
    ) -> str:
        """
        Método de respaldo que genera subtítulos estimando la distribución temporal
        a partir de la longitud del texto narrativo y la duración de los audios.

        Args:
            scenes: Lista de diccionarios de escenas con el campo 'narracion'.
            audio_durations: Lista de duraciones en segundos de los audios de cada escena.
            output_path: Ruta destino donde se guardará el archivo .srt.

        Returns:
            str: Ruta absoluta del archivo SRT generado.
        """
        if not scenes:
            raise SubtitleGenerationError(
                "La lista de escenas está vacía para generate_srt_simple."
            )

        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        srt_entries: List[str] = []
        subtitle_index = 1
        cumulative_offset = 0.0

        for idx, scene in enumerate(scenes):
            narracion = (
                scene.get("narracion")
                or scene.get("narration")
                or scene.get("text")
                or ""
            ).strip()

            # Retrieve scene duration
            if audio_durations and idx < len(audio_durations):
                duration = float(audio_durations[idx])
            else:
                duration = float(scene.get("duracion_estimada", 6.0))

            if not narracion:
                cumulative_offset += duration + 0.8
                continue

            scene_entries, next_idx = self._build_simple_scene_entries(
                text=narracion,
                scene_duration=duration,
                cumulative_offset=cumulative_offset,
                start_index=subtitle_index,
            )

            srt_entries.extend(scene_entries)
            subtitle_index = next_idx
            cumulative_offset += duration + 0.8

        # Save to file
        try:
            content = "\n".join(srt_entries) + "\n"
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(content)

            logger.info(
                f"Subtítulos simples guardados en: {out_file} ({len(srt_entries)} bloques)"
            )
            return str(out_file)

        except Exception as exc:
            error_msg = f"Error al escribir subtítulos simples en '{out_file}': {exc}"
            logger.error(error_msg)
            raise SubtitleGenerationError(error_msg) from exc

    @staticmethod
    def parse_srt(srt_path: Union[str, Path]) -> List[Dict[str, Any]]:
        """
        Analiza un archivo SRT existente y devuelve una lista estructurada de subtítulos,
        útil para módulos de composición o renderizado de video con MoviePy.

        Args:
            srt_path: Ruta del archivo .srt a analizar.

        Returns:
            List[Dict[str, Any]]: Lista de subtítulos con 'index', 'start', 'end' y 'text'.
        """
        file_path = Path(srt_path).resolve()
        if not file_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el archivo de subtítulos: {file_path}"
            )

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        # Regular expression to parse standard SRT block
        pattern = re.compile(
            r"(\d+)\s*\n"
            r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})\s*\n"
            r"(.*?)(?=\n\s*\n\d+|\Z)",
            re.DOTALL,
        )

        subtitles: List[Dict[str, Any]] = []

        def time_to_seconds(t_str: str) -> float:
            hh, mm, rest = t_str.split(":")
            ss, mmm = rest.split(",")
            return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(mmm) / 1000.0

        for match in pattern.finditer(content):
            idx_str, start_str, end_str, text_str = match.groups()
            subtitles.append(
                {
                    "index": int(idx_str),
                    "start": time_to_seconds(start_str),
                    "end": time_to_seconds(end_str),
                    "text": text_str.strip(),
                }
            )

        return subtitles


if __name__ == "__main__":
    # Prueba rápida del generador de subtítulos
    logging.basicConfig(level=logging.INFO)
    print("Iniciando prueba rápida de SubtitleGenerator...")

    sub_gen = SubtitleGenerator()

    # Simulación de datos
    sample_scenes = [
        {
            "numero": 1,
            "narracion": "En un bosque muy lejano vivía un conejito travieso que amaba las zanahorias.",
            "duracion_estimada": 6.0,
        },
        {
            "numero": 2,
            "narracion": "Un día encontró un mapa brillante que mostraba el camino a un tesoro.",
            "duracion_estimada": 5.5,
        },
    ]

    sample_boundaries = [
        [
            {"text": "En", "offset": 0.1, "duration": 0.2},
            {"text": "un", "offset": 0.35, "duration": 0.15},
            {"text": "bosque", "offset": 0.55, "duration": 0.4},
            {"text": "muy", "offset": 1.0, "duration": 0.2},
            {"text": "lejano", "offset": 1.25, "duration": 0.45},
            {"text": "vivía", "offset": 1.75, "duration": 0.35},
            {"text": "un", "offset": 2.15, "duration": 0.15},
            {"text": "conejito", "offset": 2.35, "duration": 0.5},
            {"text": "travieso", "offset": 2.9, "duration": 0.45},
            {"text": "que", "offset": 3.4, "duration": 0.15},
            {"text": "amaba", "offset": 3.6, "duration": 0.35},
            {"text": "las", "offset": 4.0, "duration": 0.15},
            {"text": "zanahorias.", "offset": 4.2, "duration": 0.6},
        ],
        [],  # Escena 2 sin marcas de palabra para probar el fallback automático
    ]

    test_srt = (
        Path(__file__).resolve().parent.parent
        / "output"
        / "test_subtitles.srt"
    )
    res = sub_gen.generate_srt(
        sample_boundaries, sample_scenes, test_srt, [6.0, 5.5]
    )
    print(f"Subtítulo generado en: {res}")

    parsed = SubtitleGenerator.parse_srt(res)
    print(f"Bloques analizados: {len(parsed)}")
    for block in parsed[:3]:
        print(f" - #{block['index']} [{block['start']}s -> {block['end']}s]: {block['text']}")
