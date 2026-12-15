"""
Script Principal de Orquestación para KidStoryBot.

Generador automático de videos de cuentos infantiles para YouTube.
Coordina todo el pipeline de producción:
1. Selección de tema educativo / entretenido
2. Redacción de guiones con Google Gemini
3. Creación de ilustraciones con Hugging Face Inference API
4. Síntesis de voz y narración con Microsoft Edge TTS
5. Generación y sincronización de subtítulos en formato SRT
6. Montaje cinematográfico con MoviePy 2.x (Ken Burns, transiciones y audio)
7. Generación de títulos, descripciones y etiquetas SEO optimizadas para YouTube
"""

import argparse
import datetime
import json
import logging
import os
import re
import shutil
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

import config
from pipeline.brain import brain
from pipeline.image_generator import ImageGenerator
from pipeline.seo_generator import SEOGenerator
from pipeline.story_generator import StoryGenerator
from pipeline.subtitle_generator import SubtitleGenerator
from pipeline.video_assembler import VideoAssembler
from pipeline.voice_generator import VoiceGenerator

# Configuración del sistema de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("KidStoryBot.Main")


def slugify(text: str) -> str:
    """
    Convierte un texto en un slug limpio y seguro para nombres de directorios y archivos.

    Elimina tildes, signos de puntuación extraños y reemplaza espacios por guiones.

    Args:
        text: Cadena de texto a procesar.

    Returns:
        str: Cadena normalizada en minúsculas separada por guiones.
    """
    if not text:
        return "cuento"

    # Normalize unicode to decompose accents (e.g., 'á' -> 'a' + '\u0301')
    normalized = unicodedata.normalize("NFKD", text)
    ascii_str = normalized.encode("ascii", "ignore").decode("ascii")

    # Remove non-alphanumeric characters except spaces and hyphens
    clean_str = re.sub(r"[^\w\s-]", "", ascii_str).strip().lower()

    # Collapse multiple spaces or hyphens into a single hyphen
    slug = re.sub(r"[-\s]+", "-", clean_str)

    # Trim leading/trailing hyphens
    slug = slug.strip("-")

    # Limit length for filesystem sanity
    return slug[:50] if slug else "cuento"


def format_duration(seconds: float) -> str:
    """
    Formatea una duración en segundos a una cadena legible (minutos y segundos).

    Args:
        seconds: Tiempo transcurrido en segundos.

    Returns:
        str: Cadena formateada como 'Xm Ys' o 'Xs'.
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    mins = int(seconds // 60)
    secs = seconds % 60
    return f"{mins}m {secs:.1f}s"


def print_banner(batch_index: int, total_batch: int) -> None:
    """
    Imprime un encabezado visual para identificar el video actual en ejecución.

    Args:
        batch_index: Índice actual del lote (1-indexed).
        total_batch: Total de videos solicitados en el lote.
    """
    separator = "=" * 65
    print("\n" + separator)
    print(f"🎬  CURIOBOT STUDIO PRO  |  GENERANDO VIDEO {batch_index} DE {total_batch}")
    print(f"⏰  Fecha: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(separator + "\n")


def resolve_background_music(
    music_arg: Optional[str] = None,
    category: Optional[str] = None,
    topic: Optional[str] = None,
    title: Optional[str] = None,
) -> Optional[str]:
    """
    Resuelve la ruta a la pista de música de fondo con el Agente Curador Musical.
    """
    try:
        from pipeline.music_manager import music_manager
        return music_manager.get_soundtrack(category=category, topic=topic, title=title, preferred_path=music_arg)
    except Exception as exc:
        logger.warning("Error resolviendo música con MusicManager: %s", exc)
        return None


def generate_single_video(
    tema_param: Optional[str],
    music_path: Optional[str],
    custom_output: Optional[str],
    batch_index: int,
    total_batch: int,
    is_short: bool = False,
) -> Dict[str, Any]:
    """
    Ejecuta el pipeline completo para la generación de un único video infantil.

    Args:
        tema_param: Tema opcional indicado por el usuario.
        music_path: Ruta a archivo de música de fondo verificado.
        custom_output: Directorio base de salida opcional.
        batch_index: Número de iteración en lote actual.
        total_batch: Total de videos en el lote.

    Returns:
        Dict[str, Any]: Resumen con las rutas generadas y tiempos de ejecución.
    """
    start_total_time = time.time()
    timing_steps: Dict[str, float] = {}

    print_banner(batch_index, total_batch)

    # --------------------------------------------------------------------------
    # PASO 1: Selección o Generación de Tema
    # --------------------------------------------------------------------------
    step_start = time.time()
    story_gen = StoryGenerator()

    protagonista = ""
    categoria_id = "general"
    char_dna = ""
    anti_rep_context = brain.get_anti_repetition_prompt_context()

    if not tema_param:
        print("💡 No se especificó tema. Seleccionando tema documental inteligente desde el cerebro...")
        topic_info = brain.generate_unique_topic(is_short=is_short)
        topic = topic_info.get("tema_completo", "Misterios de la Ciencia y Fenómenos Inexplicables")
        protagonista = topic_info.get("protagonista", "")
        categoria_id = topic_info.get("categoria_id", "general")
        char_dna = topic_info.get("personaje_dna", "")
        print(f"🧠 Categoría: {topic_info.get('categoria_nombre', 'General')} | Protagonista: {protagonista}")
    else:
        topic = tema_param

    timing_steps["tema"] = time.time() - step_start
    print(f"📝 Tema: {topic} (en {timing_steps['tema']:.1f}s)")

    # --------------------------------------------------------------------------
    # PASO 2: Generación del Guión con Google Gemini
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n📖 [Paso 1/7] Generando guión documental...")
    num_scenes = getattr(config, "SHORTS_SCENES", 3) if is_short else getattr(config, "SCENES_PER_STORY", 6)
    story = story_gen.generate_story(
        topic=topic,
        num_scenes=num_scenes,
        anti_repetition_context=anti_rep_context,
        character_dna=char_dna,
    )
    timing_steps["guion"] = time.time() - step_start

    story_title = story.get("titulo", topic)
    scenes = story.get("escenas", [])
    print(
        f"   ✓ Guión completado: '{story_title}' ({len(scenes)} escenas) "
        f"en {timing_steps['guion']:.1f}s"
    )

    # Crear carpeta de salida única basada en fecha y título normalizado
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    title_slug = slugify(story_title)
    folder_name = f"{today_str}_{title_slug}"

    base_output_dir = Path(custom_output).resolve() if custom_output else Path(config.OUTPUT_DIR).resolve()
    output_folder = base_output_dir / folder_name

    # Handle collision if directory already exists
    counter = 1
    while output_folder.exists():
        output_folder = base_output_dir / f"{folder_name}_{counter:02d}"
        counter += 1

    output_folder.mkdir(parents=True, exist_ok=True)
    scenes_dir = output_folder / "scenes"
    audio_dir = output_folder / "audio"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    print(f"📁 Directorio de trabajo: {output_folder}")

    # Guardar copia del guión en JSON
    story_path = output_folder / "story.json"
    with open(story_path, "w", encoding="utf-8") as f:
        json.dump(story, f, ensure_ascii=False, indent=2)
    logger.info("Guión guardado en: %s", story_path)

    # --------------------------------------------------------------------------
    # PASO 3: Generación de Metraje Híbrido (Metraje Real + Ilustraciones IA)
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n🎥 [Paso 2/7] Obteniendo metraje visual (Metraje Real HD + Ilustraciones IA)...")
    from pipeline.footage_fetcher import FootageFetcher
    footage_fetcher = FootageFetcher()
    enable_real_footage = getattr(config, "ENABLE_REAL_FOOTAGE", True)

    img_gen = ImageGenerator()
    img_gen.is_short = is_short
    if is_short:
        img_gen._target_width = config.SHORTS_WIDTH
        img_gen._target_height = config.SHORTS_HEIGHT
    else:
        img_gen._target_width = config.VIDEO_WIDTH
        img_gen._target_height = config.VIDEO_HEIGHT

    from pipeline.visual_director import VisualDirector
    visual_director = VisualDirector()

    image_paths: List[str] = []
    for idx, scene in enumerate(scenes, start=1):
        scene_num = scene.get("numero", idx)
        broll_file = scenes_dir / f"scene_{scene_num:02d}_broll.mp4"
        img_file = scenes_dir / f"scene_{scene_num:02d}.png"

        final_media = visual_director.acquire_coherent_scene_media(
            scene=scene,
            topic=topic,
            output_image_path=img_file,
            output_broll_path=broll_file,
            footage_fetcher=footage_fetcher if enable_real_footage else None,
            image_generator=img_gen,
            is_short=is_short,
        )
        image_paths.append(str(final_media))

    # Generar miniatura atractiva para YouTube
    thumbnail_path = output_folder / "thumbnail.png"
    first_scene_desc = scenes[0].get("descripcion_visual", "") if scenes else ""
    print("🖼️  Diseñando miniatura de alto impacto para YouTube...")
    img_gen.generate_thumbnail(story_title, first_scene_desc, str(thumbnail_path))
    try:
        from pipeline.thumbnail_designer import ThumbnailDesigner
        td = ThumbnailDesigner()
        td.create_high_ctr_thumbnail(str(thumbnail_path), story_title, str(thumbnail_path), is_short=is_short)
        print("   ✓ Portada de Alto CTR con tipografía 3D lista")
    except Exception as th_err:
        logger.warning("No se pudo aplicar diseño 3D a miniatura: %s", th_err)

    video_real_count = sum(1 for p in image_paths if str(p).lower().endswith((".mp4", ".mov", ".webm", ".mkv")))
    img_count = sum(1 for p in image_paths if str(p).lower().endswith((".png", ".jpg", ".jpeg")))
    timing_steps["imagenes"] = time.time() - step_start
    print(
        f"   ✓ Metraje documental listo: {video_real_count} clips de video real HD + {img_count} ilustraciones/fotos "
        f"en {timing_steps['imagenes']:.1f}s"
    )

    # --------------------------------------------------------------------------
    # PASO 4: Generación de Narración de Voz con Edge TTS
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n🔊 [Paso 3/7] Generando narración de voz con Microsoft Edge TTS...")
    voice_gen = VoiceGenerator()
    audio_paths, word_boundaries = voice_gen.generate_narration(scenes, audio_dir)
    timing_steps["voz"] = time.time() - step_start
    print(
        f"   ✓ {len(audio_paths)} archivos de audio narrados y sincronizados "
        f"en {timing_steps['voz']:.1f}s"
    )

    # --------------------------------------------------------------------------
    # PASO 5: Generación de Subtítulos Sincronizados (SRT)
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n📄 [Paso 4/7] Generando subtítulos sincronizados (SRT)...")
    sub_gen = SubtitleGenerator()
    srt_output_path = output_folder / "subtitles.srt"
    srt_path = sub_gen.generate_srt(
        word_boundaries_per_scene=word_boundaries,
        scenes=scenes,
        output_path=str(srt_output_path),
        audio_paths=audio_paths,
    )
    timing_steps["subtitulos"] = time.time() - step_start
    print(f"   ✓ Archivo SRT creado y calibrado: {srt_output_path.name} en {timing_steps['subtitulos']:.1f}s")

    # --------------------------------------------------------------------------
    # PASO 6: Ensamblaje y Renderizado de Video Acelerado por FFmpeg con SFX
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n🎬 [Paso 5/7] Ensamblando y renderizando video con transiciones y SFX...")
    video_output_path = output_folder / "video.mp4"
    assembler = VideoAssembler()
    if is_short:
        assembler.video_width = config.SHORTS_WIDTH
        assembler.video_height = config.SHORTS_HEIGHT
        assembler.subtitle_font_size = config.SHORTS_SUBTITLE_FONT_SIZE

    sfx_cues = [s.get("sfx", "ninguno") for s in scenes]
    active_music_path = resolve_background_music(music_path, category=categoria_id, topic=topic, title=story_title)
    video_path = assembler.assemble_video(
        image_paths=image_paths,
        audio_paths=audio_paths,
        srt_path=str(srt_path),
        output_path=str(video_output_path),
        background_music_path=active_music_path,
        sfx_cues=sfx_cues,
        add_outro=not is_short,
        word_boundaries=word_boundaries,
    )
    timing_steps["video"] = time.time() - step_start
    print(f"   ✓ Video final renderizado en {format_duration(timing_steps['video'])}")

    # --------------------------------------------------------------------------
    # PASO 7: Generación de Metadatos SEO para YouTube
    # --------------------------------------------------------------------------
    step_start = time.time()
    print("\n📊 [Paso 6/7] Generando metadatos SEO optimizados para YouTube...")
    seo_gen = SEOGenerator()
    metadata = seo_gen.generate_metadata(story)
    metadata_path = output_folder / "metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    timing_steps["seo"] = time.time() - step_start
    print(f"   ✓ Metadatos guardados en {timing_steps['seo']:.1f}s")

    # --------------------------------------------------------------------------
    # PASO 8: Resumen Final y Métricas
    # --------------------------------------------------------------------------
    total_elapsed = time.time() - start_total_time

    print("\n" + "=" * 65)
    print("✅  ¡VIDEO GENERADO EXITOSAMENTE!")
    print(f"   📖 Título:      {story_title}")
    print(f"   📁 Carpeta:     {output_folder}")
    print(f"   🎬 Video:       {video_path}")
    print(f"   🖼️  Thumbnail:   {thumbnail_path}")
    print(f"   📊 Metadata:    {metadata_path}")
    print(f"   📄 Subtítulos:  {srt_path}")
    print(f"   ⏱️  Tiempo Total: {format_duration(total_elapsed)}")
    print("=" * 65)

    # Generar ficha rápida LISTO_PARA_SUBIR.txt
    ready_txt_path = None
    try:
        from generate_daily import create_upload_ready_file
        t_info = {
            "categoria_nombre": categoria_id.replace("_", " ").title(),
            "protagonista": protagonista,
            "protagonista_desc": char_dna,
        }
        ready_txt_path = create_upload_ready_file(output_folder, metadata, story, t_info, is_short=is_short)
    except Exception as txt_err:
        logger.warning("No se pudo generar LISTO_PARA_SUBIR.txt: %s", txt_err)

    # --------------------------------------------------------------------------
    # PASO 9: Copiar archivos listos a la carpeta de subida
    # --------------------------------------------------------------------------
    upload_dir = Path(config.VIDEOS_PARA_SUBIR) / folder_name
    upload_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(video_output_path), str(upload_dir / "video.mp4"))
    shutil.copy2(str(thumbnail_path), str(upload_dir / "thumbnail.png"))
    shutil.copy2(str(metadata_path), str(upload_dir / "metadata.json"))
    shutil.copy2(str(srt_output_path), str(upload_dir / "subtitles.srt"))
    if ready_txt_path and Path(ready_txt_path).is_file():
        shutil.copy2(str(ready_txt_path), str(upload_dir / "LISTO_PARA_SUBIR.txt"))
    print(f"\n📤 Archivos listos para subir copiados a: {upload_dir}")

    # --------------------------------------------------------------------------
    # PASO 10: Registrar en el Cerebro anti-repetición
    # --------------------------------------------------------------------------
    try:
        brain.record_story(
            story_data=story,
            metadata=metadata if isinstance(metadata, dict) else {},
            categoria_id=categoria_id,
            protagonista=protagonista,
            is_short=is_short,
        )
        logger.info("Historia registrada en el cerebro anti-repetición.")
    except Exception as brain_err:
        logger.warning("No se pudo registrar en el cerebro: %s", brain_err)

    return {
        "success": True,
        "title": story_title,
        "output_folder": str(output_folder),
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path),
        "metadata_path": str(metadata_path),
        "srt_path": str(srt_path),
        "total_time": total_elapsed,
        "timing_steps": timing_steps,
    }


def main() -> None:
    """Punto de entrada principal para la ejecución desde línea de comandos."""
    parser = argparse.ArgumentParser(
        description="CurioBot Studio Pro - Generador automático de documentales y misterios para YouTube"
    )
    parser.add_argument(
        "--tema",
        type=str,
        default=None,
        help='Tema del documental o misterio (ej: "El misterio del Triángulo de las Bermudas")',
    )
    parser.add_argument(
        "--short",
        action="store_true",
        help="Generar en formato vertical YouTube Short (9:16 - 30-50s)",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=1,
        help="Número de videos a generar en lote (por defecto: 1)",
    )
    parser.add_argument(
        "--music",
        type=str,
        default=None,
        help="Ruta a archivo de música de fondo (MP3)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Directorio de salida personalizado (opcional)",
    )

    args = parser.parse_args()

    # Validar que batch sea un número positivo
    if args.batch < 1:
        print("❌ Error: El argumento --batch debe ser un número entero mayor o igual a 1.")
        sys.exit(1)

    # Asegurar que los directorios del proyecto existen
    config.ensure_dirs()

    # Resolver música de fondo
    resolved_music = resolve_background_music(args.music)

    successful_videos: List[Dict[str, Any]] = []
    failed_videos: List[Dict[str, Any]] = []

    total_batch_start = time.time()

    for idx in range(1, args.batch + 1):
        try:
            result = generate_single_video(
                tema_param=args.tema,
                music_path=resolved_music,
                custom_output=args.output,
                batch_index=idx,
                total_batch=args.batch,
                is_short=args.short,
            )
            successful_videos.append(result)

        except KeyboardInterrupt:
            print("\n⚠️ Proceso interrumpido por el usuario.")
            break

        except Exception as exc:
            logger.error("Error crítico procesando video %d: %s", idx, exc, exc_info=True)
            print(f"\n❌ Error durante la generación del video {idx}: {exc}")
            failed_videos.append({"index": idx, "error": str(exc)})

            # If running a single video, re-raise to exit with error code
            if args.batch == 1:
                sys.exit(1)

    total_batch_time = time.time() - total_batch_start

    # Si se procesó un lote de múltiples videos, mostrar informe consolidado
    if args.batch > 1:
        print("\n" + "=" * 65)
        print("📊 RESUMEN FINAL DEL LOTE")
        print(f"   Total solicitados: {args.batch}")
        print(f"   Completados con éxito: {len(successful_videos)}")
        print(f"   Fallidos: {len(failed_videos)}")
        print(f"   Tiempo total acumulado: {format_duration(total_batch_time)}")
        print("=" * 65 + "\n")

    if failed_videos and len(successful_videos) == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
