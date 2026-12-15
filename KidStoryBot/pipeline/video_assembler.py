"""
Módulo Ensamblador de Video de Alto Rendimiento para KidStoryBot.

Utiliza FFmpeg directamente a través de aceleración nativa para ensamblar
videos de cuentos infantiles (tanto horizontales 16:9 como YouTube Shorts 9:16)
en solo segundos, sin sobrecargar la memoria ni congelar la computadora.
"""

import logging
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import imageio_ffmpeg

    FFMPEG_EXE: str = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("KidStoryBot.VideoAssembler")


class VideoAssemblyError(Exception):
    """Excepción personalizada para fallos en el ensamblaje de video."""

    pass


class VideoAssembler:
    """
    Ensamblador ultra-rápido de video para cuentos infantiles.
    Acelerado por FFmpeg nativo con quemado de subtítulos y mezcla de audio.
    """

    def __init__(
        self,
        video_width: Optional[int] = None,
        video_height: Optional[int] = None,
        fps: Optional[int] = None,
        music_volume: Optional[float] = None,
        subtitle_font_size: Optional[int] = None,
    ):
        self.video_width = video_width or getattr(config, "VIDEO_WIDTH", 1920)
        self.video_height = video_height or getattr(config, "VIDEO_HEIGHT", 1080)
        self.fps = fps or getattr(config, "FPS", 24)
        self.music_volume = music_volume or getattr(config, "MUSIC_VOLUME", 0.08)
        self.subtitle_font_size = subtitle_font_size or getattr(
            config, "SUBTITLE_FONT_SIZE", 45
        )
        self.ffmpeg_exe = FFMPEG_EXE

    def _run_ffmpeg_command(self, cmd: List[str], desc: str = "") -> None:
        """Ejecuta un comando de FFmpeg capturando errores si falla."""
        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired as err:
            logger.error("FFmpeg superó el tiempo límite (timeout=300s) en '%s'", desc)
            raise VideoAssemblyError(f"Tiempo de espera agotado en FFmpeg ({desc})") from err
        except subprocess.CalledProcessError as err:
            err_msg = err.stderr[-500:] if err.stderr else str(err)
            logger.error("FFmpeg falló en '%s':\n%s", desc, err_msg)
            raise VideoAssemblyError(f"Error en paso de video ({desc}): {err_msg}") from err

    def _get_scene_video_filter(self, scene_index: int, is_short: bool) -> str:
        """
        Genera filtros de animación cinematográfica dinámica (Ken Burns: zoom in, pan, zoom out)
        alternados por escena para dar vida y dinamismo a las ilustraciones.
        """
        w = self.video_width
        h = self.video_height
        fps = self.fps
        animate = getattr(config, "ANIMATE_SCENES", True)

        if not animate:
            return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"

        canvas_w = int(w * 1.5)
        canvas_h = int(h * 1.5)
        pre_scale = f"scale={canvas_w}:{canvas_h}:force_original_aspect_ratio=increase,crop={canvas_w}:{canvas_h}"

        pattern = scene_index % 5

        if pattern == 0:
            # Zoom in suave al centro (presentación/descubrimiento)
            anim = f"zoompan=z='min(zoom+0.0012,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}"
        elif pattern == 1:
            # Paneo suave izquierda a derecha
            anim = f"zoompan=z=1.18:x='if(lte(on,1),(iw-iw/zoom)*0.1,min(x+0.8,(iw-iw/zoom)*0.9))':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}"
        elif pattern == 2:
            # Zoom in hacia el tercio superior (rostros y expresiones de los personajes)
            anim = f"zoompan=z='min(zoom+0.0012,1.25)':x='iw/2-(iw/zoom/2)':y='ih/3-(ih/zoom/3)':d=1:s={w}x{h}:fps={fps}"
        elif pattern == 3:
            # Paneo suave derecha a izquierda
            anim = f"zoompan=z=1.18:x='if(lte(on,1),(iw-iw/zoom)*0.9,max(x-0.8,(iw-iw/zoom)*0.1))':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}"
        else:
            # Zoom out suave (visión panorámica y moraleja)
            anim = f"zoompan=z='if(lte(zoom,1.0),1.22,max(1.001,zoom-0.0012))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}"

        return f"{pre_scale},{anim}"

    def _get_exact_audio_duration(self, audio_path: Union[str, Path]) -> float:
        """Calcula la duración exacta en segundos de un archivo de audio con FFmpeg y fallback seguro."""
        p = Path(audio_path)
        try:
            res = subprocess.run(
                [self.ffmpeg_exe, "-i", str(p)],
                stderr=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):([\d\.]+)", res.stderr)
            if m:
                dur = float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))
                if dur > 0.1:
                    return dur
        except Exception as e:
            logger.debug("Error leyendo duración con FFmpeg: %s", e)

        # Fallback inteligente basado en tamaño de archivo (Edge TTS MP3 @ 128kbps ~ 16000 B/s)
        try:
            if p.is_file() and p.stat().st_size > 0:
                est_dur = round(p.stat().st_size / 16000.0, 2)
                return max(1.5, min(est_dur, 60.0))
        except Exception:
            pass
        return 5.0

    def assemble_video(
        self,
        image_paths: List[str],
        audio_paths: List[str],
        srt_path: str,
        output_path: str,
        background_music_path: Optional[str] = None,
        sfx_cues: Optional[List[str]] = None,
        add_outro: bool = True,
        word_boundaries: Optional[List[List[Dict[str, Any]]]] = None,
    ) -> str:
        """
        Ensambla el video completo con ilustraciones animadas, audios, subtítulos, efectos SFX y música opcional.
        """
        if not image_paths or not audio_paths:
            raise VideoAssemblyError("Se requieren imágenes y audios para armar el video.")

        total_scenes = min(len(image_paths), len(audio_paths))
        output_file = Path(output_path).resolve()
        work_dir = output_file.parent
        work_dir.mkdir(parents=True, exist_ok=True)

        is_short = self.video_height > self.video_width
        formato_str = "YouTube Short (9:16)" if is_short else "Video Largo (16:9)"

        start_time = time.time()
        print(f"\n⚡ Ensamblador FFmpeg con Animación Dinámica y SFX [{formato_str}]")
        print(f"   Resolución: {self.video_width}x{self.video_height} | Escenas: {total_scenes}")

        temp_clips: List[str] = []
        temp_files_to_clean: List[str] = []
        scene_durations: List[float] = []

        try:
            # -------------------------------------------------------------
            # PASO 1: Generar clips individuales por escena con animación y SFX
            # -------------------------------------------------------------
            for idx in range(total_scenes):
                # Soporte para doble fotograma de acción (comiquita animada) o imagen simple
                img_item = image_paths[idx]
                if isinstance(img_item, (tuple, list)) and len(img_item) == 2 and os.path.isfile(str(img_item[0])) and os.path.isfile(str(img_item[1])):
                    img_a, img_b = str(img_item[0]), str(img_item[1])
                    is_dual = True
                else:
                    img_a = str(img_item[0]) if isinstance(img_item, (tuple, list)) else str(img_item)
                    img_b = None
                    is_dual = False

                is_video = str(img_a).lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
                is_video_b = bool(img_b) and str(img_b).lower().endswith((".mp4", ".mov", ".webm", ".mkv"))

                aud = audio_paths[idx]
                clip_path = str(work_dir / f"_temp_scene_{idx:02d}.mp4")
                temp_clips.append(clip_path)
                temp_files_to_clean.append(clip_path)

                raw_audio_dur = self._get_exact_audio_duration(aud)
                pause_d = 0.8
                dur = raw_audio_dur + pause_d
                scene_durations.append(dur)
                fade_d = 0.30
                st_out = max(0.5, dur - fade_d)

                # Color grading cinematográfico "Fincher Noir 35mm" + nitidez óptica (Monopolio Cero)
                lut_clause = ""
                lut_file = Path(config.BASE_DIR) / "assets" / "luts" / "fincher_noir_35mm.cube"
                if lut_file.is_file():
                    clean_lut = str(lut_file.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''")
                    lut_clause = f",lut3d=file='{clean_lut}':interp=trilinear"

                cine_grade = (
                    f"{lut_clause}"
                    ",eq=contrast=1.08:brightness=-0.01:saturation=1.16"
                    ",unsharp=5:5:0.70:5:5:0.0"
                    ",vignette=angle=PI/5"
                    ",noise=alls=3:allf=t+u"
                ) if getattr(config, "ENABLE_CINEMATIC_GRADE", True) else ""

                # Transiciones cinemáticas fluidas: entrada suave en escena 1 y salida al final; sin parpadeo negro intermedio
                fade_parts = []
                if idx == 0:
                    fade_parts.append(f"fade=t=in:st=0:d={fade_d}")
                if idx == total_scenes - 1 and not add_outro:
                    fade_parts.append(f"fade=t=out:st={st_out:.2f}:d={fade_d}")

                fade_filter = ("," + ",".join(fade_parts)) if fade_parts else ""
                scene_filter = f"{self._get_scene_video_filter(idx, is_short)}{fade_filter}{cine_grade}"

                # Comprobar si la escena tiene efecto de sonido SFX (Desactivado por defecto para estilo documental)
                sfx_path = None
                enable_sfx = getattr(config, "ENABLE_SCENE_SFX", False)
                if enable_sfx and sfx_cues and idx < len(sfx_cues):
                    cue = str(sfx_cues[idx]).strip().lower()
                    if cue not in {"ninguno", "none", ""}:
                        candidate = Path(config.BASE_DIR) / "assets" / "sfx" / f"{cue}.wav"
                        if candidate.is_file():
                            sfx_path = str(candidate)

                if is_dual and is_video and is_video_b:
                    tag = " [🎥×2 Doble Corte B-Roll Dinámico]"
                elif is_video:
                    tag = " [🎥 Video Real B-Roll + Micro-Pacing]"
                elif is_dual:
                    tag = " [2 fotogramas de acción]"
                else:
                    tag = ""

                print(f"   🎬 {'Integrando metraje' if is_video else 'Animando'} escena {idx + 1}/{total_scenes}{tag} ({raw_audio_dur:.1f}s + {pause_d}s pausa)" + (f" (SFX: {cue})..." if sfx_path else "..."))

                w = self.video_width
                h = self.video_height
                fps = self.fps

                tot_frames = int(dur * fps)
                fa = tot_frames // 2
                fb = tot_frames - fa
                dur_a = round(dur * 0.50, 2)
                dur_b = max(0.5, round(dur - dur_a, 2))

                fc_parts = []
                inputs = []

                if is_dual and is_video and is_video_b:
                    # Dos clips de video real distintos en la misma escena (corte dinámico al 50% de la escena)
                    inputs.extend(["-stream_loop", "-1", "-i", img_a])
                    inputs.extend(["-stream_loop", "-1", "-i", img_b])
                    aud_idx = 2
                    fc_parts.append(
                        f"[0:v]setpts=1.10*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,"
                        f"crop={w}:{h},setsar=1,fps={fps},trim=0:{dur_a:.2f},setpts=PTS-STARTPTS[va]"
                    )
                    fc_parts.append(
                        f"[1:v]setpts=1.08*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,"
                        f"crop={w}:{h},setsar=1,fps={fps},trim=0:{dur_b:.2f},setpts=PTS-STARTPTS[vb]"
                    )
                    fc_parts.append(f"[va][vb]concat=n=2:v=1:a=0{fade_filter}{cine_grade}[vout]")
                elif is_video:
                    inputs.extend(["-stream_loop", "-1", "-i", img_a])
                    aud_idx = 1
                    use_vid_pacing = getattr(config, "ENABLE_MICRO_PACING", True) and dur >= 4.8
                    if use_vid_pacing:
                        # Micro-Pacing Dinámico en Video Real: Toma A (Plano General) -> Toma B (Punch-In 1.18x Cinematográfico)
                        pw = int(w * 1.18)
                        ph = int(h * 1.18)
                        fc_parts.append(
                            f"[0:v]setpts=1.10*PTS,fps={fps},split=2[vraw1][vraw2];"
                            f"[vraw1]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,"
                            f"trim=0:{dur_a:.2f},setpts=PTS-STARTPTS[va];"
                            f"[vraw2]scale={pw}:{ph}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})/2:(ih-{h})/3,setsar=1,"
                            f"trim={dur_a:.2f}:{dur:.2f},setpts=PTS-STARTPTS[vb];"
                            f"[va][vb]concat=n=2:v=1:a=0{fade_filter}{cine_grade}[vout]"
                        )
                    else:
                        fc_parts.append(f"[0:v]setpts=1.12*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps}{fade_filter}{cine_grade}[vout]")
                elif is_dual:
                    inputs.extend(["-loop", "1", "-i", img_a])
                    inputs.extend(["-loop", "1", "-i", img_b])
                    aud_idx = 2

                    # Animar Fotograma A (inicio) y Fotograma B (desenlace) con movimiento dinámico limpio
                    fc_parts.append(f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},zoompan=z='min(zoom+0.0015,1.15)':d={fa}:s={w}x{h}:fps={fps}[va]")
                    fc_parts.append(f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},zoompan=z='max(1.001,1.12-0.001*on)':d={fb}:s={w}x{h}:fps={fps}[vb]")
                    fc_parts.append(f"[va][vb]concat=n=2:v=1:a=0{fade_filter}{cine_grade}[vout]")
                else:
                    inputs.extend(["-loop", "1", "-i", img_a])
                    aud_idx = 1
                    use_micro_pacing = getattr(config, "ENABLE_MICRO_PACING", True) and dur >= 5.0
                    if use_micro_pacing:
                        # Módulo C: Micro-Pacing Dinámico de Retención (Regla de los 3.5s)
                        # Divide la toma en 2 micro-encuadres: Plano General Dinámico -> Punch Cut a Detalle
                        canvas_w = int(w * 1.4)
                        canvas_h = int(h * 1.4)
                        pre_s = f"scale={canvas_w}:{canvas_h}:force_original_aspect_ratio=increase,crop={canvas_w}:{canvas_h}"
                        fc_parts.append(
                            f"[0:v]{pre_s},zoompan=z='min(zoom+0.0016,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={fa}:s={w}x{h}:fps={fps}[va]"
                        )
                        fc_parts.append(
                            f"[0:v]{pre_s},zoompan=z='min(1.18+0.0012*on,1.35)':x='iw/2-(iw/zoom/2)':y='ih/3-(ih/zoom/3)':d={fb}:s={w}x{h}:fps={fps}[vb]"
                        )
                        fc_parts.append(
                            f"[va][vb]concat=n=2:v=1:a=0{fade_filter}{cine_grade}[vout]"
                        )
                    else:
                        fc_parts.append(f"[0:v]{scene_filter}[vout]")

                inputs.extend(["-i", aud])
                
                sfx_idx = None
                if sfx_path:
                    sfx_idx = aud_idx + 1
                    inputs.extend(["-i", sfx_path])

                if sfx_path:
                    # Mezclar narración con SFX y añadir apad al final para la pausa respiratoria
                    fc_parts.append(f"[{sfx_idx}:a]adelay=500|500,volume=0.45[sfx_in]")
                    fc_parts.append(f"[{aud_idx}:a][sfx_in]amix=inputs=2:duration=first:dropout_transition=2,apad=pad_dur={pause_d}[aout]")
                else:
                    fc_parts.append(f"[{aud_idx}:a]apad=pad_dur={pause_d}[aout]")

                filter_complex = ";".join(fc_parts)

                cmd_scene = [
                    self.ffmpeg_exe,
                    "-y",
                    *inputs,
                    "-filter_complex", filter_complex,
                    "-map", "[vout]",
                    "-map", "[aout]",
                    "-c:v", "libx264",
                    "-preset", "ultrafast",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-ar", "44100",
                    "-ac", "2",
                    "-pix_fmt", "yuv420p",
                    "-video_track_timescale", "12800",
                    "-r", str(fps),
                    "-t", f"{dur:.2f}",
                    clip_path,
                ]
                self._run_ffmpeg_command(cmd_scene, f"Escena animada {idx+1}")

            # -------------------------------------------------------------
            # PASO 1.5: Outro animado de suscripción (opcional)
            # -------------------------------------------------------------
            if add_outro:
                try:
                    from pipeline.thumbnail_designer import ThumbnailDesigner
                    outro_img_path = str(work_dir / "_temp_outro.png")
                    temp_files_to_clean.append(outro_img_path)
                    td = ThumbnailDesigner()
                    td.create_outro_image(outro_img_path, is_short=is_short)

                    outro_clip_path = str(work_dir / "_temp_outro.mp4")
                    temp_clips.append(outro_clip_path)
                    temp_files_to_clean.append(outro_clip_path)

                    outro_dur = 4.5
                    outro_filter = (
                        f"scale={self.video_width}:{self.video_height}:force_original_aspect_ratio=increase,"
                        f"crop={self.video_width}:{self.video_height},"
                        f"fade=t=in:st=0:d=0.3"
                    )

                    # Outro profesional limpio sin ruidos infantiles: pista silenciosa
                    cmd_outro = [
                        self.ffmpeg_exe,
                        "-y",
                        "-loop", "1",
                        "-i", outro_img_path,
                        "-f", "lavfi",
                        "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                        "-vf", outro_filter,
                        "-af", f"apad=whole_dur={outro_dur:.2f}",
                        "-c:v", "libx264",
                        "-preset", "ultrafast",
                        "-c:a", "aac",
                        "-b:a", "192k",
                        "-ar", "44100",
                        "-ac", "2",
                        "-pix_fmt", "yuv420p",
                        "-t", f"{outro_dur:.2f}",
                        outro_clip_path,
                    ]
                    self._run_ffmpeg_command(cmd_outro, "Renderizado de Outro de suscripción")
                    print("   🔔 Outro de suscripción animado integrado (+3.2s)")
                except Exception as outro_err:
                    logger.warning("No se pudo generar el Outro de suscripción: %s", outro_err)

            # -------------------------------------------------------------
            # PASO 2: Concatenar escenas sin pérdida y con sincronía perfecta
            # -------------------------------------------------------------
            print("   🎞️ Uniendo escenas con sincronización perfecta (video + audio)...")
            concat_list_file = work_dir / "_temp_concat.txt"
            temp_files_to_clean.append(str(concat_list_file))

            with open(concat_list_file, "w", encoding="utf-8") as f:
                for clip in temp_clips:
                    clean_path = clip.replace("\\", "/")
                    f.write(f"file '{clean_path}'\n")

            concatenated_video = str(work_dir / "_temp_joined.mp4")
            temp_files_to_clean.append(concatenated_video)

            cmd_concat = [
                self.ffmpeg_exe,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_list_file),
                "-c", "copy",
                concatenated_video,
            ]
            self._run_ffmpeg_command(cmd_concat, "Concatenación de escenas")

            # -------------------------------------------------------------
            # PASO 3: Mezcla de Audio Profesional (Música + Auto-Foley SFX)
            # -------------------------------------------------------------
            video_with_audio = concatenated_video
            sfx_track_path = None
            if getattr(config, "ENABLE_SOUND_DESIGNER", True):
                try:
                    from .sound_designer import generate_sfx_track
                    sfx_temp = str(work_dir / "_temp_sfx_track.wav")
                    total_dur = sum(scene_durations) + (4.5 if add_outro else 0.0)
                    generate_sfx_track(scene_durations, total_dur, sfx_temp, volume=0.55)
                    if os.path.isfile(sfx_temp):
                        sfx_track_path = sfx_temp
                        temp_files_to_clean.append(sfx_track_path)
                        print("   🎬 [Auto-Foley] Pista de efectos cinemáticos (Whooshes + Booms) generada")
                except Exception as sfx_err:
                    logger.warning("No se pudo generar pista SFX: %s", sfx_err)

            has_music = bool(background_music_path and os.path.isfile(background_music_path))
            has_sfx = bool(sfx_track_path and os.path.isfile(sfx_track_path))
            use_loudnorm = getattr(config, "ENABLE_YOUTUBE_LOUDNORM", True)

            if has_music or has_sfx or use_loudnorm:
                norm_str = " + Normalización -14 LUFS" if use_loudnorm else ""
                print(f"   🎵 Mezclando capas de audio (Voz + Música + Efectos SFX{norm_str})...")
                video_with_audio_track = str(work_dir / "_temp_audio_mixed.mp4")
                temp_files_to_clean.append(video_with_audio_track)

                inputs_mix = ["-i", concatenated_video]
                fc_mix = []

                if has_music:
                    inputs_mix.extend(["-stream_loop", "-1", "-i", background_music_path])
                    vol_music = max(0.26, min(0.32, self.music_volume * 1.55))
                    fc_mix = [
                        "[0:a]highpass=f=80,lowpass=f=14500,volume=1.10,asplit=2[sp1][sp2]",
                        (
                            f"[1:a]silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,"
                            f"highpass=f=60,lowpass=f=12500,"
                            f"equalizer=f=1500:t=q:w=1.2:g=-3.0,"
                            f"afade=t=in:st=0:d=0.50,volume={vol_music:.2f}[bgm]"
                        ),
                        "[bgm][sp2]sidechaincompress=threshold=0.06:ratio=2.4:attack=30:release=650[ducked]",
                        "[sp1][ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a_raw]"
                    ]
                elif has_sfx:
                    inputs_mix.extend(["-i", sfx_track_path])
                    fc_mix = [
                        "[0:a]highpass=f=80,lowpass=f=14500[sp0]",
                        "[sp0][1:a]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a_raw]"
                    ]
                else:
                    fc_mix = [
                        "[0:a]highpass=f=80,lowpass=f=14500[a_raw]"
                    ]

                if use_loudnorm:
                    fc_mix.append("[a_raw]loudnorm=I=-14:LRA=7:tp=-1.5[aout]")
                else:
                    fc_mix.append("[a_raw]anull[aout]")

                cmd_audio = [
                    self.ffmpeg_exe,
                    "-y",
                    *inputs_mix,
                    "-filter_complex", ";".join(fc_mix),
                    "-map", "0:v",
                    "-map", "[aout]",
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-ar", "44100",
                    "-ac", "2",
                    video_with_audio_track,
                ]
                try:
                    self._run_ffmpeg_command(cmd_audio, "Mezcla multicapa de audio con normalización -14 LUFS")
                    video_with_audio = video_with_audio_track
                except Exception as mix_err:
                    logger.warning("Fallo en mezcla multicapa de audio (%s). Continuando con audio base...", mix_err)
                    video_with_audio = concatenated_video

            # -------------------------------------------------------------
            # PASO 4: Subtítulos Cinéticos Palabra por Palabra y Presentador
            # -------------------------------------------------------------
            sub_filter = None
            # Si word_boundaries no fue provisto pero sí existe srt_path, reconstruirlo desde el SRT
            if (not word_boundaries or not any(word_boundaries)) and srt_path and os.path.isfile(srt_path):
                try:
                    raw_srt = Path(srt_path).read_text(encoding="utf-8", errors="replace")
                    blocks = re.split(r"\n\s*\n", raw_srt.strip())
                    parsed_words_abs = []
                    for blk in blocks:
                        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
                        if len(lines) >= 3 and "-->" in lines[1]:
                            t_parts = lines[1].split("-->")
                            def _srt_to_sec(ts_str: str) -> float:
                                ts_str = ts_str.strip().replace(",", ".")
                                h_s, m_s, s_s = ts_str.split(":")
                                return int(h_s) * 3600 + int(m_s) * 60 + float(s_s)
                            b_st = _srt_to_sec(t_parts[0])
                            b_en = max(b_st + 0.2, _srt_to_sec(t_parts[1]))
                            txt_blk = " ".join(lines[2:])
                            w_list = [w for w in txt_blk.split() if w]
                            if w_list:
                                w_dur = (b_en - b_st) / len(w_list)
                                for wi, w_tok in enumerate(w_list):
                                    parsed_words_abs.append({
                                        "text": w_tok,
                                        "offset": round(b_st + wi * w_dur, 3),
                                        "duration": round(max(0.15, w_dur), 3),
                                    })
                    if parsed_words_abs:
                        # Pasar todo como escena 1 con duración total para mapeo absoluto directo
                        word_boundaries = [parsed_words_abs] + [[] for _ in range(max(0, len(scene_durations) - 1))]
                except Exception as srt_parse_err:
                    logger.debug("No se pudo reconstruir word_boundaries desde SRT: %s", srt_parse_err)

            if word_boundaries and getattr(config, "ENABLE_KINETIC_SUBTITLES", True):
                try:
                    from .kinetic_subtitles import create_kinetic_subtitles
                    ass_path = str(work_dir / "_temp_kinetic.ass")
                    create_kinetic_subtitles(
                        word_boundaries,
                        scene_durations,
                        ass_path,
                        is_short=is_short,
                        width=self.video_width,
                        height=self.video_height
                    )
                    if os.path.isfile(ass_path):
                        temp_files_to_clean.append(ass_path)
                        clean_ass = str(Path(ass_path).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''")
                        fonts_dir = Path(config.BASE_DIR) / "assets" / "fonts"
                        if fonts_dir.is_dir():
                            clean_fonts_dir = str(fonts_dir.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''")
                            sub_filter = f"subtitles='{clean_ass}':fontsdir='{clean_fonts_dir}'"
                        else:
                            sub_filter = f"subtitles='{clean_ass}'"
                        print("   ⚡ [Subtítulos Cinéticos] Formato Karaoke dinámico (.ass) con Montserrat ExtraBold aplicado")
                except Exception as k_err:
                    logger.warning("No se pudo generar subtítulos cinéticos (.ass): %s", k_err)

            if not sub_filter and srt_path and os.path.isfile(srt_path):
                print("   📄 Quemando subtítulos sincronizados...")
                clean_srt = str(Path(srt_path).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''")
                if is_short:
                    font_size_val = max(38, min(self.subtitle_font_size, 48))
                    margin_v = 180
                    primary_color = "&H00FFFFFF&"
                    outline_width = 4.2
                else:
                    font_size_val = max(24, min(self.subtitle_font_size, 32))
                    margin_v = 36
                    primary_color = "&H0025D8F8&"
                    outline_width = 2.8

                sub_style = (
                    f"FontName=Montserrat,"
                    f"FontSize={font_size_val},"
                    f"PrimaryColour={primary_color},"
                    "OutlineColour=&H00000000&,"
                    "BorderStyle=1,"
                    f"Outline={outline_width},"
                    "Shadow=0.8,"
                    "Alignment=2,"
                    f"MarginV={margin_v}"
                )
                sub_filter = f"subtitles='{clean_srt}':force_style='{sub_style}'"

            # Presentador 3D / Avatar animado (opcional en Shorts para el gancho de la escena 1)
            avatar_clip_path = None
            if is_short and getattr(config, "ENABLE_TALKING_AVATAR", True) and audio_paths:
                try:
                    from .character_animator import generate_avatar_video
                    av_temp = str(work_dir / "_temp_avatar.mov")
                    first_dur = scene_durations[0] if scene_durations else 4.0
                    generate_avatar_video(audio_paths[0], av_temp, duration=first_dur)
                    if os.path.isfile(av_temp):
                        avatar_clip_path = av_temp
                        temp_files_to_clean.append(avatar_clip_path)
                        print(f"   🎭 [Presentador 3D] Avatar animado añadido en esquina para el gancho inicial ({first_dur:.1f}s)")
                except Exception as av_err:
                    logger.warning("No se pudo generar avatar: %s", av_err)

            # Tarjetas Cinematográficas Noir & Gold (Apertura 0.05s-3.55s + CTA Interactivo final en Zona Segura)
            opening_card_path = None
            closing_cta_path = None
            story_title = ""
            story_cat = "ciencia"
            total_vid_dur = sum(scene_durations) if scene_durations else 30.0
            # Medir la duración REAL del video concatenado (incluye pausas +0.8s por escena)
            # para NO recortar jamás los últimos segundos del relato ni del CTA final.
            try:
                _probe = subprocess.run(
                    [self.ffmpeg_exe, "-i", video_with_audio],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=15,
                )
                _m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", _probe.stderr or "")
                if _m:
                    _real_dur = int(_m.group(1)) * 3600 + int(_m.group(2)) * 60 + float(_m.group(3))
                    if _real_dur > 2.0:
                        total_vid_dur = _real_dur
            except Exception:
                pass
            if is_short:
                try:
                    import json as _json
                    story_json_path = work_dir / "story.json"
                    if story_json_path.is_file():
                        s_data = _json.loads(story_json_path.read_text(encoding="utf-8"))
                        story_title = str(s_data.get("title") or s_data.get("titulo") or "").strip()
                        story_cat = str(
                            s_data.get("category")
                            or s_data.get("categoria")
                            or s_data.get("pillar_id")
                            or s_data.get("theme")
                            or "ciencia"
                        ).strip()
                    if not story_title:
                        # Inferir del nombre de carpeta si no hay story.json
                        folder_name = work_dir.name
                        if "_SHORT_" in folder_name:
                            parts = folder_name.split("_SHORT_", 1)[1].split("_", 1)
                            story_cat = parts[0] if parts else "ciencia"
                            if len(parts) > 1:
                                story_title = parts[1].replace("-", " ").upper()

                    if story_title and getattr(config, "ENABLE_OPENING_TITLE_CARD", True):
                        from .pro_cinema_cards import (
                            render_vertical_opening_title_overlay,
                            render_vertical_closing_cta_overlay,
                        )
                        kicker_map = {
                            "motivacion": "FILOSOFÍA & PODER MENTAL",
                            "estoicismo": "FILOSOFÍA ESTOICA",
                            "viaje": "DESTINO DE ÉLITE",
                            "tech": "INTELIGENCIA ARTIFICIAL",
                            "tecnologia": "INTELIGENCIA ARTIFICIAL",
                            "ciencia": "INVESTIGACIÓN DOCUMENTAL",
                        }
                        kicker_txt = "INVESTIGACIÓN DOCUMENTAL"
                        for k_cat, k_val in kicker_map.items():
                            if k_cat in story_cat.lower():
                                kicker_txt = k_val
                                break
                        card_tmp = work_dir / "_temp_opening_title_card.png"
                        render_vertical_opening_title_overlay(story_title, card_tmp, kicker=kicker_txt)
                        if card_tmp.is_file():
                            opening_card_path = str(card_tmp)
                            temp_files_to_clean.append(opening_card_path)
                            print("   🎬 [Opening Card] Tarjeta de apertura Noir & Gold generada (0.05s - 3.55s)")

                        cta_tmp = work_dir / "_temp_closing_cta_card.png"
                        render_vertical_closing_cta_overlay(cta_tmp, category=story_cat)
                        if cta_tmp.is_file():
                            closing_cta_path = str(cta_tmp)
                            temp_files_to_clean.append(closing_cta_path)
                            print("   🔔 [Closing CTA] Widget interactivo de cierre generado en Zona Segura")
                except Exception as oc_err:
                    logger.warning("No se pudo generar tarjetas cinematográficas: %s", oc_err)

            if sub_filter or avatar_clip_path or opening_card_path or closing_cta_path:
                cmd_final = [self.ffmpeg_exe, "-y", "-i", video_with_audio]
                fc_final = []
                cur_v = "[0:v]"
                input_idx = 1

                if avatar_clip_path:
                    cmd_final.extend(["-i", avatar_clip_path])
                    first_dur = scene_durations[0] if scene_durations else 4.0
                    next_v = "[v_av]"
                    fc_final.append(f"{cur_v}[{input_idx}:v]overlay=W-w-35:H-h-140:eof_action=pass:enable='lte(t,{first_dur:.2f})'{next_v}")
                    cur_v = next_v
                    input_idx += 1

                if opening_card_path:
                    cmd_final.extend(["-loop", "1", "-t", f"{total_vid_dur:.2f}", "-i", opening_card_path])
                    fc_final.append(
                        f"[{input_idx}:v]format=rgba,"
                        "fade=t=in:st=0.08:d=0.30:alpha=1,"
                        f"fade=t=out:st=3.20:d=0.35:alpha=1[oc_fade]"
                    )
                    next_v = "[v_oc]"
                    fc_final.append(f"{cur_v}[oc_fade]overlay=0:0:eof_action=pass:enable='between(t,0.05,3.55)'{next_v}")
                    cur_v = next_v
                    input_idx += 1

                if closing_cta_path and total_vid_dur > 6.5:
                    cta_start = max(4.0, total_vid_dur - 4.20)
                    cmd_final.extend(["-loop", "1", "-t", f"{total_vid_dur:.2f}", "-i", closing_cta_path])
                    fc_final.append(
                        f"[{input_idx}:v]format=rgba,"
                        f"fade=t=in:st={cta_start:.2f}:d=0.40:alpha=1[cta_fade]"
                    )
                    next_v = "[v_cta]"
                    fc_final.append(f"{cur_v}[cta_fade]overlay=0:0:eof_action=pass:enable='gte(t,{cta_start:.2f})'{next_v}")
                    cur_v = next_v
                    input_idx += 1

                # Fade-out suave cinematográfico (video 0.8s + audio 1.2s) para nunca terminar en seco
                v_fade_start = max(0.5, total_vid_dur - 0.80)
                a_fade_start = max(0.5, total_vid_dur - 1.20)
                if sub_filter:
                    fc_final.append(f"{cur_v}{sub_filter},fade=t=out:st={v_fade_start:.2f}:d=0.80[vout]")
                else:
                    fc_final.append(f"{cur_v}fade=t=out:st={v_fade_start:.2f}:d=0.80[vout]")
                fc_final.append(f"[0:a]afade=t=out:st={a_fade_start:.2f}:d=1.20[aout_final]")

                try:
                    from .ai_video_engine import get_video_encode_args
                    enc_args = get_video_encode_args()
                except Exception:
                    enc_args = ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p"]

                cmd_final.extend([
                    "-filter_complex", ";".join(fc_final),
                    "-map", "[vout]",
                    "-map", "[aout_final]",
                    "-t", f"{total_vid_dur:.2f}",
                    *enc_args,
                    "-c:a", "aac",
                    "-b:a", "192k",
                    str(output_file),
                ])

                try:
                    self._run_ffmpeg_command(cmd_final, "Renderizado final con efectos y subtítulos")
                except Exception as final_err:
                    logger.warning("Fallo en render final con filtros (%s). Copiando video base...", final_err)
                    shutil.copy2(video_with_audio, str(output_file))
            else:
                shutil.copy2(video_with_audio, str(output_file))

            # Exportar fichas multi-plataforma (TikTok + Instagram Reels) automáticamente
            if is_short and story_title:
                try:
                    from .multi_platform_exporter import export_all_platforms
                    export_all_platforms(work_dir, story_title, category=story_cat)
                    print("   📲 [Multi-Plataforma] Fichas FICHA_TIKTOK.txt y FICHA_INSTAGRAM_REELS.txt generadas")
                except Exception as mp_err:
                    logger.debug("No se pudo exportar fichas multi-plataforma: %s", mp_err)

            elapsed = time.time() - start_time
            file_size_mb = os.path.getsize(str(output_file)) / (1024 * 1024)
            print(f"   ✨ ¡Video completado en {elapsed:.1f} segundos! ({file_size_mb:.1f} MB)")
            return str(output_file)

        finally:
            # Limpieza exhaustiva de archivos temporales
            for temp_f in temp_files_to_clean:
                try:
                    if os.path.isfile(temp_f):
                        os.remove(temp_f)
                except Exception:
                    pass
