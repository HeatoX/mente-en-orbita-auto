"""
Ensamblador de Short Motivacional Estilo TitanMotivation.
Fórmula:
- Disciplina Militar Brutal / Tough Love / Goggins.
- Silueta solitaria en nieve y flexiones bajo lluvia.
- Tonalidad azul fría, alto contraste y viñeta oscura.
- Subtítulos centrados en blanco puro con minúsculas y punto.
- Marca de agua inferior 'T I T Á N' espaciada.
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

def assemble_titan():
    base_dir = Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\output\2026-10-18_SHORT_motivacion_titan_disciplina_militar")
    scenes_dir = base_dir / "scenes"
    audio_file = base_dir / "audio" / "voice_titan.mp3"
    ass_file = base_dir / "subtitles_titan.ass"
    out_video = base_dir / "video.mp4"

    # 1. Crear subtítulos ASS con estilo exacto de TitanMotivation
    ass_content = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TitanCenter,Montserrat,54,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2.5,1.5,5,60,60,0,1
Style: TitanWatermark,Cinzel,42,&H80FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,6,0,1,1.5,0.5,2,40,40,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:29.60,TitanWatermark,,0,0,0,,T I T Á N
Dialogue: 1,0:00:00.00,0:00:02.40,TitanCenter,,0,0,0,,¿eso es lo que no entiendes de la vida,
Dialogue: 1,0:00:02.40,0:00:04.60,TitanCenter,,0,0,0,,huevón de mierda.
Dialogue: 1,0:00:04.60,0:00:06.80,TitanCenter,,0,0,0,,¿tus papitos no te dieron
Dialogue: 1,0:00:06.80,0:00:09.20,TitanCenter,,0,0,0,,la suficiente atención cuando eras niño?
Dialogue: 1,0:00:09.20,0:00:11.80,TitanCenter,,0,0,0,,lo que estoy entendiendo
Dialogue: 1,0:00:11.80,0:00:14.40,TitanCenter,,0,0,0,,es que no puedes hacer una sola maldita...
Dialogue: 1,0:00:14.40,0:00:15.60,TitanCenter,,0,0,0,,¡muévete!
Dialogue: 1,0:00:15.60,0:00:17.20,TitanCenter,,0,0,0,,¡muévete!
Dialogue: 1,0:00:17.20,0:00:19.40,TitanCenter,,0,0,0,,¿te viniste al mundo en una bolsa de basura,
Dialogue: 1,0:00:19.40,0:00:21.80,TitanCenter,,0,0,0,,recluta de mierda?
Dialogue: 1,0:00:21.80,0:00:23.80,TitanCenter,,0,0,0,,¡no digas que ya te rendiste!
Dialogue: 1,0:00:23.80,0:00:25.40,TitanCenter,,0,0,0,,¡no te creo!
Dialogue: 1,0:00:25.40,0:00:27.40,TitanCenter,,0,0,0,,yo te voy a motivar, recluta.
Dialogue: 1,0:00:27.40,0:00:28.40,TitanCenter,,0,0,0,,¡muévete!
Dialogue: 1,0:00:28.40,0:00:29.60,TitanCenter,,0,0,0,,¡vamos!
"""
    with open(ass_file, "w", encoding="utf-8") as f:
        f.write(ass_content.strip())
    print("[OK] Subtitulos ASS estilo Titan generados")

    # 2. Recortar y preparar los 4 clips con duraciones exactas
    clips_info = [
        (scenes_dir / "scene_01.mp4", 7.5),
        (scenes_dir / "scene_02.mp4", 7.5),
        (scenes_dir / "scene_03.mp4", 7.0),
        (scenes_dir / "scene_04.mp4", 7.62),
    ]

    trimmed_clips = []
    for idx, (c_path, dur) in enumerate(clips_info, 1):
        t_out = scenes_dir / f"trim_{idx:02d}.mp4"
        # Escalar a 1080x1920, centrar y recortar
        vf = (
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,"
            f"eq=contrast=1.18:brightness=-0.04:saturation=0.85,"
            f"colorchannelmixer=.85:.1:.05:0:.1:.95:.05:0:.05:.1:1.15:0,"
            f"vignette=angle=PI/4,"
            f"fps=30"
        )
        cmd = [
            "ffmpeg", "-y", "-ss", "0.5", "-i", str(c_path),
            "-t", str(dur),
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            str(t_out)
        ]
        print(f"Procesando clip {idx}/4 ({dur}s)...")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        trimmed_clips.append(t_out)

    # 3. Concatenar clips
    concat_txt = base_dir / "concat_list.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for tc in trimmed_clips:
            f.write(f"file '{tc.resolve().as_posix()}'\n")

    raw_concat = base_dir / "raw_concat.mp4"
    cmd_concat = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        str(raw_concat)
    ]
    print("Concatenando clips...")
    subprocess.run(cmd_concat, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 4. Mezclar con audio y quemar subtítulos ASS
    ass_path_escaped = str(ass_file.resolve()).replace("\\", "/").replace(":", "\\:")
    vf_sub = f"ass='{ass_path_escaped}'"

    cmd_final = [
        "ffmpeg", "-y",
        "-i", str(raw_concat),
        "-i", str(audio_file),
        "-vf", vf_sub,
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_video)
    ]
    print("Renderizando video final Titan con audio militar y subtitulos...")
    subprocess.run(cmd_final, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("[OK] Video final completado:", out_video)

    # 5. Desplegar a ambas carpetas
    dest_dirs = [
        Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\videos_para_subir\2026-10-18_SHORT_motivacion_titan_disciplina_militar"),
        Path(r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\videos_para_subir\2026-10-18_SHORT_motivacion_titan_disciplina_militar"),
    ]
    for d in dest_dirs:
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_video, d / "video.mp4")
        shutil.copy2(ass_file, d / "subtitles.ass")
        print(f"[EXITO] Desplegado en {d / 'video.mp4'}!")

if __name__ == "__main__":
    assemble_titan()
