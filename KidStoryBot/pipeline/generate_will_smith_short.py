"""
Script de Producción: Short Motivacional Estilo Will Smith / Hábitos Millonarios.
Resiliencia, superación real, planos cinematográficos humanos, piano emotivo y subtítulos limpios.
"""

import sys
import os
import json
import shutil
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from pipeline.motivational_swarm import MotivationalVideoHunterAgent
from pipeline.voice_generator import VoiceGenerator
from pipeline.subtitle_generator import SubtitleGenerator
from pipeline.video_assembler import VideoAssembler

def produce_short():
    output_dir = Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\output\2026-10-18_SHORT_motivacion_no-me-rendire-hasta-encontrarlo")
    output_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir = output_dir / "scenes"
    audio_dir = output_dir / "audio"
    scenes_dir.mkdir(exist_ok=True)
    audio_dir.mkdir(exist_ok=True)

    story = {
        "titulo": "No Me Rendiré Hasta Encontrarlo",
        "categoria": "historias_resiliencia",
        "category": "motivacion",
        "escenas": [
            {
                "numero": 1,
                "narracion": "Puedo no ser el más inteligente de la sala... Puedo no tener hoy el dinero, ni los contactos, ni la respuesta a todos mis problemas.",
                "query": "tired man walking alone city night rain dark",
                "sfx": "sub_bass_impact"
            },
            {
                "numero": 2,
                "narracion": "Pero hay algo en lo que nadie jamás me va a ganar: en el compromiso absoluto de no detenerme hasta encontrar una salida.",
                "query": "boxer training gym sweat shadow cinematic dark",
                "sfx": "trueno_lejano"
            },
            {
                "numero": 3,
                "narracion": "El mundo está lleno de personas que se rinden a la primera caída. Yo soy de los que siguen buscando... hasta que lo logran.",
                "query": "man standing rain confident looking up city lights",
                "sfx": "ninguno"
            }
        ]
    }

    with open(output_dir / "story.json", "w", encoding="utf-8") as f:
        json.dump(story, f, ensure_ascii=False, indent=2)

    print("🎙️ [1/4] Sintetizando voz profunda de resiliencia con Edge TTS (Jorge MX)...", flush=True)
    voice_gen = VoiceGenerator(voice="es-MX-JorgeNeural", rate="+0%")
    audio_paths, word_boundaries = voice_gen.generate_narration(story["escenas"], str(audio_dir))
    print(f"   ✓ {len(audio_paths)} audios generados", flush=True)

    print("🎬 [2/4] Buscando metraje de video real HD de personas reales en Pexels...", flush=True)
    hunter = MotivationalVideoHunterAgent()
    hunter.reset_session()
    media_paths = []

    for idx, sc in enumerate(story["escenas"], 1):
        target_a = scenes_dir / f"scene_{idx:02d}_a.mp4"
        target_b = scenes_dir / f"scene_{idx:02d}_b.mp4"
        if target_a.exists() and target_b.exists():
            media_paths.append((str(target_a), str(target_b)))
            print(f"   ✓ Escena {idx} metraje existente en disco", flush=True)
            continue

        q = sc["query"]
        print(f"   Buscando escena {idx}: {q}...", flush=True)
        res = hunter.fetch_scene_footage(q, idx, scenes_dir, is_short=True)
        if not res:
            fallbacks = [
                "man serious face determined dark",
                "man looking out window night city thinking",
                "man walking street night dramatic"
            ]
            res = hunter.fetch_scene_footage(fallbacks[idx - 1], idx, scenes_dir, is_short=True)
        
        if res:
            media_paths.append(res)
            print(f"   ✓ Escena {idx} metraje obtenido: {res}", flush=True)
        else:
            print(f"   ⚠️ Escena {idx} sin metraje", flush=True)

    print("📄 [3/4] Generando subtítulos sincronizados estilo Hábitos Millonarios...", flush=True)
    sub_gen = SubtitleGenerator()
    srt_path = str(output_dir / "subtitles.srt")
    sub_gen.generate_srt(
        word_boundaries_per_scene=word_boundaries,
        scenes=story["escenas"],
        output_path=srt_path,
        audio_paths=audio_paths,
    )
    print("   ✓ Subtítulos SRT listos", flush=True)

    print("🎥 [4/4] Ensamblando video con banda sonora de piano emotivo y violines...", flush=True)
    music_path = r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\assets\music\motivacion\motivacion_01_piano_violin_emotional.mp3"
    video_path = str(output_dir / "video.mp4")

    assembler = VideoAssembler(music_volume=0.28)
    assembler.video_width = config.SHORTS_WIDTH
    assembler.video_height = config.SHORTS_HEIGHT
    assembler.subtitle_font_size = getattr(config, "SHORTS_SUBTITLE_FONT_SIZE", 48)

    sfx_cues = [s.get("sfx", "ninguno") for s in story["escenas"]]
    assembler.assemble_video(
        image_paths=media_paths,
        audio_paths=audio_paths,
        srt_path=srt_path,
        output_path=video_path,
        background_music_path=music_path,
        sfx_cues=sfx_cues,
        add_outro=False,
        word_boundaries=word_boundaries,
    )
    print("   ✓ Video ensamblado!", flush=True)

    dest_dirs = [
        Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\videos_para_subir\2026-10-18_SHORT_motivacion_no-me-rendire-hasta-encontrarlo"),
        Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\videos_para_subir\2026-10-18_SHORT_motivacion_no-me-rendire-hasta-encontrarlo"),
    ]
    for d in dest_dirs:
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(video_path, d / "video.mp4")
        shutil.copy2(output_dir / "story.json", d / "story.json")
        if (output_dir / "subtitles.srt").exists():
            shutil.copy2(output_dir / "subtitles.srt", d / "subtitles.srt")
        print(f"🚀 ¡Video desplegado en {d / 'video.mp4'}!", flush=True)

if __name__ == "__main__":
    produce_short()
