"""
Script de Producción Diaria para KidStoryBot con Memoria y Cerebro Anti-Repetición.

Genera automáticamente 2 videos largos + 2 YouTube Shorts cada día.
Garantiza variedad absoluta rotando personajes, temáticas, moralejas y estilos visuales.
Cada video incluye un archivo LISTO_PARA_SUBIR.txt con título, descripción
y tags listos para copiar y pegar en YouTube Studio.

Uso:
    python generate_daily.py
    python generate_daily.py --music assets/music/lullaby.mp3
    python generate_daily.py --solo-largos
    python generate_daily.py --solo-shorts
"""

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

logger = logging.getLogger("CurioBot.Daily")


def slugify(text: str) -> str:
    """Convierte texto a slug seguro para nombres de carpeta."""
    if not text:
        return "cuento"
    normalized = unicodedata.normalize("NFKD", text)
    ascii_str = normalized.encode("ascii", "ignore").decode("ascii")
    clean_str = re.sub(r"[^\w\s-]", "", ascii_str).strip().lower()
    slug = re.sub(r"[-\s]+", "-", clean_str).strip("-")
    return slug[:50] if slug else "cuento"


def format_duration(seconds: float) -> str:
    """Formatea segundos a cadena legible."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    mins = int(seconds // 60)
    secs = seconds % 60
    return f"{mins}m {secs:.1f}s"


def create_upload_ready_file(
    output_dir: Path,
    metadata: dict,
    story: dict,
    topic_info: dict,
    is_short: bool = False
) -> Path:
    """
    Crea el Bloc de Notas maestro listo para publicar en YouTube Studio.
    100% Humano • Cero Menciones de IA • Optimizado para Retención y CTR.
    """
    from pipeline.youtube_swarm import YouTubeSwarm
    swarm = YouTubeSwarm()
    topic_str = topic_info.get("tema_completo", story.get("titulo", "Misterios del Mundo"))
    
    # Asegurar que los metadatos pasen por el filtro de sigilo humano
    clean_title = swarm.stealth_agent.purge_ai_traces(metadata.get("titulo_youtube", story.get("titulo", "")))
    clean_desc = swarm.stealth_agent.purge_ai_traces(metadata.get("descripcion", ""))
    tags = metadata.get("tags", [])
    clean_tags = [swarm.stealth_agent.purge_ai_traces(t) for t in tags if swarm.stealth_agent.purge_ai_traces(t)]
    
    card_path = swarm.stealth_agent.generate_human_upload_card(
        output_dir=output_dir,
        title=clean_title,
        description=clean_desc,
        tags=clean_tags,
        category_name=metadata.get("categoria", "Ciencia y Tecnología"),
        category_id=metadata.get("categoria_id", "28"),
        is_short=is_short,
        topic=topic_str,
    )
    
    # También guardar copia como LISTO_PARA_SUBIR.txt para compatibilidad
    alt_file = output_dir / "LISTO_PARA_SUBIR.txt"
    try:
        shutil.copy2(str(card_path), str(alt_file))
    except Exception:
        pass
        
    return card_path


def generate_video(
    topic_info: Dict[str, Any],
    is_short: bool,
    music_path: Optional[str],
    video_number: int,
    total_videos: int,
) -> dict:
    """
    Genera un video completo (largo o short) utilizando el cerebro para no repetir.
    """
    start_time = time.time()
    video_type = "SHORT" if is_short else "LARGO"
    topic = topic_info.get("tema_completo", "Misterios de la Ciencia y Fenómenos Inexplicables")
    protagonista = topic_info.get("protagonista", "")
    categoria_id = topic_info.get("categoria_id", "general")

    print(f"\n{'='*65}")
    print(f"🎬  VIDEO {video_number}/{total_videos}  |  TIPO: {video_type}")
    print(f"🧠  Categoría: {topic_info.get('categoria_nombre', 'General')}")
    print(f"🐾  Protagonista: {protagonista}")
    print(f"📝  Premisa: {topic}")
    print(f"⏰  {datetime.datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*65}\n")

    # --- Paso 1: Generar Guión con Memoria ---
    print("📖 [1/7] Generando guión con Google Gemini...")
    story_gen = StoryGenerator()
    num_scenes = config.SHORTS_SCENES if is_short else config.SCENES_PER_STORY
    anti_rep_context = brain.get_anti_repetition_prompt_context()
    char_dna = topic_info.get("personaje_dna", "")

    story = story_gen.generate_story(
        topic=topic,
        num_scenes=num_scenes,
        anti_repetition_context=anti_rep_context,
        character_dna=char_dna,
    )

    story_title = story.get("titulo", topic)
    scenes = story.get("escenas", [])
    master_style = story.get("estilo_maestro", "")
    for s in scenes:
        if "estilo_maestro" not in s and master_style:
            s["estilo_maestro"] = master_style
    print(f"   ✓ '{story_title}' ({len(scenes)} escenas)")
    if master_style:
        print(f"   🎨 [Estilo Maestro] {master_style[:65]}...")

    # --- Crear carpeta de salida única ---
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    prefix = "SHORT" if is_short else "LARGO"
    title_slug = slugify(story_title)
    folder_name = f"{today_str}_{prefix}_{title_slug}"

    output_folder = Path(config.OUTPUT_DIR) / folder_name
    counter = 1
    while output_folder.exists():
        output_folder = Path(config.OUTPUT_DIR) / f"{folder_name}_{counter:02d}"
        counter += 1

    output_folder.mkdir(parents=True, exist_ok=True)
    scenes_dir = output_folder / "scenes"
    audio_dir = output_folder / "audio"
    scenes_dir.mkdir(exist_ok=True)
    audio_dir.mkdir(exist_ok=True)

    story.setdefault("category", "ciencia")
    with open(output_folder / "story.json", "w", encoding="utf-8") as f:
        json.dump(story, f, ensure_ascii=False, indent=2)

    # --- Paso 2: Generar Metraje Híbrido (B-Roll Real + Ilustraciones HD) ---
    print("🎥 [2/7] Obteniendo metraje visual (Videos Reales HD + Ilustraciones)...")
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

    media_paths: List[str] = []
    total_scenes = len(scenes)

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
        media_paths.append(str(final_media))

    image_paths = media_paths

    thumbnail_path = output_folder / "thumbnail.png"
    thumbnail_b_path = output_folder / "thumbnail_B.png"
    raw_thumb_path = output_folder / "raw_thumb.png"
    first_desc = (scenes[0].get("descripcion_visual_a") or scenes[0].get("descripcion_visual", "")) if scenes else ""
    img_gen.generate_thumbnail(story_title, first_desc, str(raw_thumb_path))
    
    # Optimización de Miniaturas de Alto CTR A/B para YouTube Test & Compare
    try:
        from pipeline.thumbnail_designer import ThumbnailDesigner
        td = ThumbnailDesigner()
        td.create_high_ctr_thumbnail(str(raw_thumb_path), story_title, str(thumbnail_path), is_short=is_short)
        td.create_variant_b_thumbnail(str(raw_thumb_path), story_title, str(thumbnail_b_path), is_short=is_short)
        video_real_count = sum(1 for p in image_paths if str(p).lower().endswith((".mp4", ".mov", ".webm", ".mkv")))
        img_count = sum(1 for p in image_paths if str(p).lower().endswith((".png", ".jpg", ".jpeg")))
        print(f"   ✓ Metraje documental listo: {video_real_count} videos reales HD + {img_count} ilustraciones/fotos")
        print(f"   ✓ Miniaturas A/B de Alto CTR (Test & Compare)")
    except Exception as th_err:
        if raw_thumb_path.is_file():
            shutil.copy2(str(raw_thumb_path), str(thumbnail_path))
        video_real_count = sum(1 for p in image_paths if str(p).lower().endswith((".mp4", ".mov", ".webm", ".mkv")))
        img_count = sum(1 for p in image_paths if str(p).lower().endswith((".png", ".jpg", ".jpeg")))
        print(f"   ✓ Metraje documental listo: {video_real_count} videos reales HD + {img_count} ilustraciones/fotos")

    # --- Paso 3: Narración con Edge TTS ---
    print("🔊 [3/7] Generando narración de voz...")
    voice_gen = VoiceGenerator()
    audio_paths, word_boundaries = voice_gen.generate_narration(scenes, str(audio_dir))
    print(f"   ✓ {len(audio_paths)} archivos de audio narrados")

    # --- Paso 4: Subtítulos Sincronizados ---
    print("📄 [4/7] Generando subtítulos automáticos sincronizados...")
    sub_gen = SubtitleGenerator()
    srt_path = str(output_folder / "subtitles.srt")
    sub_gen.generate_srt(
        word_boundaries_per_scene=word_boundaries,
        scenes=scenes,
        output_path=srt_path,
        audio_paths=audio_paths
    )
    print("   ✓ Subtítulos SRT listos y calibrados")

    # --- Paso 5: Ensamblar Video ---
    print("🎬 [5/7] Renderizando video con animación, transiciones y SFX...")
    assembler = VideoAssembler()

    if is_short:
        assembler.video_width = config.SHORTS_WIDTH
        assembler.video_height = config.SHORTS_HEIGHT
        assembler.subtitle_font_size = config.SHORTS_SUBTITLE_FONT_SIZE

    sfx_cues = [s.get("sfx", "ninguno") for s in scenes]
    active_music = resolve_music(music_path, category=categoria_id, topic=topic, title=story_title)
    video_path = str(output_folder / "video.mp4")
    assembler.assemble_video(
        image_paths=image_paths,
        audio_paths=audio_paths,
        srt_path=srt_path,
        output_path=video_path,
        background_music_path=active_music,
        sfx_cues=sfx_cues,
        add_outro=not is_short,
        word_boundaries=word_boundaries,
    )
    print("   ✓ Video final renderizado")

    # --- Paso 6: Generar Metadatos SEO ---
    print("📊 [6/7] Generando metadatos SEO para YouTube...")
    seo_gen = SEOGenerator()
    metadata = seo_gen.generate_metadata(story)

    metadata_path = output_folder / "metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # --- Paso 7: Crear LISTO_PARA_SUBIR.txt ---
    print("📋 [7/7] Preparando tarjeta de subida rápida...")
    create_upload_ready_file(output_folder, metadata, story, topic_info, is_short)

    # --- Registrar en el Cerebro (Memoria Anti-Repetición) ---
    brain.record_story(
        story_data=story,
        metadata=metadata,
        categoria_id=categoria_id,
        protagonista=protagonista,
        is_short=is_short
    )

    # --- Copiar todo a la carpeta definitiva 'videos_para_subir' ---
    upload_dest = Path(config.VIDEOS_PARA_SUBIR) / folder_name
    upload_dest.mkdir(parents=True, exist_ok=True)
    for file_name in [
        "video.mp4",
        "thumbnail.png",
        "thumbnail_B.png",
        "subtitles.srt",
        "metadata.json",
        "SUBIR_A_YOUTUBE.txt",
        "LISTO_PARA_SUBIR.txt",
        "FICHA_TIKTOK.txt",
        "FICHA_INSTAGRAM_REELS.txt",
    ]:
        src = output_folder / file_name
        if src.exists():
            shutil.copy2(str(src), str(upload_dest / file_name))

    elapsed = time.time() - start_time
    print(f"\n✅ ¡{video_type} completado en {format_duration(elapsed)}!")
    print(f"   📂 Guardado en: {upload_dest}")

    return {
        "type": video_type,
        "title": story_title,
        "youtube_title": metadata.get("titulo_youtube", story_title),
        "folder": str(upload_dest),
        "time": elapsed,
        "protagonista": protagonista,
        "categoria": topic_info.get("categoria_nombre", "General"),
    }


def resolve_music(
    music_arg: Optional[str],
    category: Optional[str] = None,
    topic: Optional[str] = None,
    title: Optional[str] = None,
) -> Optional[str]:
    """Busca o selecciona música instrumental real disponible con el Agente Curador Musical."""
    try:
        from pipeline.music_manager import music_manager
        return music_manager.get_soundtrack(category=category, topic=topic, title=title, preferred_path=music_arg)
    except Exception as e:
        logger.warning("Error resolviendo música con MusicManager: %s", e)
        return None


def create_daily_master_summary(successful_videos: List[dict]) -> Path:
    """Crea una hoja de resumen diario de subidas en 'videos_para_subir'."""
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    summary_file = Path(config.VIDEOS_PARA_SUBIR) / f"RESUMEN_{today_str}.txt"

    lines = [
        "╔════════════════════════════════════════════════════════════════════════╗",
        f"║  📅 RESUMEN DIARIO DE VIDEOS GENERADOS — {today_str}            ║",
        f"║  Total de videos listos para subir: {len(successful_videos): <32}║",
        "╚════════════════════════════════════════════════════════════════════════╝",
        "",
        "Para subir cada video:",
        "1. Entra a la carpeta de cada video indicada abajo.",
        "2. Abre 'LISTO_PARA_SUBIR.txt'.",
        "3. Copia el Título, Descripción y Tags a YouTube Studio y sube 'video.mp4'.",
        "",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    ]

    for idx, v in enumerate(successful_videos, start=1):
        lines.extend([
            f"[{idx}] {v['type']}: {v['title']}",
            f"    📌 Título YouTube: {v['youtube_title']}",
            f"    🐾 Protagonista:   {v.get('protagonista', 'N/A')}",
            f"    📂 Categoría:      {v.get('categoria', 'General')}",
            f"    📁 Carpeta:        {v['folder']}",
            f"    ⏱️  Tiempo:         {format_duration(v.get('time', 0))}",
            "────────────────────────────────────────────────────────────────────────",
        ])

    with open(summary_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return summary_file


def run_daily_production(
    num_largos: int = 2,
    num_shorts: int = 2,
    music_arg: Optional[str] = None
) -> List[dict]:
    """
    Función orquestadora principal para la producción diaria de 4 videos.
    """
    config.ensure_dirs()
    total = num_largos + num_shorts

    print("\n" + "█" * 68)
    print("█                                                                  █")
    print("█   🎬  CURIOBOT — CURIOSIDADES, CIENCIA Y MISTERIOS VIRALES      █")
    print(f"█   📅  {datetime.datetime.now().strftime('%A %d de %B, %Y'): <55}█")
    print(f"█   🎥  {num_largos} videos largos + {num_shorts} Shorts = {total} videos para hoy       █")
    print("█                                                                  █")
    print("█" * 68 + "\n")

    results: List[dict] = []
    video_counter = 0

    # --- Generar Videos Largos ---
    for i in range(num_largos):
        video_counter += 1
        try:
            topic_info = brain.generate_unique_topic(is_short=False)
            vid_music = resolve_music(music_arg, category=topic_info.get("categoria_id"))
            res = generate_video(
                topic_info=topic_info,
                is_short=False,
                music_path=vid_music,
                video_number=video_counter,
                total_videos=total
            )
            results.append(res)
        except KeyboardInterrupt:
            print("\n⚠️ Producción interrumpida.")
            break
        except Exception as e:
            print(f"\n❌ Error generando video largo {i+1}: {e}")
            results.append({"type": "LARGO", "title": "ERROR", "error": str(e)})

    # --- Generar YouTube Shorts ---
    for i in range(num_shorts):
        video_counter += 1
        try:
            topic_info = brain.generate_unique_topic(is_short=True)
            vid_music = resolve_music(music_arg, category=topic_info.get("categoria_id"))
            res = generate_video(
                topic_info=topic_info,
                is_short=True,
                music_path=vid_music,
                video_number=video_counter,
                total_videos=total
            )
            results.append(res)
        except KeyboardInterrupt:
            print("\n⚠️ Producción interrumpida.")
            break
        except Exception as e:
            print(f"\n❌ Error generando Short {i+1}: {e}")
            results.append({"type": "SHORT", "title": "ERROR", "error": str(e)})

    # --- Resumen Final ---
    successful = [r for r in results if "error" not in r]
    failed = [r for r in results if "error" in r]

    if successful:
        summary_path = create_daily_master_summary(successful)

    print("\n\n" + "█" * 68)
    print("█          📊  RESUMEN DE PRODUCCIÓN DIARIA COMPLETADA           █")
    print("█" * 68)
    print(f"\n  ✅ Videos generados: {len(successful)} de {total}")
    if failed:
        print(f"  ❌ Videos fallidos:  {len(failed)}")

    for r in successful:
        print(f"\n  {'📱' if r['type'] == 'SHORT' else '🖥️'}  [{r['type']}] {r['title']}")
        print(f"     📁 {r['folder']}")
        print(f"     ⏱️  {format_duration(r['time'])}")

    total_time = sum(r.get("time", 0) for r in successful)
    print(f"\n  ⏱️  Tiempo total invertido: {format_duration(total_time)}")
    print(f"\n  📤 Carpeta de subida:")
    print(f"     {config.VIDEOS_PARA_SUBIR}")
    print(f"\n  📋 Abre 'LISTO_PARA_SUBIR.txt' en cada carpeta para copiar")
    print("     el título, descripción y etiquetas directo a YouTube.")
    print("\n" + "█" * 68 + "\n")

    return results


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="CurioBot - Producción Diaria de Documentales y Misterios Virales"
    )
    parser.add_argument("--music", type=str, default=None, help="Ruta a música de fondo MP3")
    parser.add_argument("--solo-largos", action="store_true", help="Generar solo videos largos")
    parser.add_argument("--solo-shorts", action="store_true", help="Generar solo Shorts")
    parser.add_argument("--largos", type=int, default=2, help="Cantidad de videos largos (default: 2)")
    parser.add_argument("--shorts", type=int, default=2, help="Cantidad de Shorts (default: 2)")

    args = parser.parse_args()

    num_largos = 0 if args.solo_shorts else args.largos
    num_shorts = 0 if args.solo_largos else args.shorts

    run_daily_production(
        num_largos=num_largos,
        num_shorts=num_shorts,
        music_arg=args.music
    )


if __name__ == "__main__":
    main()
