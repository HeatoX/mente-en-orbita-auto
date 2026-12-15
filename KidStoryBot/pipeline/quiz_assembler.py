"""
Módulo Ensamblador de Videos de Quiz / Trivia para CurioBot.

Genera YouTube Shorts y TikToks verticales (1080x1920, 9:16) con:
- Hook dramático y lectura de pregunta de opción múltiple (Edge TTS).
- Tarjetas gráficas de alta resolución con tipografía 3D y diseño glassmorphism.
- Temporizador interactivo de cuenta regresiva de 5 segundos con reloj Tic-Tac.
- Revelación con efecto de campana (Ding) y resaltado en verde esmeralda brillante.
- Explicación científica / histórica de alto impacto.
- Música de fondo con sidechain ducking y normalización -14 LUFS.
"""

import asyncio
import datetime
import json
import logging
import os
import re
import shutil
import subprocess
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

try:
    import imageio_ffmpeg
    FFMPEG_EXE: str = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"

import config
from pipeline.brain import brain
from pipeline.footage_fetcher import FootageFetcher
from pipeline.image_generator import ImageGenerator
from pipeline.music_manager import music_manager
from pipeline.thumbnail_designer import ThumbnailDesigner

logger = logging.getLogger("CurioBot.QuizAssembler")


def slugify(text: str) -> str:
    """Convierte texto a un slug seguro para nombres de archivo."""
    if not text:
        return "quiz"
    normalized = unicodedata.normalize("NFKD", text)
    ascii_str = normalized.encode("ascii", "ignore").decode("ascii")
    clean_str = re.sub(r"[^\w\s-]", "", ascii_str).strip().lower()
    slug = re.sub(r"[-\s]+", "-", clean_str).strip("-")
    return slug[:45] if slug else "quiz"


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    mins = int(seconds // 60)
    secs = seconds % 60
    return f"{mins}m {secs:.1f}s"


class QuizAssembler:
    """Ensamblador de videos verticales de Trivia y Quiz interactivo."""

    def __init__(self):
        self.width = 1080
        self.height = 1920
        self.fps = 24
        self.ffmpeg_exe = FFMPEG_EXE
        self.footage_fetcher = FootageFetcher()
        self.image_gen = ImageGenerator()
        self.image_gen.is_short = True
        self.image_gen._target_width = self.width
        self.image_gen._target_height = self.height

        # Localizar fuentes tipográficas robustas
        self.font_bold = self._resolve_font(["segoeuib.ttf", "arialbd.ttf", "arial.ttf"], 44)
        self.font_title = self._resolve_font(["segoeuib.ttf", "arialbd.ttf", "arial.ttf"], 48)
        self.font_badge = self._resolve_font(["segoeuib.ttf", "arialbd.ttf", "arial.ttf"], 28)
        self.font_option = self._resolve_font(["segoeuib.ttf", "arialbd.ttf", "arial.ttf"], 36)
        self.font_number = self._resolve_font(["segoeuib.ttf", "arialbd.ttf", "arial.ttf"], 72)
        self.font_expl = self._resolve_font(["segoeui.ttf", "arial.ttf"], 30)

    def _resolve_font(self, font_names: List[str], size: int) -> ImageFont.FreeTypeFont:
        search_dirs = [
            Path(config.FONTS_DIR),
            Path(r"C:\Windows\Fonts"),
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
        ]
        for name in font_names:
            for s_dir in search_dirs:
                cand = s_dir / name
                if cand.is_file():
                    try:
                        return ImageFont.truetype(str(cand), size)
                    except Exception:
                        pass
        try:
            return ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()

    def _get_audio_duration(self, audio_path: str) -> float:
        """Calcula la duración exacta de un archivo de audio con FFmpeg."""
        try:
            res = subprocess.run(
                [self.ffmpeg_exe, "-i", str(audio_path)],
                stderr=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):([\d\.]+)", res.stderr)
            if m:
                return float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))
        except Exception as e:
            logger.debug("Error midiendo duración de audio: %s", e)
        # Estimación por tamaño para MP3 a 128kbps
        try:
            p = Path(audio_path)
            if p.is_file() and p.stat().st_size > 0:
                return round(p.stat().st_size / 16000.0, 2)
        except Exception:
            pass
        return 4.0

    def _wrap_text(self, text: str, font: ImageFont.FreeTypeFont, max_width: int, draw: ImageDraw.ImageDraw) -> List[str]:
        """Ajusta automáticamente el texto en múltiples líneas según el ancho máximo en píxeles."""
        words = text.split()
        if not words:
            return []
        lines = []
        cur_line = []
        for word in words:
            test_line = " ".join(cur_line + [word])
            bbox = draw.textbbox((0, 0), test_line, font=font)
            w = bbox[2] - bbox[0]
            if w <= max_width:
                cur_line.append(word)
            else:
                if cur_line:
                    lines.append(" ".join(cur_line))
                    cur_line = [word]
                else:
                    lines.append(word)
                    cur_line = []
        if cur_line:
            lines.append(" ".join(cur_line))
        return lines

    def _render_overlay(
        self,
        question_data: Dict[str, Any],
        state: str,
        countdown_sec: int = 5,
        output_path: str = ""
    ) -> str:
        """
        Renderiza la plantilla gráfica completa (tarjetas, pregunta, opciones, temporizador) en PNG transparente 1080x1920.
        state: 'neutral', 'countdown', 'revealed'
        """
        img = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # 1. Overlay sombreado general de fondo para máximo contraste
        draw.rectangle([(0, 0), (self.width, self.height)], fill=(5, 10, 20, 150))

        # 2. Insignia superior / Categoría
        cat_text = f"🧠 {question_data.get('categoria', 'ENIGMAS Y CIENCIA').upper()}"
        bbox_cat = draw.textbbox((0, 0), cat_text, font=self.font_badge)
        bw = (bbox_cat[2] - bbox_cat[0]) + 40
        bx = (self.width - bw) // 2
        by = 160
        # Píldora de categoría
        draw.rounded_rectangle([(bx, by), (bx + bw, by + 52)], radius=26, fill=(15, 23, 42, 230), outline=(56, 189, 248, 255), width=2)
        draw.text((bx + 20, by + 10), cat_text, font=self.font_badge, fill=(240, 249, 255, 255))

        # 3. Tarjeta de Pregunta (Glassmorphism con borde dorado/cian)
        qw = 960
        qx = (self.width - qw) // 2
        qy = 240
        qh = 310

        draw.rounded_rectangle([(qx, qy), (qx + qw, qy + qh)], radius=24, fill=(15, 23, 42, 235), outline=(245, 158, 11, 230), width=3)

        # Texto de la pregunta auto-ajustado
        pregunta_raw = question_data.get("pregunta", "")
        q_lines = self._wrap_text(pregunta_raw, self.font_title, qw - 70, draw)
        if len(q_lines) > 4:
            # Reintentar con fuente más pequeña si es muy largo
            q_font = self.font_bold
            q_lines = self._wrap_text(pregunta_raw, q_font, qw - 70, draw)
        else:
            q_font = self.font_title

        line_h = 56 if q_font == self.font_title else 50
        total_text_h = len(q_lines) * line_h
        start_text_y = qy + (qh - total_text_h) // 2

        for i, l in enumerate(q_lines):
            bbox_l = draw.textbbox((0, 0), l, font=q_font)
            lw = bbox_l[2] - bbox_l[0]
            draw.text((qx + (qw - lw) // 2, start_text_y + i * line_h), l, font=q_font, fill=(255, 255, 255, 255))

        # 4. Tarjetas de 4 Opciones de Respuesta (A, B, C, D)
        options = question_data.get("opciones", ["Opción A", "Opción B", "Opción C", "Opción D"])[:4]
        letters = ["A", "B", "C", "D"]
        correct_idx = int(question_data.get("indice_correcto", 0))

        card_w = 960
        card_h = 135
        card_x = (self.width - card_w) // 2
        start_card_y = 590
        spacing = 26

        for idx, (letter, opt_text) in enumerate(zip(letters, options)):
            cy = start_card_y + idx * (card_h + spacing)
            is_correct = (idx == correct_idx)

            if state == "revealed":
                if is_correct:
                    # Tarjeta ganadora: Verde Esmeralda Radiante
                    fill_color = (16, 185, 129, 245)
                    border_color = (52, 211, 153, 255)
                    border_w = 4
                    badge_fill = (255, 255, 255, 255)
                    badge_text_color = (16, 185, 129, 255)
                    text_color = (255, 255, 255, 255)
                else:
                    # Tarjetas perdedoras: Atenuadas
                    fill_color = (15, 23, 42, 110)
                    border_color = (51, 65, 85, 140)
                    border_w = 1
                    badge_fill = (30, 41, 59, 160)
                    badge_text_color = (148, 163, 184, 200)
                    text_color = (148, 163, 184, 180)
            else:
                # Estado neutral / cuenta regresiva: Elegante Azul Noche
                fill_color = (15, 23, 42, 220)
                border_color = (56, 189, 248, 180)
                border_w = 2
                badge_fill = (37, 99, 235, 240)
                badge_text_color = (255, 255, 255, 255)
                text_color = (255, 255, 255, 255)

            # Fondo de la tarjeta
            draw.rounded_rectangle([(card_x, cy), (card_x + card_w, cy + card_h)], radius=20, fill=fill_color, outline=border_color, width=border_w)

            # Badge circular de letra (A, B, C, D)
            circle_r = 38
            circle_x = card_x + 30 + circle_r
            circle_y = cy + (card_h // 2)
            draw.ellipse(
                [(circle_x - circle_r, circle_y - circle_r), (circle_x + circle_r, circle_y + circle_r)],
                fill=badge_fill,
            )
            # Letra dentro del badge
            l_char = "✓" if (state == "revealed" and is_correct) else letter
            bbox_ch = draw.textbbox((0, 0), l_char, font=self.font_bold)
            cw = bbox_ch[2] - bbox_ch[0]
            ch = bbox_ch[3] - bbox_ch[1]
            draw.text((circle_x - cw // 2, circle_y - ch // 2 - 4), l_char, font=self.font_bold, fill=badge_text_color)

            # Texto de la opción
            opt_lines = self._wrap_text(opt_text, self.font_option, card_w - 180, draw)
            opt_line_h = 42
            opt_tot_h = len(opt_lines) * opt_line_h
            opt_start_y = cy + (card_h - opt_tot_h) // 2
            for li, ol in enumerate(opt_lines[:2]):
                draw.text((card_x + 130, opt_start_y + li * opt_line_h), ol, font=self.font_option, fill=text_color)

        # 5. Componente Dinámico Inferior (Temporizador de Cuenta Regresiva o Explicación)
        bottom_y = start_card_y + 4 * (card_h + spacing) + 15

        if state == "countdown":
            # Círculo central con el número de segundos restantes (5..4..3..2..1)
            t_radius = 65
            t_cx = self.width // 2
            t_cy = bottom_y + 80
            # Anillo exterior
            draw.ellipse(
                [(t_cx - t_radius, t_cy - t_radius), (t_cx + t_radius, t_cy + t_radius)],
                fill=(15, 23, 42, 245),
                outline=(239, 68, 68, 255) if countdown_sec <= 2 else (245, 158, 11, 255),
                width=5
            )
            sec_str = str(countdown_sec)
            bbox_num = draw.textbbox((0, 0), sec_str, font=self.font_number)
            nw = bbox_num[2] - bbox_num[0]
            nh = bbox_num[3] - bbox_num[1]
            num_color = (239, 68, 68, 255) if countdown_sec <= 2 else (255, 255, 255, 255)
            draw.text((t_cx - nw // 2, t_cy - nh // 2 - 6), sec_str, font=self.font_number, fill=num_color)

            # Etiqueta "¿Cuál es tu respuesta?"
            lbl = "⏳ ¡RESPONDE EN LOS COMENTARIOS!"
            bbox_lbl = draw.textbbox((0, 0), lbl, font=self.font_badge)
            lw = bbox_lbl[2] - bbox_lbl[0]
            draw.text(((self.width - lw) // 2, t_cy + t_radius + 20), lbl, font=self.font_badge, fill=(245, 158, 11, 255))

        elif state == "revealed":
            # Tarjeta de Explicación Fascinante
            exp_w = 960
            exp_h = 240
            exp_x = (self.width - exp_w) // 2
            exp_y = bottom_y

            draw.rounded_rectangle(
                [(exp_x, exp_y), (exp_x + exp_w, exp_y + exp_h)],
                radius=20,
                fill=(15, 23, 42, 245),
                outline=(16, 185, 129, 255),
                width=3
            )

            # Título de revelación
            banner_title = "✨ ¡RESPUESTA CORRECTA!"
            draw.text((exp_x + 35, exp_y + 20), banner_title, font=self.font_bold, fill=(52, 211, 153, 255))

            # Texto de explicación
            explicacion = question_data.get("explicacion", "")
            exp_lines = self._wrap_text(explicacion, self.font_expl, exp_w - 70, draw)
            for li, el in enumerate(exp_lines[:4]):
                draw.text((exp_x + 35, exp_y + 75 + li * 38), el, font=self.font_expl, fill=(241, 245, 249, 255))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, "PNG")

        return output_path

    async def _generate_audio_file(self, text: str, output_path: str, voice: str):
        """Genera un archivo MP3 mediante Microsoft Edge TTS de forma asíncrona."""
        import edge_tts
        rate = getattr(config, "EDGE_TTS_RATE", "-2%")
        pitch = getattr(config, "EDGE_TTS_PITCH", "-10Hz")
        communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        await communicate.save(output_path)

    def assemble_quiz_video(
        self,
        question_data: Dict[str, Any],
        output_folder: Path,
        background_video_or_image: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ensambla el video completo de Quiz / Trivia Short y lo deja listo para YouTube.
        """
        output_folder.mkdir(parents=True, exist_ok=True)
        work_dir = output_folder
        temp_files_to_clean: List[str] = []

        start_time = time.time()
        print("\n" + "=" * 65)
        print("🧠  GENERANDO VIDEO QUIZ / TRIVIA INTERACTIVO (SHORTS 9:16)")
        print(f"📂  Categoría: {question_data.get('categoria', 'General')}")
        print(f"❓  Pregunta:  {question_data.get('pregunta')}")
        print("=" * 65 + "\n")

        # -------------------------------------------------------------
        # PASO 1: Locución de Voces con Edge TTS
        # -------------------------------------------------------------
        print("🔊 [1/5] Generando locución ultra-realista con Microsoft Edge TTS...")
        voice = getattr(config, "EDGE_TTS_VOICE", "es-MX-JorgeNeural")
        pregunta = str(question_data.get("pregunta") or "")
        opciones = question_data.get("opciones") or ["A", "B", "C", "D"]
        try:
            correct_idx = int(question_data.get("indice_correcto", 0))
            if correct_idx < 0 or correct_idx >= len(opciones):
                correct_idx = 0
        except Exception:
            correct_idx = 0
        letters = ["A", "B", "C", "D"]
        correct_letter = letters[correct_idx] if correct_idx < len(letters) else "A"
        correct_text = str(opciones[correct_idx]) if correct_idx < len(opciones) else ""
        explicacion = str(question_data.get("explicacion") or "")

        text_part1 = f"¿Sabías esto? {pregunta}"
        text_part2 = "Tienes cinco segundos para responder en los comentarios..."
        text_part3 = (
            f"¡La respuesta correcta es la opción {correct_letter}: {correct_text}! "
            f"{explicacion} ¿Acertaste? Comenta tu respuesta y suscríbete para más enigmas."
        )

        audio_p1 = str(work_dir / "_temp_q_audio1.mp3")
        audio_p2 = str(work_dir / "_temp_q_audio2.mp3")
        audio_p3 = str(work_dir / "_temp_q_audio3.mp3")
        temp_files_to_clean.extend([audio_p1, audio_p2, audio_p3])

        asyncio.run(self._generate_audio_file(text_part1, audio_p1, voice))
        asyncio.run(self._generate_audio_file(text_part2, audio_p2, voice))
        asyncio.run(self._generate_audio_file(text_part3, audio_p3, voice))

        dur_p1 = self._get_audio_duration(audio_p1)
        dur_p2 = self._get_audio_duration(audio_p2)
        dur_p3 = self._get_audio_duration(audio_p3)
        dur_countdown = 5.0

        # Cálculo de marcas de tiempo milimétricas
        t_start_p1 = 0.0
        t_start_p2 = dur_p1 + 0.3
        t_start_countdown = t_start_p2 + dur_p2 + 0.2
        t_reveal = t_start_countdown + dur_countdown
        t_start_p3 = t_reveal + 0.5
        total_video_duration = t_start_p3 + dur_p3 + 1.2

        print(f"   ✓ Pregunta: {dur_p1:.1f}s | Urgencia: {dur_p2:.1f}s | Cuenta regresiva: {dur_countdown:.1f}s | Revelación: {dur_p3:.1f}s")
        print(f"   ⏱️  Duración total calculada: {total_video_duration:.1f} segundos")

        # -------------------------------------------------------------
        # PASO 2: Obtención de Fondo Visual (Stock Real o FLUX 8K)
        # -------------------------------------------------------------
        print("\n🎥 [2/5] Obteniendo fondo visual cinematográfico...")
        bg_media = background_video_or_image
        bg_is_video = False

        if not bg_media or not os.path.isfile(bg_media):
            # Intentar video real en Pexels / Pixabay con visual_query
            v_query = question_data.get("visual_query", "ancient ruins mystery")
            broll_candidate = str(work_dir / "_temp_bg_broll.mp4")
            fetched = self.footage_fetcher.fetch_footage(v_query, broll_candidate, is_short=True, min_duration=total_video_duration)
            if fetched and os.path.isfile(fetched):
                bg_media = fetched
                bg_is_video = True
                temp_files_to_clean.append(bg_media)
                print("   ✓ Metraje real B-Roll obtenido de archivo")
            else:
                # Fallback garantizado a ilustración FLUX 8K (100% gratuito)
                img_path = str(work_dir / "_temp_bg_flux.png")
                flux_prompt = question_data.get("flux_prompt", f"Cinematic documentary photo of {v_query}, dramatic lighting, 8k")
                self.image_gen.generate_scene_image(flux_prompt, img_path)
                bg_media = img_path
                bg_is_video = False
                temp_files_to_clean.append(bg_media)
                print("   ✓ Ilustración cinematográfica 8K generada con FLUX")

        # -------------------------------------------------------------
        # PASO 3: Renderizado de Overlays Gráficos (PNG Transparente)
        # -------------------------------------------------------------
        print("\n🎨 [3/5] Diseñando tarjetas interactivas y temporizador animado...")
        overlay_neutral = str(work_dir / "_temp_overlay_neutral.png")
        overlay_revealed = str(work_dir / "_temp_overlay_revealed.png")
        temp_files_to_clean.extend([overlay_neutral, overlay_revealed])

        self._render_overlay(question_data, state="neutral", output_path=overlay_neutral)
        self._render_overlay(question_data, state="revealed", output_path=overlay_revealed)

        # Generar 5 estados del temporizador (5, 4, 3, 2, 1)
        countdown_overlays = {}
        for sec in range(5, 0, -1):
            c_path = str(work_dir / f"_temp_overlay_count_{sec}.png")
            temp_files_to_clean.append(c_path)
            self._render_overlay(question_data, state="countdown", countdown_sec=sec, output_path=c_path)
            countdown_overlays[sec] = c_path

        # -------------------------------------------------------------
        # PASO 4: Mezcla de Audio Multicapa (Voces + Tic-Tac + Ding + BGM)
        # -------------------------------------------------------------
        print("\n🎵 [4/5] Ensamblando y mezclando audio multicapa con SFX...")
        tick_sfx = Path(config.BASE_DIR) / "assets" / "sfx" / "tick_tock.wav"
        ding_sfx = Path(config.BASE_DIR) / "assets" / "sfx" / "chime_ding.wav"

        # Música de fondo de concentración y misterio sutil (sin zumbidos)
        bgm_track = music_manager.get_soundtrack(category="quiz", topic=question_text)

        mixed_audio = str(work_dir / "_temp_mixed_audio.wav")
        temp_files_to_clean.append(mixed_audio)

        inputs_a = [
            "-i", audio_p1,  # 0: Pregunta
            "-i", audio_p2,  # 1: Urgencia
            "-i", str(tick_sfx),  # 2: Tic-Tac
            "-i", str(ding_sfx),  # 3: Ding
            "-i", audio_p3,  # 4: Revelación
        ]

        ms_p1 = int(t_start_p1 * 1000)
        ms_p2 = int(t_start_p2 * 1000)
        ms_count = int(t_start_countdown * 1000)
        ms_ding = int(t_reveal * 1000)
        ms_p3 = int(t_start_p3 * 1000)

        fc_a = [
            f"[0:a]adelay={ms_p1}|{ms_p1},volume=1.0[a0]",
            f"[1:a]adelay={ms_p2}|{ms_p2},volume=1.0[a1]",
            f"[2:a]adelay={ms_count}|{ms_count},volume=0.85[a2]",
            f"[3:a]adelay={ms_ding}|{ms_ding},volume=0.90[a3]",
            f"[4:a]adelay={ms_p3}|{ms_p3},volume=1.0[a4]",
            "[a0][a1][a2][a3][a4]amix=inputs=5:duration=longest:dropout_transition=2[voices_sfx]",
        ]

        if bgm_track and os.path.isfile(bgm_track):
            inputs_a.extend(["-stream_loop", "-1", "-i", bgm_track])  # 5: BGM
            fc_a.append("[5:a]highpass=f=100,lowpass=f=13500,volume=0.11[bgm]")
            fc_a.append("[voices_sfx]highpass=f=80,lowpass=f=14500,asplit=2[vsp1][vsp2]")
            fc_a.append("[bgm][vsp2]sidechaincompress=threshold=0.07:ratio=4.5:attack=120:release=650[ducked]")
            fc_a.append("[vsp1][ducked]amix=inputs=2:duration=first:dropout_transition=2[amix_raw]")
        else:
            fc_a.append("[voices_sfx]anull[amix_raw]")

        # Normalización -14 LUFS estándar de YouTube
        fc_a.append("[amix_raw]loudnorm=I=-14:LRA=7:tp=-1.5[aout]")

        cmd_mix_audio = [
            self.ffmpeg_exe, "-y",
            *inputs_a,
            "-filter_complex", ";".join(fc_a),
            "-map", "[aout]",
            "-c:a", "pcm_s16le",
            "-t", f"{total_video_duration:.2f}",
            mixed_audio,
        ]
        subprocess.run(cmd_mix_audio, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        # -------------------------------------------------------------
        # PASO 5: Renderizado de Video Acelerado con FFmpeg
        # -------------------------------------------------------------
        print("\n🎬 [5/5] Renderizando video vertical final (1080x1920 9:16)...")
        video_output = str(output_folder / "video.mp4")

        # Preparar entradas visuales
        # Input 0: Fondo (video en bucle o imagen animada Ken Burns)
        inputs_v = []
        w = self.width
        h = self.height
        fps = self.fps

        if bg_is_video:
            inputs_v.extend(["-stream_loop", "-1", "-i", bg_media])
            bg_filter = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps},eq=contrast=1.05:brightness=-0.02:saturation=1.05[bg]"
        else:
            inputs_v.extend(["-loop", "1", "-i", bg_media])
            bg_filter = f"[0:v]scale=1620:2880:force_original_aspect_ratio=increase,crop=1620:2880,zoompan=z='min(zoom+0.0008,1.15)':d={int(total_video_duration*fps)}:s={w}x{h}:fps={fps},eq=contrast=1.05:brightness=-0.02:saturation=1.05[bg]"

        # Overlays:
        # Input 1: neutral
        # Input 2..6: count 5..1
        # Input 7: revealed
        inputs_v.extend(["-loop", "1", "-i", overlay_neutral])
        for sec in range(5, 0, -1):
            inputs_v.extend(["-loop", "1", "-i", countdown_overlays[sec]])
        inputs_v.extend(["-loop", "1", "-i", overlay_revealed])

        # Input 8: Audio final (es el noveno -i en la línea de comando)
        inputs_v.extend(["-i", mixed_audio])
        aud_stream_idx = 8

        # Construcción del grafo de filtros de superposición temporal
        fc_v = [bg_filter]
        
        # 1. Overlay Neutral: desde 0 hasta inicio de cuenta regresiva
        fc_v.append(f"[bg][1:v]overlay=0:0:enable='lte(t,{t_start_countdown:.2f})'[v0]")

        # 2. Overlays de Cuenta Regresiva (segundo por segundo de 5 a 1)
        cur_v = "v0"
        for i, sec in enumerate(range(5, 0, -1)):
            inp_idx = 2 + i
            st_sec = t_start_countdown + (5 - sec) * 1.0
            end_sec = st_sec + 1.0
            nxt_v = f"vc{sec}"
            fc_v.append(f"[{cur_v}][{inp_idx}:v]overlay=0:0:enable='between(t,{st_sec:.2f},{end_sec:.2f})'[{nxt_v}]")
            cur_v = nxt_v

        # 3. Overlay Revelado: desde el final de la cuenta regresiva hasta el final del video
        fc_v.append(f"[{cur_v}][7:v]overlay=0:0:enable='gte(t,{t_reveal:.2f})'[vout]")

        cmd_video = [
            self.ffmpeg_exe, "-y",
            *inputs_v,
            "-filter_complex", ";".join(fc_v),
            "-map", "[vout]",
            "-map", f"{aud_stream_idx}:a",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", f"{total_video_duration:.2f}",
            video_output,
        ]

        try:
            subprocess.run(cmd_video, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as ff_err:
            err_details = ff_err.stderr.decode("utf-8", errors="replace")[-600:] if ff_err.stderr else str(ff_err)
            logger.error("FFmpeg falló al ensamblar quiz video:\n%s", err_details)
            raise RuntimeError(f"Error FFmpeg renderizando quiz: {err_details}") from ff_err

        # -------------------------------------------------------------
        # PASO 6: Miniatura de Alto CTR y Metadatos SEO
        # -------------------------------------------------------------
        thumbnail_output = str(output_folder / "thumbnail.png")
        try:
            td = ThumbnailDesigner()
            # Miniatura 3D vertical
            thumb_title = f"¿SABÍAS ESTO?\n{question_data.get('categoria', 'Trivia').upper()}"
            td.create_high_ctr_thumbnail(overlay_neutral, thumb_title, thumbnail_output, is_short=True)
        except Exception as th_err:
            logger.warning("Fallo en diseño de miniatura 3D: %s", th_err)
            shutil.copy2(overlay_neutral, thumbnail_output)

        # Ficha técnica JSON
        metadata = {
            "titulo_youtube": f"¿Sabías esto? {question_data.get('pregunta', '')[:65]} #Shorts #Curiosidades",
            "descripcion": (
                f"🧠 Pon a prueba tu mente: {question_data.get('pregunta')}\n\n"
                f"Respuesta correcta: {correct_letter}) {correct_text}\n"
                f"🔬 Explicación: {explicacion}\n\n"
                f"¿Acertaste antes de que terminara el tiempo? ¡Comenta tu respuesta y suscríbete para más curiosidades y misterios del mundo!\n\n"
                f"#Shorts #Quiz #Trivia #Curiosidades #Ciencia #Misterio #DatosCuriosos #Aprender"
            ),
            "tags": [
                "quiz", "trivia", "shorts", "curiosidades", "preguntas y respuestas",
                "datos curiosos", "ciencia", "misterios", "adivinanzas", "conocimiento"
            ],
            "categoria": "Education",
        }
        metadata_file = output_folder / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        # Ficha LISTO_PARA_SUBIR.txt
        ready_file = output_folder / "LISTO_PARA_SUBIR.txt"
        ready_content = f"""╔══════════════════════════════════════════════════════════════╗
║           📋 LISTO PARA SUBIR A YOUTUBE (QUIZ SHORT)        ║
║           Generado por CurioBot Studio Pro                  ║
║           {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}                              ║
╚══════════════════════════════════════════════════════════════╝

🎬 FORMATO: YouTube Short de Preguntas y Respuestas (Vertical 9:16 - {total_video_duration:.1f}s)
🧠 CATEGORÍA: {question_data.get('categoria', 'General')}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📌 1. TÍTULO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{metadata['titulo_youtube']}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📝 2. DESCRIPCIÓN:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{metadata['descripcion']}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🏷️ 3. TAGS / ETIQUETAS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{', '.join(metadata['tags'])}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚙️ 4. CONFIGURACIÓN EN YOUTUBE STUDIO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  📂 Categoría:                Educación
  👶 ¿Es contenido para niños?: ❌ NO (Permite comentarios, viralidad y monetización máxima)
  🤖 Contenido alterado/IA:     ✅ SÍ
  🔔 Idioma del video:         Español
"""
        with open(ready_file, "w", encoding="utf-8") as f:
            f.write(ready_content)

        # -------------------------------------------------------------
        # PASO 7: Copiar a 'videos_para_subir'
        # -------------------------------------------------------------
        upload_dest = Path(config.VIDEOS_PARA_SUBIR) / output_folder.name
        upload_dest.mkdir(parents=True, exist_ok=True)
        for fname in ["video.mp4", "thumbnail.png", "metadata.json", "LISTO_PARA_SUBIR.txt"]:
            src = output_folder / fname
            if src.is_file():
                shutil.copy2(str(src), str(upload_dest / fname))

        # Registrar en Cerebro
        try:
            brain.record_story(
                story_data={"titulo": metadata["titulo_youtube"], "moraleja": explicacion, "escenas": []},
                metadata=metadata,
                categoria_id="quiz_interactivo",
                protagonista=question_data.get("categoria", "Trivia"),
                is_short=True,
            )
        except Exception:
            pass

        # Limpiar temporales
        for tf in temp_files_to_clean:
            try:
                if os.path.isfile(tf):
                    os.remove(tf)
            except Exception:
                pass

        elapsed = time.time() - start_time
        print("\n" + "=" * 65)
        print("✅  ¡VIDEO QUIZ GENERADO EXITOSAMENTE!")
        print(f"   🎬 Archivo final: {video_output}")
        print(f"   📂 Copiado en:    {upload_dest}")
        print(f"   ⏱️  Tiempo render: {format_duration(elapsed)}")
        print("=" * 65 + "\n")

        return {
            "success": True,
            "video_path": video_output,
            "upload_folder": str(upload_dest),
            "duration": total_video_duration,
            "render_time": elapsed,
            "question": question_data.get("pregunta"),
        }


def generate_single_quiz_video(use_ai: bool = False, category: Optional[str] = None) -> Dict[str, Any]:
    """Función de conveniencia para generar un video de Quiz desde el panel o CLI."""
    from pipeline.quiz_generator import QuizGenerator
    qg = QuizGenerator()
    question = qg.get_question(use_ai=use_ai, category=category)

    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    slug = slugify(question.get("pregunta", "quiz"))
    folder_name = f"{today_str}_QUIZ_{slug}"
    output_dir = Path(config.OUTPUT_DIR) / folder_name

    assembler = QuizAssembler()
    return assembler.assemble_quiz_video(question, output_dir)
