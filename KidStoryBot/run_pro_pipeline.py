"""
Orquestador Maestro Pro (Local + Kaggle 2x T4 GPU).

Conecta toda la arquitectura mejorada sin romper el código existente:
1. FormatRotator (rotación nicho-coherente semanal + anti-repetición).
2. ProScriptwriter (2 agentes: Guionista multi-plano + Crítico de retención).
3. NeuralVoiceEngine (Kokoro-82M en GPU o Edge-TTS emocional + Pedalboard DSP).
4. AIVideoEngine (Video IA LTX-Video en GPU + auditoría semántica estricta >=8/10 + FLUX local + 30FPS xfade).
5. VideoAssembler (auto-ducking, Foley, subtítulos cinéticos .ass, tarjetas Noir & Gold, NVENC/CRF 19).
6. ThumbnailDesigner A/B + Telegram Notifier + YouTube Auto-Uploader opcional.

Uso:
    python run_pro_pipeline.py --mode auto --max-videos 1
    python run_pro_pipeline.py --mode short --topic "El camarón pistola"
    python run_pro_pipeline.py --mode largo --topic "La Cueva de Movile"
    python run_pro_pipeline.py --mode quiz
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.ai_video_engine import AIVideoEngine, FFMPEG_EXE, has_cuda
from pipeline.format_rotator import FormatRotator
from pipeline.footage_fetcher import FootageFetcher
from pipeline.image_generator import ImageGenerator
from pipeline.neural_voice import NeuralVoiceEngine
from pipeline.pro_scriptwriter import ProScriptwriter
from pipeline.subtitle_generator import SubtitleGenerator
from pipeline.video_assembler import VideoAssembler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("CurioBot.ProPipeline")


def _slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text or "video").encode("ascii", "ignore").decode("ascii")
    clean = re.sub(r"[^\w\s-]", "", norm).strip().lower()
    return re.sub(r"[-\s]+", "-", clean).strip("-")[:50] or "video"


def _probe_audio_duration(audio_path: str) -> float:
    res = subprocess.run(
        [FFMPEG_EXE, "-i", audio_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr or "")
    if m:
        return max(1.5, int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)))
    return 6.0


def produce_pro_video(
    topic: str,
    is_short: bool = True,
    format_style: str = "documental",
    notify_telegram: bool = True,
    upload_youtube: bool = False,
) -> Dict[str, Any]:
    """Ejecuta el pipeline profesional completo para un video."""
    t0 = time.time()
    config.ensure_dirs()
    mode_tag = "SHORT" if is_short else "LARGO"
    logger.info("🎬 Iniciando producción PRO [%s | %s | GPU=%s]: %s", mode_tag, format_style, has_cuda(), topic)

    # 0) Si el formato es Quiz, delegar al ensamblador de Quiz especializado existente
    if format_style == "short_quiz":
        try:
            from pipeline.quiz_generator import QuizGenerator
            from pipeline.quiz_assembler import QuizAssembler
            qg = QuizGenerator()
            qa = QuizAssembler()
            quiz_data = qg.generate_quiz(topic=topic) if hasattr(qg, "generate_quiz") else None
            if quiz_data and hasattr(qa, "assemble_quiz"):
                quiz_out = qa.assemble_quiz(quiz_data)
                return {"video_path": str(quiz_out), "topic": topic, "format": format_style, "elapsed": time.time() - t0}
        except Exception as q_err:
            logger.warning("Quiz especializado no disponible (%s). Produciendo como Short dinámico...", q_err)

    # 1) Guión de 2 agentes (Guionista multi-plano + Crítico de Retención)
    anti_rep = ""
    try:
        from pipeline.brain import brain
        anti_rep = brain.get_anti_repetition_prompt_context()
    except Exception:
        pass

    writer = ProScriptwriter()
    story = writer.generate_script(
        topic=topic,
        is_short=is_short,
        anti_repetition_context=anti_rep,
        format_style=format_style,
        run_critic=True,
    )
    title = story.get("titulo", topic)
    scenes = story.get("escenas", [])

    # Carpeta de trabajo
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    out_dir = Path(config.OUTPUT_DIR) / f"{today}_{mode_tag}_PRO_{_slugify(title)}"
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir = out_dir / "scenes"
    audio_dir = out_dir / "audio"
    scenes_dir.mkdir(exist_ok=True)
    audio_dir.mkdir(exist_ok=True)
    (out_dir / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) Narración primero (para conocer la duración EXACTA de cada escena antes de cortar planos!)
    logger.info("🔊 Generando narración neuronal/emocional...")
    voice_engine = NeuralVoiceEngine()
    audio_paths, word_boundaries = voice_engine.generate_narration(scenes, str(audio_dir))
    scene_durations = [_probe_audio_duration(a) for a in audio_paths]

    # 3) Subtítulos sincronizados
    srt_path = str(out_dir / "subtitles.srt")
    SubtitleGenerator().generate_srt(
        word_boundaries_per_scene=word_boundaries,
        scenes=scenes,
        output_path=srt_path,
        audio_paths=audio_paths,
    )

    # 4) Motor Visual Dinámico (Video IA en GPU + Stock auditado >=8/10 + FLUX + 30FPS xfade)
    logger.info("🎥 Construyendo planos dinámicos (1 corte cada 3-4s, cero imágenes estáticas)...")
    video_engine = AIVideoEngine(is_short=is_short)
    footage_fetcher = FootageFetcher() if getattr(config, "ENABLE_REAL_FOOTAGE", True) else None
    img_gen = ImageGenerator()
    img_gen.is_short = is_short

    scene_clips: List[str] = []
    for idx, (scene, dur) in enumerate(zip(scenes, scene_durations), start=1):
        clip_path = video_engine.build_scene_video(
            scene=scene,
            topic=topic,
            scene_duration=dur,
            work_dir=scenes_dir,
            footage_fetcher=footage_fetcher,
            image_generator=img_gen,
            scene_index=idx,
        )
        scene_clips.append(str(clip_path))

    # 5) Música de fondo coherente
    music_path = None
    try:
        from pipeline.music_manager import music_manager
        music_path = music_manager.get_soundtrack(category=format_style, topic=topic, title=title)
    except Exception:
        pass

    # 6) Ensamblaje final profesional (Audio Ducking, Foley, Subtítulos .ass, Noir & Gold, NVENC/CRF 19)
    logger.info("🎞️ Ensamblando master final...")
    assembler = VideoAssembler(
        video_width=config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH,
        video_height=config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT,
        fps=config.FPS,
    )
    final_video = str(out_dir / f"{_slugify(title)}_{mode_tag}.mp4")
    sfx_cues = [str(s.get("sfx", "none")) for s in scenes]
    assembler.assemble_video(
        image_paths=scene_clips,
        audio_paths=audio_paths,
        srt_path=srt_path,
        output_path=final_video,
        background_music_path=music_path,
        sfx_cues=sfx_cues,
        add_outro=not is_short,
        word_boundaries=word_boundaries,
    )

    # 7) Miniaturas A/B de alto CTR
    thumb_a = out_dir / "thumbnail.png"
    thumb_b = out_dir / "thumbnail_B.png"
    raw_thumb = out_dir / "raw_thumb.png"
    try:
        first_prompt = scenes[0].get("descripcion_visual_a", title) if scenes else title
        gen_t = video_engine.generate_local_flux_image(
            f"YouTube documentary thumbnail, dramatic cinematic lighting, {first_prompt}, 8k, no text",
            raw_thumb,
        )
        if gen_t is None:
            img_gen.generate_thumbnail(title, first_prompt, str(raw_thumb))
        if raw_thumb.is_file():
            from pipeline.thumbnail_designer import ThumbnailDesigner
            td = ThumbnailDesigner()
            td.create_high_ctr_thumbnail(str(raw_thumb), title, str(thumb_a), is_short=is_short)
            td.create_variant_b_thumbnail(str(raw_thumb), title, str(thumb_b), is_short=is_short)
    except Exception as t_err:
        logger.warning("Miniaturas A/B omitidas: %s", t_err)

    # Copiar a carpeta videos_para_subir
    ready_dir = Path(config.VIDEOS_PARA_SUBIR) / out_dir.name
    ready_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(final_video, str(ready_dir / Path(final_video).name))
    seo = story.get("seo") or {}
    meta_txt = (
        f"TÍTULO: {seo.get('titulo_youtube', title)}\n\n"
        f"DESCRIPCIÓN:\n{seo.get('descripcion', '')}\n\n"
        f"TAGS: {', '.join(seo.get('tags', []))}\n\n"
        f"COMENTARIO FIJADO:\n{seo.get('comentario_fijado', '')}\n"
    )
    (ready_dir / "LISTO_PARA_SUBIR.txt").write_text(meta_txt, encoding="utf-8")

    # 8) Notificación y botones de aprobación en Telegram
    if notify_telegram:
        try:
            from pipeline.telegram_notifier import send_video_for_approval
            send_video_for_approval(
                video_path=final_video,
                title=seo.get("titulo_youtube", title),
                description=seo.get("descripcion", ""),
                tags=seo.get("tags", []),
                pinned_comment=seo.get("comentario_fijado", ""),
                thumbnail_path=str(thumb_a) if thumb_a.is_file() else None,
                is_short=is_short,
            )
        except Exception as tg_err:
            logger.warning("Notificación Telegram omitida: %s", tg_err)

    # 9) Subida automática opcional a YouTube (por defecto en privado/público según YOUTUBE_PRIVACY)
    if upload_youtube:
        try:
            import os
            from pipeline.youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            if uploader.authenticate():
                privacy = os.getenv("YOUTUBE_PRIVACY", "public")
                yt_meta = {
                    "titulo_youtube": seo.get("titulo_youtube", title),
                    "descripcion": seo.get("descripcion", ""),
                    "tags": seo.get("tags", []),
                }
                vid_id = uploader.upload_video(
                    video_path=final_video,
                    metadata=yt_meta,
                    thumbnail_path=str(thumb_a) if thumb_a.is_file() else None,
                    privacy_status=privacy,
                )
                if vid_id:
                    logger.info("🚀 Video publicado en YouTube: https://youtu.be/%s", vid_id)
        except Exception as yt_err:
            logger.warning("Subida YouTube omitida: %s", yt_err)

    elapsed = round(time.time() - t0, 1)
    logger.info("✨ Producción PRO completada en %.1fs -> %s", elapsed, final_video)
    return {
        "video_path": final_video,
        "ready_dir": str(ready_dir),
        "title": title,
        "topic": topic,
        "format": format_style,
        "elapsed": elapsed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CurioBot Studio PRO — Producción Cinematográfica con Rotación Inteligente")
    parser.add_argument("--mode", choices=["auto", "short", "largo", "quiz", "tech"], default="auto")
    parser.add_argument("--topic", type=str, default="", help="Tema manual (opcional)")
    parser.add_argument("--max-videos", type=int, default=1, help="Cantidad de videos en modo auto")
    parser.add_argument("--no-telegram", action="store_true", help="Desactivar envío a Telegram")
    parser.add_argument("--upload-youtube", action="store_true", help="Subir automáticamente en borrador/privado a YouTube")
    parser.add_argument("--analyze-only", action="store_true", help="Solo ejecutar el Bot Analista de métricas y salir")
    args = parser.parse_args()

    # Bot Analista Semanal automático (corre 1 vez cada 6 días en silencio o bajo demanda con --analyze-only)
    try:
        from pipeline.growth_analyst import run_growth_analysis, should_run_weekly_analysis
        if args.analyze_only:
            run_growth_analysis(notify_telegram=not args.no_telegram)
            return
        if args.upload_youtube and should_run_weekly_analysis():
            logger.info("📊 Ejecutando análisis semanal automático de métricas YouTube...")
            run_growth_analysis(notify_telegram=not args.no_telegram)
    except Exception as ga_err:
        logger.debug("GrowthAnalyst omitido: %s", ga_err)

    rotator = FormatRotator()

    if args.mode == "auto":
        plan = rotator.get_today_plan(max_videos=args.max_videos)
        for item in plan:
            res = produce_pro_video(
                topic=args.topic or item["topic"],
                is_short=item["is_short"],
                format_style=item["format"],
                notify_telegram=not args.no_telegram,
                upload_youtube=args.upload_youtube,
            )
            rotator.mark_produced(res["topic"], res["format"], res["video_path"])
    else:
        is_short = args.mode != "largo"
        fmt_map = {"short": "short_misterio", "largo": "documental_largo", "quiz": "short_quiz", "tech": "short_tech_ciencia"}
        fmt = fmt_map[args.mode]
        topic = args.topic or rotator.pick_fresh_topic("tecnologia_futuro" if args.mode == "tech" else "ciencia_misterio")
        res = produce_pro_video(
            topic=topic,
            is_short=is_short,
            format_style=fmt,
            notify_telegram=not args.no_telegram,
            upload_youtube=args.upload_youtube,
        )
        rotator.mark_produced(res["topic"], res["format"], res["video_path"])


if __name__ == "__main__":
    main()
