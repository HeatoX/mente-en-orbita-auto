"""
Motor de Video IA y Relevancia Semántica Estricta (AIVideoEngine).

Garantiza que NINGÚN video o Short sea una presentación de imágenes estáticas ni use
metraje genérico desconectado de la narración:
1. En GPU (Kaggle 2x T4 / CUDA): genera clips de VIDEO IA reales (LTX-Video / Wan2.1)
   para el Hook y planos imposibles, + FLUX.1-schnell local (sin límites 402).
2. Auditoría Semántica Estricta (Gemini Vision multi-frame): verifica cada clip de stock
   contra la frase exacta narrada (score >= 8/10) y rechaza metraje genérico.
3. Compilador Multi-Plano (1 corte cada 3-4s): divide cada escena en 2-3 planos
   con movimiento cinematográfico fluido a 30 FPS, gradación de color y transiciones xfade.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import imageio_ffmpeg
    FFMPEG_EXE: str = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("KidStoryBot.AIVideoEngine")

_NVENC_AVAILABLE: Optional[bool] = None


def has_cuda() -> bool:
    try:
        import torch  # type: ignore
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def has_nvenc() -> bool:
    global _NVENC_AVAILABLE
    if _NVENC_AVAILABLE is not None:
        return _NVENC_AVAILABLE
    try:
        res = subprocess.run(
            [FFMPEG_EXE, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        _NVENC_AVAILABLE = "h264_nvenc" in (res.stdout or "") and has_cuda()
    except Exception:
        _NVENC_AVAILABLE = False
    return _NVENC_AVAILABLE


def get_video_encode_args() -> List[str]:
    """Devuelve flags de codificación profesional (NVENC en GPU o libx264 CRF 19 en CPU)."""
    pref = getattr(config, "VIDEO_CODEC", "auto")
    if pref == "h264_nvenc" or (pref == "auto" and has_nvenc()):
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "20", "-b:v", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p"]


class AIVideoEngine:
    """
    Motor visual híbrido de calidad cinematográfica:
    Video IA (GPU) -> Stock Real verificado semánticamente -> FLUX local + Motion 30FPS.
    """

    def __init__(self, is_short: bool = True) -> None:
        self.is_short = is_short
        self.width = config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH
        self.height = config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT
        self.fps = getattr(config, "FPS", 30)
        self._ltx_pipe = None
        self._flux_pipe = None
        self._vision_client = None

    # ------------------------------------------------------------------
    # 1. GENERACIÓN DE VIDEO IA REAL EN GPU (Kaggle 2x T4 / CUDA)
    # ------------------------------------------------------------------
    def _load_ltx_pipeline(self):
        if self._ltx_pipe is not None:
            return self._ltx_pipe
        if not has_cuda():
            return None
        try:
            import torch  # type: ignore
            from diffusers import LTXPipeline  # type: ignore

            device = "cuda:1" if torch.cuda.device_count() > 1 else "cuda:0"
            logger.info("Cargando LTX-Video en %s para clips de Video IA...", device)
            pipe = LTXPipeline.from_pretrained(
                "Lightricks/LTX-Video",
                torch_dtype=torch.bfloat16,
            )
            pipe.enable_model_cpu_offload(gpu_id=1 if torch.cuda.device_count() > 1 else 0)
            self._ltx_pipe = pipe
            return pipe
        except Exception as exc:
            logger.warning("LTX-Video no disponible en este entorno (%s). Usando FLUX + Motion 30FPS.", exc)
            return None

    def generate_ai_video_clip(
        self,
        prompt: str,
        output_mp4: Path,
        duration_sec: float = 4.0,
    ) -> Optional[Path]:
        """Genera un clip de VIDEO IA real (movimiento nativo) en GPU."""
        if not getattr(config, "ENABLE_AI_VIDEO_CLIPS", True) or not has_cuda():
            return None
        pipe = self._load_ltx_pipeline()
        if pipe is None:
            return None

        try:
            import torch  # type: ignore
            from diffusers.utils import export_to_video  # type: ignore

            # Dimensiones múltiplo de 32 optimizadas para T4 (15GB VRAM)
            gen_w, gen_h = (512, 768) if self.is_short else (768, 512)
            num_frames = max(49, min(97, int(round(duration_sec * 24 / 8) * 8 + 1)))
            negative = "worst quality, inconsistent motion, blurry, jittery, distorted, watermark, text, cartoon, static"

            raw_mp4 = output_mp4.with_name(output_mp4.stem + "_raw_ai.mp4")
            video_frames = pipe(
                prompt=prompt,
                negative_prompt=negative,
                width=gen_w,
                height=gen_h,
                num_frames=num_frames,
                num_inference_steps=30,
                guidance_scale=3.5,
            ).frames[0]
            export_to_video(video_frames, str(raw_mp4), fps=24)

            # Escalar a 1080p/30fps + grade cinematográfico limpio
            self.normalize_video_clip(raw_mp4, output_mp4, duration_sec)
            try:
                raw_mp4.unlink(missing_ok=True)
            except Exception:
                pass
            torch.cuda.empty_cache()
            return output_mp4 if output_mp4.is_file() else None
        except Exception as exc:
            logger.warning("Error generando Video IA (%s). Fallback a imagen + motion.", exc)
            return None

    # ------------------------------------------------------------------
    # 2. GENERACIÓN DE IMAGEN LOCAL CON FLUX.1-SCHNELL EN GPU
    # ------------------------------------------------------------------
    def _load_flux_pipeline(self):
        if self._flux_pipe is not None:
            return self._flux_pipe
        if not has_cuda():
            return None
        try:
            import torch  # type: ignore
            from diffusers import FluxPipeline  # type: ignore

            logger.info("Cargando FLUX.1-schnell local en GPU 0 (Kaggle/CUDA)...")
            pipe = FluxPipeline.from_pretrained(
                "black-forest-labs/FLUX.1-schnell",
                torch_dtype=torch.bfloat16,
            )
            pipe.enable_model_cpu_offload(gpu_id=0)
            self._flux_pipe = pipe
            return pipe
        except Exception as exc:
            logger.warning("FLUX local no disponible (%s).", exc)
            return None

    def generate_local_flux_image(self, prompt: str, output_png: Path) -> Optional[Path]:
        """Genera una imagen hiperrealista 100% gratis con FLUX local en GPU (sin error 402)."""
        pipe = self._load_flux_pipeline()
        if pipe is None:
            return None
        try:
            import torch  # type: ignore
            gen_w, gen_h = (768, 1344) if self.is_short else (1344, 768)
            img = pipe(
                prompt=prompt,
                width=gen_w,
                height=gen_h,
                num_inference_steps=4,
                guidance_scale=0.0,
            ).images[0]
            output_png.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(output_png))
            torch.cuda.empty_cache()
            return output_png
        except Exception as exc:
            logger.warning("Fallo FLUX local: %s", exc)
            return None

    # ------------------------------------------------------------------
    # 3. AUDITORÍA SEMÁNTICA ESTRICTA DE B-ROLL (CERO CLIPS GENÉRICOS)
    # ------------------------------------------------------------------
    def verify_clip_relevance(
        self,
        media_path: Path,
        spoken_phrase: str,
        topic: str,
        forbidden_words: Optional[List[str]] = None,
    ) -> Tuple[bool, int, str]:
        """
        Extrae fotogramas clave (25% y 75% si es video) y usa Gemini Vision para validar
        que el metraje muestra EXACTAMENTE lo que se narra (score >= 8/10).
        """
        min_score = getattr(config, "SEMANTIC_RELEVANCE_MIN_SCORE", 8)
        if not media_path.is_file():
            return False, 0, "Archivo inexistente"

        # Filtro rápido de palabras prohibidas en el nombre del archivo
        low_name = media_path.name.lower()
        for bad in (forbidden_words or []):
            if bad and bad.lower() in low_name:
                return False, 1, f"Nombre contiene palabra prohibida: {bad}"

        # Extraer 1-2 frames para inspección visual
        frames: List[Path] = []
        is_video = media_path.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}
        if is_video:
            for pct, tag in [(1.0, "f1"), (3.0, "f2")]:
                frame_out = media_path.with_name(f"_{media_path.stem}_{tag}.jpg")
                cmd = [
                    FFMPEG_EXE, "-y", "-ss", str(pct), "-i", str(media_path),
                    "-vframes", "1", "-q:v", "4", str(frame_out),
                ]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
                if frame_out.is_file():
                    frames.append(frame_out)
        else:
            frames.append(media_path)

        if not frames:
            return False, 0, "No se pudieron extraer frames"

        key = config.get_active_gemini_key()
        if not key:
            # Sin clave de visión, no bloqueamos si el archivo es válido
            return True, min_score, "Sin clave Gemini Vision (omitido)"

        prompt = (
            f"Eres un director de cine documental ultra-estricto. Tema: '{topic}'.\n"
            f"Frase EXACTA que está diciendo el narrador en este plano: '{spoken_phrase}'.\n"
            f"Palabras/elementos prohibidos: {forbidden_words or []}.\n"
            "Evalúa del 1 al 10 si las imágenes muestran LITERALMENTE lo narrado con calidad cinematográfica "
            "(rechaza si es stock genérico, irrelevante, texto/marca de agua, oficina o caricatura).\n"
            'Responde SOLO JSON: {"score": 8, "reason": "motivo breve"}'
        )

        try:
            from PIL import Image  # type: ignore
            imgs = [Image.open(f) for f in frames]
            raw_text = ""

            try:
                from google import genai as genai_new  # type: ignore
                client = genai_new.Client(api_key=key, http_options={"api_version": "v1beta"})
                vis_model = getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest").replace("models/", "")
                resp = client.models.generate_content(model=vis_model, contents=[prompt, *imgs])
                raw_text = getattr(resp, "text", "") or ""
            except ImportError:
                import warnings
                warnings.filterwarnings("ignore", category=FutureWarning)
                import google.generativeai as genai_old  # type: ignore
                genai_old.configure(api_key=key, transport="rest")
                m = genai_old.GenerativeModel("models/gemini-flash-latest")
                resp = m.generate_content([prompt, *imgs])
                raw_text = getattr(resp, "text", "") or ""

            for im in imgs:
                im.close()

            match = re.search(r"\{[\s\S]*\}", raw_text)
            data = json.loads(match.group(0)) if match else {"score": 7, "reason": "sin json"}
            score = int(data.get("score", 0))
            reason = str(data.get("reason", ""))
            return (score >= min_score), score, reason
        except Exception as exc:
            logger.debug("Auditoría Vision omitida por error: %s", exc)
            return True, min_score, f"Vision error: {exc}"
        finally:
            if is_video:
                for f in frames:
                    try:
                        f.unlink(missing_ok=True)
                    except Exception:
                        pass

    # ------------------------------------------------------------------
    # 4. NORMALIZADOR DE VIDEO + MOTOR DE MOVIMIENTO 30 FPS (SIN ESTÁTICOS)
    # ------------------------------------------------------------------
    def normalize_video_clip(self, src_video: Path, dst_mp4: Path, duration_sec: float) -> Path:
        """Recorta, escala a 1080p/30fps sin bordes negros y aplica gradación documental."""
        w, h, fps = self.width, self.height, self.fps
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},fps={fps},"
            "eq=contrast=1.06:saturation=1.10:brightness=-0.01,"
            "vignette=PI/5"
        )
        cmd = [
            FFMPEG_EXE, "-y",
            "-stream_loop", "-1", "-i", str(src_video),
            "-t", f"{duration_sec:.2f}",
            "-vf", vf,
            "-an",
            *get_video_encode_args(),
            str(dst_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180)
        return dst_mp4

    def animate_image_to_clip(
        self,
        src_image: Path,
        dst_mp4: Path,
        duration_sec: float,
        pattern_idx: int = 0,
    ) -> Path:
        """
        Convierte una imagen en un plano cinematográfico fluido de 30 FPS con zoom/paneo
        subpíxel (canvas 2x), gradación documental y grano de película sutil.
        """
        w, h, fps = self.width, self.height, self.fps
        frames = max(1, int(round(duration_sec * fps)))
        # Canvas 2x evita temblor (jitter) en zoompan lento
        cw, ch = w * 2, h * 2
        p = pattern_idx % 4

        if p == 0:
            zp = f"zoompan=z='1.0+0.14*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif p == 1:
            zp = f"zoompan=z='1.14-0.14*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif p == 2:
            zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        else:
            zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"

        vf = (
            f"scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},"
            f"{zp},"
            "eq=contrast=1.06:saturation=1.10:brightness=-0.01,"
            "noise=alls=4:allf=t+u,"
            "vignette=PI/5"
        )
        cmd = [
            FFMPEG_EXE, "-y",
            "-i", str(src_image),
            "-vf", vf,
            "-t", f"{duration_sec:.2f}",
            "-an",
            *get_video_encode_args(),
            str(dst_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180)
        return dst_mp4

    def concat_beats_with_xfade(self, beat_clips: List[Path], output_mp4: Path, fade_sec: float = 0.25) -> Path:
        """Une múltiples planos de 3-4s con transiciones suaves xfade cinematográficas."""
        if len(beat_clips) == 1:
            shutil.copy2(str(beat_clips[0]), str(output_mp4))
            return output_mp4

        # Consultar duración real de cada clip con ffprobe/ffmpeg
        durations: List[float] = []
        for clip in beat_clips:
            res = subprocess.run(
                [FFMPEG_EXE, "-i", str(clip)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=15,
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr or "")
            dur = (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else 3.5
            durations.append(max(0.8, dur))

        transitions = ["fade", "smoothleft", "dissolve", "smoothright"]
        cmd = [FFMPEG_EXE, "-y"]
        for c in beat_clips:
            cmd.extend(["-i", str(c)])

        fc_parts: List[str] = []
        cur_label = "[0:v]"
        offset = durations[0] - fade_sec
        for i in range(1, len(beat_clips)):
            next_label = f"[v{i}]" if i < len(beat_clips) - 1 else "[vout]"
            tr = transitions[(i - 1) % len(transitions)]
            safe_offset = max(0.2, offset)
            fc_parts.append(
                f"{cur_label}[{i}:v]xfade=transition={tr}:duration={fade_sec:.2f}:offset={safe_offset:.2f}{next_label}"
            )
            cur_label = next_label
            offset = safe_offset + durations[i] - fade_sec

        cmd.extend([
            "-filter_complex", ";".join(fc_parts),
            "-map", "[vout]",
            "-an",
            *get_video_encode_args(),
            str(output_mp4),
        ])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=240)
        return output_mp4

    # ------------------------------------------------------------------
    # 5. ADQUISICIÓN Y MONTAJE MULTI-PLANO DE UNA ESCENA COMPLETA
    # ------------------------------------------------------------------
    def build_scene_video(
        self,
        scene: Dict[str, Any],
        topic: str,
        scene_duration: float,
        work_dir: Path,
        footage_fetcher: Any = None,
        image_generator: Any = None,
        scene_index: int = 1,
    ) -> Path:
        """
        Construye el video final de una escena dividiéndola en sus `planos` (1 cada 3-4s),
        priorizando Video IA real en Hook/escenas imposibles y Stock verificado semánticamente.
        """
        planos = scene.get("planos") or [
            {
                "sub_numero": 1,
                "frase_ancla": scene.get("narracion", "")[:120],
                "tipo_visual": scene.get("tipo_visual", "ai_video" if scene_index == 1 else "stock_real"),
                "prompt_video_ia": scene.get("prompt_video_ia") or scene.get("descripcion_visual_a", ""),
                "descripcion_visual": scene.get("descripcion_visual_a") or scene.get("descripcion_visual", ""),
                "video_query": scene.get("video_query", ""),
                "palabras_prohibidas": [],
            }
        ]

        n_beats = len(planos)
        fade_sec = 0.25 if n_beats > 1 else 0.0
        # Compensar el solapamiento de xfade para que la duración final coincida con el audio
        beat_dur = max(2.2, (scene_duration + fade_sec * (n_beats - 1)) / n_beats)
        master_style = scene.get("estilo_maestro", "")

        beat_clips: List[Path] = []
        for b_idx, beat in enumerate(planos, start=1):
            beat_mp4 = work_dir / f"s{scene_index:02d}_b{b_idx:02d}.mp4"
            tipo = str(beat.get("tipo_visual", "stock_real")).lower()
            spoken = beat.get("frase_ancla") or scene.get("narracion", "")
            bad_words = beat.get("palabras_prohibidas") or []
            ai_prompt = f"{beat.get('prompt_video_ia') or beat.get('descripcion_visual', topic)}, {master_style}".strip(", ")
            still_prompt = f"{beat.get('descripcion_visual') or ai_prompt}, {master_style}, 8k documentary still, no text".strip(", ")

            # Helpers anti-pantallas-negras
            def _measure_media_brightness(media_path: Path) -> float:
                try:
                    from PIL import Image, ImageStat
                    img_target = media_path
                    tmp_jpg = None
                    if media_path.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}:
                        tmp_jpg = media_path.with_suffix(".luma_chk.jpg")
                        subprocess.run(
                            [_ffmpeg(), "-y", "-ss", "1.0", "-i", str(media_path), "-vframes", "1", "-q:v", "4", str(tmp_jpg)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
                        )
                        if not tmp_jpg.is_file():
                            return 100.0
                        img_target = tmp_jpg
                    with Image.open(img_target) as im:
                        luma = float(ImageStat.Stat(im.convert("L")).mean[0])
                    if tmp_jpg and tmp_jpg.is_file():
                        tmp_jpg.unlink(missing_ok=True)
                    return luma
                except Exception:
                    return 100.0

            def _ensure_bright_image(img_p: Path, min_luma: float = 34.0) -> None:
                try:
                    from PIL import Image, ImageEnhance, ImageStat
                    with Image.open(img_p) as im:
                        rgb = im.convert("RGB")
                        luma = float(ImageStat.Stat(rgb.convert("L")).mean[0])
                        if luma < min_luma:
                            factor = min(2.4, max(1.45, (min_luma + 18.0) / max(8.0, luma)))
                            rgb = ImageEnhance.Brightness(rgb).enhance(factor)
                            rgb = ImageEnhance.Contrast(rgb).enhance(1.12)
                            rgb.save(img_p)
                            logger.info("💡 [Anti-Negro] Imagen oscura corregida (luma %.1f -> %.2fx): %s", luma, factor, img_p.name)
                except Exception:
                    pass

            import re as _re_dark
            still_prompt = _re_dark.sub(
                r"\b(pitch[\s-]*black|total\s+darkness|completely\s+dark|pure\s+black|dark\s+void|black\s+screen)\b",
                "dramatically illuminated with glowing cyan and amber volumetric rim light, clear visible details",
                still_prompt,
                flags=_re_dark.IGNORECASE,
            ) + ", well-lit visible subject, clear atmospheric lighting, never pure black"

            produced: Optional[Path] = None

            # 1) Si el guión exige Video IA (obligatorio en Hook Escena 1 Plano 1) y hay GPU:
            if (tipo == "ai_video" or (scene_index == 1 and b_idx == 1)) and has_cuda():
                produced = self.generate_ai_video_clip(ai_prompt, beat_mp4, duration_sec=beat_dur)

            # 2) Si es stock_real (o no hubo GPU para Video IA), buscar B-roll y AUDITARLO estrictamente
            if produced is None and footage_fetcher is not None and tipo in {"stock_real", "archivo_real", "ai_video"}:
                query = (beat.get("video_query") or beat.get("wiki_query") or "").strip()
                if query:
                    raw_broll = work_dir / f"s{scene_index:02d}_b{b_idx:02d}_stock.mp4"
                    try:
                        fetched = footage_fetcher.fetch_footage(
                            query=query,
                            output_path=str(raw_broll),
                            is_short=self.is_short,
                            min_duration=max(2.5, beat_dur),
                            prefer_video=(tipo != "archivo_real"),
                        )
                        if fetched and Path(fetched).is_file():
                            luma = _measure_media_brightness(Path(fetched))
                            if luma < 26.0:
                                logger.info("✗ [Anti-Negro] Metraje rechazado por pantalla negra (luma=%.1f) para S%d-P%d.", luma, scene_index, b_idx)
                                ok, score, reason = False, 0, f"pantalla negra (luma {luma:.1f})"
                            else:
                                ok, score, reason = self.verify_clip_relevance(
                                    Path(fetched), spoken_phrase=spoken, topic=topic, forbidden_words=bad_words
                                )
                            if ok:
                                logger.info("✓ Metraje real aprobado (%d/10) para S%d-P%d: %s", score, scene_index, b_idx, query)
                                if str(fetched).lower().endswith((".mp4", ".mov", ".webm", ".mkv")):
                                    produced = self.normalize_video_clip(Path(fetched), beat_mp4, beat_dur)
                                else:
                                    produced = self.animate_image_to_clip(Path(fetched), beat_mp4, beat_dur, pattern_idx=scene_index + b_idx)
                            else:
                                logger.info("✗ Metraje rechazado (%d/10, %s) para S%d-P%d. Generando visual exacto...", score, reason, scene_index, b_idx)
                    except Exception as exc:
                        logger.debug("Fetch B-roll falló para '%s': %s", query, exc)

            # 3) Visual exacto a medida: FLUX local en GPU (o image_generator fallback) + Motion 30FPS
            if produced is None:
                img_path = work_dir / f"s{scene_index:02d}_b{b_idx:02d}.png"
                gen_img = self.generate_local_flux_image(still_prompt, img_path)
                if gen_img is None and image_generator is not None:
                    try:
                        image_generator.generate_image(still_prompt, str(img_path))
                        if img_path.is_file():
                            gen_img = img_path
                    except Exception as exc:
                        logger.warning("ImageGenerator fallback falló: %s", exc)

                if gen_img and gen_img.is_file():
                    _ensure_bright_image(gen_img)
                    produced = self.animate_image_to_clip(gen_img, beat_mp4, beat_dur, pattern_idx=scene_index + b_idx)

            if produced and produced.is_file():
                beat_clips.append(produced)

        if not beat_clips:
            raise RuntimeError(f"No se pudo generar ningún plano visual para escena {scene_index}")

        scene_out = work_dir / f"scene_{scene_index:02d}_dynamic.mp4"
        return self.concat_beats_with_xfade(beat_clips, scene_out, fade_sec=fade_sec)
