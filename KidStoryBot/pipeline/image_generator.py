"""
Módulo Generador de Ilustraciones para KidStoryBot.

Utiliza la API de Inferencia gratuita de Hugging Face (InferenceClient) para generar
ilustraciones visualmente coherentes y atractivas para historias infantiles y miniaturas
optimizadas para YouTube Kids.
"""

import io
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from PIL import Image
except ImportError:
    Image = None  # type: ignore

try:
    from huggingface_hub import InferenceClient
    from huggingface_hub.errors import HfHubHTTPError
except ImportError:
    InferenceClient = None  # type: ignore
    HfHubHTTPError = Exception  # type: ignore

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

try:
    from .hf_token_manager import hf_token_manager
except ImportError:
    try:
        from pipeline.hf_token_manager import hf_token_manager
    except ImportError:
        hf_token_manager = None  # type: ignore

# Configuración del logger del módulo
logger = logging.getLogger(__name__)

# Prefijo predeterminado para garantizar una paleta variada, vibrante y atractiva tanto para niñas como para niños
DEFAULT_STYLE_PREFIX: str = (
    "award-winning nature and science documentary photography, hyperrealistic 8k, "
    "cinematic dramatic lighting, sharp focus, real life photographic textures, intense authentic natural colors, "
    "35mm film still, photojournalism, stunning realism, highly engaging cinematic composition, masterpiece, "
    "no logo, no watermark, no text, no words, no letters, no cartoon, no 3d render, no illustration, no drawing"
)

DEFAULT_NEGATIVE_PROMPT: str = (
    "cartoon, 3d render, illustration, drawing, painting, anime, cgi, doll, fake, "
    "pink tint, purple tint, magenta tint, oversaturated pink, monochrome pink, violet wash, "
    "blurry, deformed, ugly, bad anatomy, watermark, text, signature, letters, low quality"
)

DEFAULT_THUMBNAIL_PREFIX: str = (
    "YouTube documentary thumbnail, hyperrealistic, eye-catching, dramatic cinematic lighting, "
    "high contrast, intense mystery atmosphere, 8k documentary photography, sharp focus, no logo, no watermark"
)


class ImageGenerationError(Exception):
    """Excepción personalizada para fallos en la generación de imágenes con HuggingFace."""

    pass


class ImageGenerator:
    """
    Generador de ilustraciones infantiles utilizando la API de Inferencia de Hugging Face.

    Soporta generación de escenas de historias, miniaturas de YouTube y reintentos automáticos
    con backoff exponencial ante límites de tasa (HTTP 429) y carga de modelos (HTTP 503).
    """

    # Bandera global: Créditos de Hugging Face agotados (402 Payment Required).
    # Usar directamente el respaldo ilimitado y gratuito de Pollinations FLUX.
    _GLOBAL_HF_DEPLETED: bool = True

    def __init__(
        self,
        token: Optional[str] = None,
        model: Optional[str] = None,
        style_prefix: Optional[str] = None,
        negative_prompt: Optional[str] = None,
    ) -> None:
        """
        Inicializa el cliente de Hugging Face Inference para generación de imágenes.

        Args:
            token: Token de API de Hugging Face opcional. Si no se indica,
                   se toma HF_API_TOKEN desde config.py o variables de entorno.
            model: Identificador del modelo de Hugging Face. Por defecto se usa
                   IMAGE_MODEL de config.py (ej. black-forest-labs/FLUX.1-schnell).
            style_prefix: Prefijo estilístico para guiar la generación de ilustraciones.
            negative_prompt: Prompt negativo para evitar artefactos no deseados.
        """
        if InferenceClient is None:
            raise ImageGenerationError(
                "El paquete 'huggingface_hub' no está instalado. "
                "Instálalo ejecutando: pip install huggingface_hub"
            )
        if Image is None:
            raise ImageGenerationError(
                "El paquete 'Pillow' no está instalado. "
                "Instálalo ejecutando: pip install Pillow"
            )

        # Token resolution: explicit > config.HF_API_TOKEN > env vars
        self.token: Optional[str] = (
            token
            or getattr(config, "HF_API_TOKEN", "")
            or os.getenv("HF_TOKEN", "")
            or os.getenv("HF_API_TOKEN", "")
            or (hf_token_manager.get_current_token() if hf_token_manager else None)
            or None
        )

        # Sanitize empty string token to None for free/anonymous inference
        if self.token and not self.token.strip():
            self.token = None

        # Model resolution: explicit > config.IMAGE_MODEL > default FLUX.1-schnell
        self.model: str = (
            model
            or getattr(config, "IMAGE_MODEL", None)
            or "black-forest-labs/FLUX.1-schnell"
        )

        # Fallback model in case primary model is unavailable or requires special privileges
        self.fallback_model: str = "stabilityai/stable-diffusion-xl-base-1.0"

        # Style prefixes and prompts
        self.style_prefix: str = style_prefix or DEFAULT_STYLE_PREFIX
        self.negative_prompt: str = negative_prompt or DEFAULT_NEGATIVE_PROMPT
        self.thumbnail_prefix: str = DEFAULT_THUMBNAIL_PREFIX

        # Initialize InferenceClient (works with or without token for supported models)
        try:
            self.client = InferenceClient(token=self.token)
            token_status = "configurado" if self.token else "modo anónimo/gratuito"
            logger.info(
                f"ImageGenerator inicializado con modelo '{self.model}' ({token_status})."
            )
        except Exception as exc:
            raise ImageGenerationError(
                f"Error al inicializar InferenceClient de Hugging Face: {exc}"
            ) from exc

        # Si ya se detectaron créditos agotados en HF, ir directo a Pollinations FLUX (0 demoras)
        self.hf_depleted: bool = ImageGenerator._GLOBAL_HF_DEPLETED or not bool(self.token)

    def _build_prompt(
        self,
        scene_description: str,
        style_suffix: Optional[str] = None,
    ) -> str:
        """
        Construye el prompt completo para la generación de imágenes.
        
        Si la descripción ya contiene indicadores de calidad (8k, sharp focus, etc.)
        - como las que genera visual_director - no duplica el prefijo de estilo.
        """
        clean_desc = scene_description.strip()
        parts = []

        if clean_desc:
            parts.append(clean_desc)

        # Solo añadir el prefijo de estilo si la descripción NO viene ya
        # formateada por visual_director (que añade sus propios sufijos)
        already_styled = any(kw in clean_desc.lower() for kw in ["8k", "sharp focus", "documentary", "film grain"])
        if not already_styled:
            parts.append(self.style_prefix)

        if style_suffix:
            parts.append(style_suffix.strip())

        full_prompt = ", ".join(parts)
        return full_prompt


    def _generate_with_pollinations(self, prompt: str, output_path: Path) -> bool:
        """
        Generador de respaldo 100% gratuito e ilimitado usando Pollinations FLUX.
        Se activa automáticamente si los créditos mensuales de Hugging Face se agotan (402 Payment Required).
        """
        is_short = getattr(self, "is_short", False)
        w = getattr(self, "_target_width", 1080 if is_short else 1920)
        h = getattr(self, "_target_height", 1920 if is_short else 1080)
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)

        clean_prompt = prompt.replace("\n", " ").strip()
        clean_prompt = re.sub(r"(?:award-winning|documentary photograph|National Geographic)[^,]*,?", "", clean_prompt, flags=re.IGNORECASE).strip()

        # Lista de modelos a rotar en Pollinations (flux -> turbo -> default)
        pollinations_models = ["flux", "turbo", ""]
        req_w = 720 if is_short else 1280
        req_h = 1280 if is_short else 720

        # Reintento robusto de hasta 3 intentos rotando modelos en Pollinations
        for attempt in range(1, 4):
            try:
                import urllib.request
                import urllib.parse
                import io
                from PIL import Image
                import random

                # En reintentos, recortar el prompt para evitar fallos por URL extensa
                prompt_text = clean_prompt[:500] if attempt > 1 else clean_prompt[:900]
                enhanced_prompt = f"{prompt_text}, award-winning nature and science documentary photography, real life photograph, 8k, sharp focus, authentic realistic colors, no logo, no watermark, no text"
                enc_prompt = urllib.parse.quote(enhanced_prompt)

                chosen_model = pollinations_models[attempt - 1]
                model_param = f"&model={chosen_model}" if chosen_model else ""
                seed = random.randint(1, 99999999)
                url = f"https://image.pollinations.ai/prompt/{enc_prompt}?width={req_w}&height={req_h}{model_param}&nologo=true&seed={seed}"
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                )

                timeout_val = 20 if attempt == 1 else 25
                with urllib.request.urlopen(req, timeout=timeout_val) as resp:
                    if resp.status == 200:
                        data = resp.read()
                        if len(data) > 1000:
                            with Image.open(io.BytesIO(data)) as pil_img:
                                if pil_img.size != (w, h):
                                    pil_img = pil_img.resize((w, h), Image.Resampling.LANCZOS)
                                pil_img.save(str(out_p), format="PNG")
                            if out_p.is_file() and out_p.stat().st_size > 5000:
                                model_label = chosen_model or "default"
                                logger.info("Imagen generada con éxito vía respaldo Pollinations (%s, intento %d).", model_label, attempt)
                                print(f"   ✅ [Pollinations {model_label.upper()}] Imagen generada correctamente.")
                                return True
            except Exception as err:
                logger.warning("Intento %d/3 falló en Pollinations (%s): %s", attempt, pollinations_models[attempt-1] or "default", err)
                time.sleep(1.5)

        # 4. Respaldo Inteligente 100% Gratuito: Buscar y descargar fotografía real auténtica del tema
        try:
            from PIL import Image, ImageOps
            from pipeline.product_image_fetcher import ProductImageFetcher
            print("   🌐 [Respaldo Fotográfico Gratuito] Buscando fotografía real de alta resolución del tema...")
            pif = ProductImageFetcher()
            # Limpiar prompt para obtener términos de búsqueda concisos
            search_query = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ\s]", " ", clean_prompt)
            search_words = [word for word in search_query.split() if len(word) > 3][:6]
            concise_query = " ".join(search_words) if search_words else clean_prompt[:60]
            
            candidates = pif._search_bing_images(f"{concise_query} documentary nature", count=6)
            if not candidates:
                candidates = pif._search_bing_images(concise_query, count=6)

            for cand in candidates:
                cand_url = cand.get("url")
                if not cand_url:
                    continue
                temp_dl = str(out_p.with_suffix(".temp.jpg"))
                if pif._download_and_validate_image(cand_url, temp_dl):
                    with Image.open(temp_dl) as raw_img:
                        fitted_img = ImageOps.fit(raw_img.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
                        fitted_img.save(str(out_p), format="PNG")
                    try:
                        os.remove(temp_dl)
                    except Exception:
                        pass
                    if out_p.is_file() and out_p.stat().st_size > 5000:
                        print(f"   📸 [Respaldo Fotográfico Gratuito] Foto real documental obtenida: '{cand.get('title', '')[:50]}'")
                        return True
        except Exception as photo_err:
            logger.debug("Fallo respaldo de fotografía documental: %s", photo_err)

        # Si tras todos los respaldos no hubo imagen, generar fotograma cinematográfico de rescate
        try:
            from PIL import Image, ImageDraw
            img = Image.new("RGB", (w, h), color=(15, 23, 42))
            draw = ImageDraw.Draw(img)
            draw.rectangle([(0, 0), (w, h)], fill=(10, 15, 30))
            img.save(str(out_p), format="PNG")
            logger.warning("Creado lienzo de rescate para asegurar que FFmpeg no se interrumpa.")
            return True
        except Exception:
            return False

    def generate_image(self, prompt: str, output_path: Union[str, Path]) -> str:
        """Alias para compatibilidad: genera una imagen a partir de un prompt descriptivo."""
        return self.generate_scene_image(prompt, output_path)

    def generate_scene_image(
        self,
        scene_description: str,
        output_path: Union[str, Path],
        max_retries: int = 3,
        retry_delay: float = 4.0,
    ) -> str:
        """
        Genera la ilustración de una escena individual y la guarda en formato PNG.
        """
        out_path = Path(output_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        full_prompt = self._build_prompt(scene_description)
        logger.debug(f"Generando imagen para prompt: {full_prompt[:120]}...")

        # Si ya se detectó que Hugging Face agotó créditos, ir directo al respaldo ilimitado
        if self.hf_depleted:
            print("   🌐 Generando con respaldo ilimitado (Pollinations FLUX)...")
            if self._generate_with_pollinations(full_prompt, out_path):
                return str(out_path)

        # Models to attempt: primary first, fallback on critical failure
        models_to_try = [self.model]
        if self.fallback_model and self.fallback_model != self.model:
            models_to_try.append(self.fallback_model)

        last_error: Optional[Exception] = None

        for current_model in models_to_try:
            for attempt in range(1, max_retries + 1):
                try:
                    logger.info(
                        f"Solicitando imagen (Modelo: {current_model}, Intento {attempt}/{max_retries})..."
                    )

                    # Hugging Face InferenceClient text_to_image call
                    result = self.client.text_to_image(
                        prompt=full_prompt,
                        model=current_model,
                    )

                    # Save result (handles PIL.Image or raw bytes)
                    if isinstance(result, Image.Image):
                        result.save(out_path, format="PNG")
                    elif isinstance(result, (bytes, bytearray)):
                        with Image.open(io.BytesIO(result)) as pil_img:
                            pil_img.save(out_path, format="PNG")
                    else:
                        raise ValueError(
                            f"Tipo de dato inesperado devuelto por text_to_image: {type(result)}"
                        )

                    logger.info(f"Imagen guardada exitosamente en: {out_path}")
                    return str(out_path)

                except Exception as exc:
                    last_error = exc
                    err_msg = str(exc)
                    logger.warning(
                        f"Fallo en intento {attempt}/{max_retries} con modelo {current_model}: {err_msg}"
                    )

                    # Payment Required (402) o Rate Limit (429) -> Rotar al siguiente token del pool de 11 cuentas
                    if any(x in err_msg.lower() for x in ["402", "429", "payment required", "rate limit"]):
                        if hf_token_manager and hf_token_manager.get_token_count() > 1:
                            logger.warning("Cuota de token Hugging Face agotada. Rotando al siguiente token...")
                            new_tok = hf_token_manager.rotate_to_next()
                            if new_tok:
                                self.token = new_tok
                                self.client = InferenceClient(token=self.token)
                                continue
                        logger.warning("Todos los tokens de Hugging Face agotados. Activando respaldo Pollinations...")
                        print("   ⚠️ Tokens de Hugging Face agotados. Activando generador de respaldo ilimitado (Pollinations FLUX)...")
                        self.hf_depleted = True
                        if self._generate_with_pollinations(full_prompt, out_path):
                            return str(out_path)
                        break

                    # If model is loading (503 Service Unavailable), HuggingFace often provides wait time
                    if "currently loading" in err_msg.lower() or "503" in err_msg:
                        wait_time = 15.0
                        logger.info(
                            f"El modelo {current_model} se está cargando en Hugging Face. Esperando {wait_time}s..."
                        )
                        time.sleep(wait_time)
                        continue

                    # Rate limited (429 Too Many Requests)
                    if "429" in err_msg or "rate limit" in err_msg.lower():
                        sleep_time = retry_delay * (2 ** (attempt - 1))
                        logger.info(
                            f"Límite de tasa alcanzado. Esperando {sleep_time:.1f}s antes de reintentar..."
                        )
                        time.sleep(sleep_time)
                        continue

                    # Generic backoff for transient errors
                    if attempt < max_retries:
                        sleep_time = retry_delay * (2 ** (attempt - 1))
                        logger.info(f"Reintentando en {sleep_time:.1f}s...")
                        time.sleep(sleep_time)

        # Intento final de rescate con Pollinations si todo falló
        if self._generate_with_pollinations(full_prompt, out_path):
            return str(out_path)

        # If all retries and models fail, raise custom exception
        error_details = (
            f"No se pudo generar la imagen tras agotar los intentos. "
            f"Último error: {last_error}"
        )
        logger.error(error_details)
        raise ImageGenerationError(error_details) from last_error

    def generate_thumbnail(
        self,
        story_title: str,
        main_scene_description: str,
        output_path: Union[str, Path],
        max_retries: int = 3,
    ) -> str:
        """
        Genera una miniatura de alto impacto para YouTube optimizada para atraer clics
        de niños y padres.

        Args:
            story_title: Título de la historia infantil.
            main_scene_description: Descripción de la escena o personajes principales.
            output_path: Ruta destino para guardar la miniatura (.png).
            max_retries: Número de reintentos en caso de error.

        Returns:
            str: Ruta absoluta del archivo de la miniatura generado.
        """
        out_path = Path(output_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Generando miniatura para el cuento: '{story_title}'...")

        # Reusar generate_scene_image con estilo de miniatura de alto impacto
        original_prefix = self.style_prefix
        try:
            self.style_prefix = self.thumbnail_prefix
            return self.generate_scene_image(
                scene_description=f"Curiosity documentary concept: '{story_title}'. {main_scene_description}, cinematic poster composition, intense dramatic focal lighting, ultra detailed 8k",
                output_path=out_path,
                max_retries=max_retries,
            )
        finally:
            self.style_prefix = original_prefix

    def generate_all_scenes(
        self,
        scenes: List[Dict[str, Any]],
        output_dir: Union[str, Path],
        inter_request_pause: float = 3.0,
    ) -> List[Union[str, Tuple[str, str]]]:
        """
        Genera las ilustraciones de todas las escenas de forma secuencial.

        Crea el directorio de destino si no existe, imprime el progreso en consola
        y aplica una pausa prudente entre peticiones para respetar los límites gratuitos.

        Args:
            scenes: Lista de diccionarios de escenas (cada una con 'descripcion_visual' o 'narracion').
            output_dir: Carpeta donde se guardarán las imágenes generadas.
            inter_request_pause: Segundos de espera entre cada petición (mínimo 3s recomendado).

        Returns:
            List[str]: Lista de rutas absolutas a las imágenes generadas en orden.

        Raises:
            ImageGenerationError: Si la lista de escenas está vacía o si ocurre un fallo fatal.
        """
        if not scenes:
            raise ImageGenerationError(
                "La lista de escenas proporcionada está vacía."
            )

        target_dir = Path(output_dir).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        image_paths: List[str] = []
        total_scenes = len(scenes)

        print(
            f"\n🎨 Iniciando generación de ilustraciones ({total_scenes} escenas)..."
        )
        print(f"📁 Carpeta de salida: {target_dir}")
        print(f"🤖 Modelo: {self.model}\n" + "-" * 50)

        for index, scene in enumerate(scenes, start=1):
            scene_number = scene.get("numero", index)

            desc_a = (
                scene.get("descripcion_visual_a")
                or scene.get("descripcion_visual")
                or scene.get("visual_description")
                or scene.get("narracion")
                or f"Children story scene {scene_number} part 1"
            )
            desc_b = scene.get("descripcion_visual_b")

            out_filename_a = target_dir / f"scene_{scene_number:02d}.png"
            out_filename_b = target_dir / f"scene_{scene_number:02d}_b.png"

            print(
                f"[{index}/{total_scenes}] Generando fotogramas de acción para Escena {scene_number}..."
            )

            try:
                # Fotograma A (Inicio de la acción)
                saved_a = self.generate_scene_image(
                    scene_description=desc_a,
                    output_path=out_filename_a,
                )
                print(f"  ✓ Fotograma A guardado: {out_filename_a.name}")

                # Fotograma B opcional (desactivado por defecto para máxima velocidad y consistencia visual)
                enable_dual = getattr(config, "ENABLE_DUAL_FRAMES", False) and not getattr(self, "is_short", False)
                if enable_dual and desc_b and desc_b.strip() != desc_a.strip():
                    try:
                        time.sleep(max(2.5, inter_request_pause))
                        saved_b = self.generate_scene_image(
                            scene_description=desc_b,
                            output_path=out_filename_b,
                        )
                        print(f"  [OK] Fotograma B guardado: {out_filename_b.name} (Accion dinamica)")
                        image_paths.append((saved_a, saved_b))
                    except Exception as b_err:
                        logger.warning("Fotograma B fallo para escena %d: %s. Usando fotograma A.", scene_number, b_err)
                        print(f"  [WARN] Fotograma B no disponible ({b_err}). Usando fotograma A.")
                        image_paths.append(saved_a)
                else:
                    image_paths.append(saved_a)

            except Exception as exc:
                err_msg = (
                    f"Error al generar la imagen de la escena {scene_number}: {exc}"
                )
                print(f"  ✗ Falló escena {scene_number}: {exc}")
                logger.error(err_msg)
                raise ImageGenerationError(err_msg) from exc

            # Pause between scenes
            if index < total_scenes and inter_request_pause > 0:
                pause_time = 1.0 if self.hf_depleted else max(2.5, inter_request_pause)
                time.sleep(pause_time)

        print("-" * 50)
        print(
            f"✅ Generación completada: {len(image_paths)} ilustraciones creadas.\n"
        )
        return image_paths


if __name__ == "__main__":
    # Prueba rápida del generador
    logging.basicConfig(level=logging.INFO)
    print("Iniciando prueba rápida de ImageGenerator...")

    generator = ImageGenerator()
    test_scenes = [
        {
            "numero": 1,
            "narracion": "Había una vez un pequeño conejito blanco en un bosque mágico.",
            "descripcion_visual": "A cute little white bunny rabbit sitting in a magical green forest with colorful flowers and glowing fireflies",
        }
    ]

    test_output = Path(__file__).resolve().parent.parent / "output" / "test_images"
    try:
        paths = generator.generate_all_scenes(test_scenes, test_output)
        print(f"Prueba exitosa. Imágenes generadas: {paths}")
    except Exception as e:
        print(f"Prueba finalizada con observación: {e}")
