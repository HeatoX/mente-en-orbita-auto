"""
Módulo Buscador y Descargador de Metraje Real (B-Roll) para KidStoryBot.
Integra las APIs de Pexels Videos y Pixabay Videos para obtener clips reales en HD
libres de derechos de autor y alternarlos con ilustraciones maestras en documentales.
"""

import json
import logging
import os
import re
import shutil
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("KidStoryBot.FootageFetcher")


class FootageFetcher:
    """
    Buscador y descargador inteligente de videos reales B-roll de archivo y naturaleza.
    """

    def __init__(
        self,
        pexels_key: Optional[str] = None,
        pixabay_key: Optional[str] = None,
    ) -> None:
        self.pexels_key = (
            pexels_key
            or getattr(config, "PEXELS_API_KEY", None)
            or os.getenv("PEXELS_API_KEY", "")
        ).strip()

        self.pixabay_key = (
            pixabay_key
            or getattr(config, "PIXABAY_API_KEY", None)
            or os.getenv("PIXABAY_API_KEY", "")
        ).strip()

        self.ssl_ctx = ssl._create_unverified_context()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    def _clean_query(self, raw_query: str) -> str:
        """Limpia y extrae las palabras clave más representativas para la búsqueda."""
        q = raw_query.strip()
        q = re.sub(r"^(?:video of|footage of|real video of|clip of|documentary footage of|National Geographic photo of)\s*", "", q, flags=re.IGNORECASE)
        words = [w for w in re.split(r"[\s,]+", q) if len(w) > 2][:7]
        return " ".join(words)

    DISCORDANT_KEYWORDS = {
        "climbing", "climber", "rock-climbing", "workout", "fitness", "gym", "athlete",
        "crossfit", "running", "runner", "yoga", "dancer", "dancing", "party", "nightclub",
        "disco", "fashion", "model", "glamour", "shopping", "retail", "office", "businessman",
        "office-worker", "meeting", "laptop", "cocktail", "restaurant", "bikini", "cosmetics",
        "makeup", "weightlifting", "boxing",
        "jar", "specimen", "formaldehyde", "formol", "fetus", "foetus", "pouch_young",
        "pouch-young", "pouch young", "embryo", "dissection", "taxidermy", "stuffed",
        "museum_cabinet", "frasco", "feto", "embrión", "disecado"
    }

    def _is_semantically_relevant(
        self,
        query: str,
        candidate_url: str,
        tags: Optional[List[str]] = None
    ) -> bool:
        """
        Valida que un video o imagen de stock no sea un falso positivo discordante
        (ej: un escalador en ropa deportiva para un misterio geológico de rocas).
        
        NOTA: Las APIs de Pexels/Pixabay ya hacen matching textual por su lado.
        Aquí solo filtramos discordancias obvias. NO rechazamos por "baja afinidad"
        porque Pexels devuelve tags vacíos y las URLs no contienen keywords del tema.
        """
        q_lower = query.lower()
        url_lower = (candidate_url or "").lower()
        tag_words = set()
        if tags:
            for t in tags:
                tag_words.update(re.split(r"[\s,-]+", str(t).lower()))

        url_words = set(re.split(r"[\s,/_-]+", url_lower))
        combined_words = tag_words.union(url_words)

        # Filtro de discordancia: si contiene actividades humanas fuera de contexto, rechazar
        for bad_word in self.DISCORDANT_KEYWORDS:
            if bad_word in combined_words and bad_word not in q_lower:
                logger.debug("Video descartado por discordancia semántica ('%s' detectado): %s", bad_word, candidate_url)
                return False

        # Ya no rechazamos por "baja afinidad" - las APIs de stock ya filtran por relevancia
        # textual. El filtro anterior rechazaba TODOS los videos de Pexels porque los tags
        # vienen vacíos y la URL no contiene las palabras clave del tema.
        return True

    def _search_wikimedia(
        self,
        query: str,
        is_short: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Busca fotografías y metraje documental auténtico en Wikimedia Commons (Dominio Público).
        Ideal para especímenes reales, fenómenos geológicos, misiones espaciales y arqueología.
        """
        clean_q = self._clean_query(query)
        if not clean_q:
            return None

        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": clean_q,
            "gsrnamespace": 6,  # Archivos multimedia
            "prop": "imageinfo",
            "iiprop": "url|size|mime",
            "iiurlwidth": 1080 if is_short else 1920,
            "format": "json",
        }
        url = f"https://commons.wikimedia.org/w/api.php?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "CurioBot/2.0 (Documentary Engine; educational)"})

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    pages = data.get("query", {}).get("pages", {})
                    for pid, page in pages.items():
                        title = page.get("title", "").lower()
                        # Evitar diagramas, iconos, mapas de SVG o PDFs
                        if any(title.endswith(ext) for ext in [".svg", ".pdf", ".ogg", ".mid"]):
                            continue

                        # Descartar fotos de museo/frascos/especímenes/discordantes
                        if any(bad in title for bad in self.DISCORDANT_KEYWORDS):
                            logger.debug("Wikimedia descartado por palabra discordante en título: %s", title)
                            continue

                        info_list = page.get("imageinfo", [])
                        if not info_list:
                            continue
                        info = info_list[0]
                        mime = info.get("mime", "")
                        width = info.get("thumbwidth") or info.get("width") or 0
                        height = info.get("thumbheight") or info.get("height") or 0

                        # Requerir al menos calidad aceptable
                        if width < 800 and height < 800:
                            continue

                        media_url = info.get("thumburl") or info.get("url")
                        if media_url:
                            is_video = "video" in mime or title.endswith((".webm", ".mp4", ".ogv"))
                            return {
                                "url": media_url,
                                "is_video": is_video,
                                "title": page.get("title", ""),
                                "source": "wikimedia",
                            }
        except Exception as e:
            logger.debug("Error consultando Wikimedia Commons para '%s': %s", clean_q, e)
        return None

    def _search_wikipedia(
        self,
        query: str,
        is_short: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Busca imágenes oficiales de artículos enciclopédicos en Wikipedia (en inglés y español).
        """
        clean_q = self._clean_query(query)
        if not clean_q:
            return None

        target_width = 1080 if is_short else 1920

        for lang in ["en", "es"]:
            params = {
                "action": "query",
                "generator": "search",
                "gsrsearch": clean_q,
                "gsrlimit": 3,
                "prop": "pageimages",
                "pithumbsize": target_width,
                "format": "json",
            }
            url = f"https://{lang}.wikipedia.org/w/api.php?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers={"User-Agent": "CurioBot/2.0 (Documentary Engine; educational)"})
            try:
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=10) as resp:
                    if resp.status == 200:
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        pages = data.get("query", {}).get("pages", {})
                        for pid, page in pages.items():
                            thumb = page.get("thumbnail", {})
                            thumb_url = thumb.get("source")
                            w = thumb.get("width", 0)
                            h = thumb.get("height", 0)
                            page_title = page.get("title", "").lower()
                            if any(bad in page_title for bad in self.DISCORDANT_KEYWORDS):
                                logger.debug("Wikipedia descartado por término discordante: %s", page_title)
                                continue
                            if thumb_url and (w >= 600 or h >= 600):
                                return {
                                    "url": thumb_url,
                                    "is_video": False,
                                    "title": page.get("title", ""),
                                    "source": f"wikipedia_{lang}",
                                }
            except Exception as e:
                logger.debug("Error consultando Wikipedia (%s) para '%s': %s", lang, clean_q, e)
        return None

    def _search_nasa(
        self,
        query: str,
        is_short: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Busca fotografías oficiales en alta resolución en la API pública de NASA Images (images-api.nasa.gov).
        100% gratuita, dominio público, sin API key requerida.
        """
        clean_q = self._clean_query(query)
        if not clean_q:
            return None

        # Verificar si la consulta tiene relación con temática espacial/científica
        space_terms = {
            "space", "nasa", "planet", "jupiter", "mars", "moon", "star", "sun", "galaxy",
            "nebula", "black hole", "telescope", "webb", "hubble", "orbit", "astronomy",
            "cosmos", "solar", "asteroid", "comet", "espacio", "planeta", "estrella",
            "satelite", "luna", "galaxia", "agujero negro"
        }
        if not any(t in clean_q.lower() for t in space_terms):
            return None

        params = urllib.parse.urlencode({
            "q": clean_q,
            "media_type": "image"
        })
        url = f"https://images-api.nasa.gov/search?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "CurioBot/2.0 (NASA Harvester; educational)"})

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    items = data.get("collection", {}).get("items", [])
                    for item in items[:5]:
                        data_list = item.get("data", [])
                        if not data_list:
                            continue
                        title = data_list[0].get("title", "")
                        links = item.get("links", [])
                        for link in links:
                            href = link.get("href", "")
                            if href and href.endswith((".jpg", ".jpeg", ".png")):
                                full_url = href.replace("~thumb.", "~orig.").replace("~small.", "~large.")
                                return {
                                    "url": full_url,
                                    "fallback_url": href,
                                    "is_video": False,
                                    "title": f"NASA: {title}",
                                    "source": "nasa",
                                }
        except Exception as e:
            logger.debug("Error consultando NASA Images API para '%s': %s", clean_q, e)
        return None

    def _download_archive_media(
        self,
        media_info: Dict[str, Any],
        out_file: Path,
        cache_dir: Path,
        clean_slug: str,
        orient_str: str,
        cache_enabled: bool,
    ) -> Optional[str]:
        """Descarga una imagen o video de archivo (NASA/Wikimedia/Wikipedia) con fallback."""
        m_url = media_info.get("url")
        if not m_url:
            return None

        is_vid = media_info.get("is_video", False)
        ext = ".mp4" if is_vid else ".jpg"
        dest_file = out_file.with_suffix(ext)
        cached_file = cache_dir / f"{clean_slug}_{orient_str}{ext}"

        urls_to_try = [m_url]
        if media_info.get("fallback_url"):
            urls_to_try.append(media_info["fallback_url"])

        for u in urls_to_try:
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "CurioBot/2.0 (Documentary Engine; educational)"})
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=25) as resp:
                    if resp.status == 200:
                        data = resp.read()
                        if len(data) > 25000:
                            with open(dest_file, "wb") as f:
                                f.write(data)
                            source_tag = media_info.get("source", "archivo")
                            logger.info("Medio documental auténtico descargado (%s): %s (%d KB)", source_tag, dest_file.name, len(data) // 1024)
                            print(f"   🏛️ [Archivo Real Auténtico - {source_tag.upper()}] Obtenido: '{media_info.get('title', clean_slug)[:45]}'")
                            if cache_enabled:
                                try:
                                    shutil.copy2(str(dest_file), str(cached_file))
                                except Exception:
                                    pass
                            return str(dest_file)
            except Exception as dl_err:
                logger.debug("Intento de descarga de archivo falló (%s): %s", u, dl_err)

        return None

    def _search_pexels(
        self,
        query: str,
        is_short: bool = False,
        min_duration: float = 4.0,
    ) -> Optional[str]:
        """Busca en la API de Pexels Videos y retorna la URL del video MP4 verificado semánticamente."""
        if not self.pexels_key:
            return None

        clean_q = self._clean_query(query)
        if not clean_q:
            return None

        orientation = "portrait" if is_short else "landscape"
        orientations_to_try = [orientation]
        if is_short:
            orientations_to_try.append(None)  # Fallback a cualquier orientación (FFmpeg recortará a vertical)

        for orient in orientations_to_try:
            params_dict = {"query": clean_q, "per_page": 8}
            if orient:
                params_dict["orientation"] = orient
            url = f"https://api.pexels.com/videos/search?{urllib.parse.urlencode(params_dict)}"

            req = urllib.request.Request(
                url,
                headers={**self.headers, "Authorization": self.pexels_key},
            )

            try:
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                    if resp.status == 200:
                        data = json.loads(resp.read().decode("utf-8"))
                        videos = data.get("videos", [])
                        for v in videos:
                            duration = v.get("duration", 0)
                            if duration and duration < min_duration:
                                continue

                            v_url = v.get("url", "")
                            tags = [t.get("name") if isinstance(t, dict) else str(t) for t in v.get("tags", [])]
                            if not self._is_semantically_relevant(clean_q, v_url, tags):
                                continue

                            files = v.get("video_files", [])
                            target_width = 1080 if is_short else 1920

                            hd_files = [
                                f for f in files
                                if f.get("file_type") == "video/mp4" and (
                                    (f.get("width", 0) >= 1280 or f.get("height", 0) >= 1280)
                                )
                            ]
                            if hd_files:
                                chosen = sorted(
                                    hd_files,
                                    key=lambda x: abs((x.get("width") or 0) - target_width),
                                )[0]
                                return chosen.get("link")
                            elif files:
                                mp4_files = [f for f in files if f.get("file_type") == "video/mp4"]
                                if mp4_files:
                                    return mp4_files[0].get("link")

            except Exception as err:
                logger.debug("Fallo búsqueda Pexels para '%s' (orient=%s): %s", clean_q, orient, err)

        return None

    def _search_pixabay(
        self,
        query: str,
        is_short: bool = False,
        min_duration: float = 4.0,
    ) -> Optional[str]:
        """Busca en la API de Pixabay Videos como respaldo con validación semántica."""
        if not self.pixabay_key:
            return None

        clean_q = self._clean_query(query)
        if not clean_q:
            return None

        params = urllib.parse.urlencode({
            "key": self.pixabay_key,
            "q": clean_q,
            "video_type": "film",
            "per_page": 8
        })
        url = f"https://pixabay.com/api/videos/?{params}"

        req = urllib.request.Request(url, headers=self.headers)

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    hits = data.get("hits", [])
                    for hit in hits:
                        duration = hit.get("duration", 0)
                        if duration and duration < min_duration:
                            continue

                        hit_page = hit.get("pageURL", "")
                        hit_tags = [t.strip() for t in hit.get("tags", "").split(",") if t.strip()]
                        if not self._is_semantically_relevant(clean_q, hit_page, hit_tags):
                            continue

                        v_data = hit.get("videos", {})
                        for size_key in ["large", "medium", "small"]:
                            if size_key in v_data and v_data[size_key].get("url"):
                                return v_data[size_key]["url"]

        except Exception as err:
            logger.debug("Fallo búsqueda Pixabay para '%s': %s", clean_q, err)

        return None

    def fetch_footage(
        self,
        query: str,
        output_path: Union[str, Path],
        is_short: bool = False,
        min_duration: float = 3.5,
        prefer_video: bool = True,
    ) -> Optional[str]:
        """
        Busca y descarga metraje HD real (video .mp4 o foto de archivo histórico .jpg).
        Si prefer_video=True (por defecto), prioriza videos reales de Pexels/Pixabay.
        Si no hay video, recurre a archivos auténticos (NASA/Wikimedia/Wikipedia).
        """
        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        cache_enabled = getattr(config, "ENABLE_BROLL_CACHE", True)
        cache_dir = Path(getattr(config, "BROLL_CACHE_DIR", Path(config.BASE_DIR) / "assets" / "broll_cache"))
        cache_dir.mkdir(parents=True, exist_ok=True)

        clean_slug = re.sub(r"[^\w\s-]", "", query.lower()).strip()[:40]
        clean_slug = re.sub(r"[-\s]+", "_", clean_slug)
        orient_str = "portrait" if is_short else "landscape"
        cached_file_mp4 = cache_dir / f"{clean_slug}_{orient_str}.mp4"

        # 1. Chequeo de caché local previa
        check_exts = [".mp4", ".jpg", ".png"] if prefer_video else [".jpg", ".png", ".mp4"]
        for ext in check_exts:
            cached_candidate = cache_dir / f"{clean_slug}_{orient_str}{ext}"
            if cache_enabled and cached_candidate.is_file() and cached_candidate.stat().st_size > 30000:
                try:
                    dest_file = out_file.with_suffix(ext)
                    shutil.copy2(str(cached_candidate), str(dest_file))
                    logger.info("Metraje recuperado desde caché local: %s", cached_candidate.name)
                    print(f"   ⚡ [Metraje Caché Local] Reutilizado: {cached_candidate.name}")
                    return str(dest_file)
                except Exception as copy_err:
                    logger.debug("Error copiando desde caché: %s", copy_err)

        # Enriquecer query con términos de archivo documental para afinar relevancia
        doc_terms = {
            "cave": "underground dark exploration",
            "cueva": "underground cave dark",
            "ocean": "deep sea underwater marine",
            "oceano": "deep sea ocean marine",
            "volcano": "lava eruption volcanic",
            "volcan": "lava eruption volcanic",
            "desert": "sand dunes arid landscape",
            "desierto": "sand dunes desert landscape",
            "jungle": "rainforest tropical dense",
            "selva": "rainforest tropical canopy",
            "arctic": "ice frozen polar glacier",
            "artico": "polar glacier ice frozen",
            "ruins": "ancient stone archaeological",
            "ruinas": "ancient stone ruins archaeological",
            "temple": "ancient sacred temple monument",
            "templo": "ancient sacred temple stone",
            "pyramid": "ancient pyramid monument",
            "piramide": "ancient pyramid egypt desert",
            "treasure": "gold coins chest underwater",
            "tesoro": "gold coins ancient treasure",
            "pirate": "sailing ship ocean historical",
            "pirata": "sailing ship ocean pirate",
            "shark": "underwater predator ocean",
            "tiburon": "shark underwater ocean predator",
            "shipwreck": "sunken ship underwater diving",
            "naufragio": "shipwreck sunken underwater",
            "gold": "ancient gold coins artifacts",
            "oro": "ancient gold artifacts coins",
            "island": "tropical island coastline aerial",
            "isla": "tropical island aerial ocean",
            "underwater": "deep diving coral reef marine",
            "submarino": "underwater deep sea marine",
            "forest": "dense trees fog mystery nature",
            "bosque": "dense misty forest trees",
            "mountain": "snow peaks dramatic landscape aerial",
            "montaña": "peaks mountain landscape aerial",
            "storm": "lightning storm dramatic clouds",
            "tormenta": "lightning thunderstorm dark clouds",
            "lake": "water mountain reflection scenic",
            "lago": "mountain lake water scenic",
            "statue": "ancient carved stone monument",
            "fossil": "prehistoric fossil archaeological",
            "fosil": "prehistoric fossil archaeological",
            "lightning": "thunderstorm electrical night sky",
            "ice": "glacier frozen ice arctic",
            "hielo": "glacier frozen ice polar",
            "coral": "coral reef underwater marine colorful",
            "squid": "giant squid deep sea bioluminescent",
            "calamar": "giant squid deep sea creature",
            "jellyfish": "glowing jellyfish ocean deep",
            "medusa": "glowing jellyfish ocean deep",
            "snake": "serpent reptile wildlife closeup",
            "serpiente": "serpent reptile wildlife closeup",
            "spider": "macro spider insect wildlife",
            "araña": "macro spider insect wildlife",
            "bird": "wildlife bird flying nature",
            "ave": "bird flying wildlife nature",
            "whale": "whale ocean underwater marine",
            "ballena": "whale ocean underwater marine",
            "space": "galaxy stars nebula cosmos",
            "espacio": "space cosmos galaxy stars",
            "ancient": "ancient civilization historical stone",
            "manuscript": "ancient parchment document manuscript",
            "map": "historical map navigation cartography",
            "mapa": "historical old map navigation",
        }

        enriched_query = query
        q_lower = query.lower()
        for term, enrichment in doc_terms.items():
            if term in q_lower:
                enriched_query = f"{query} {enrichment}"
                break

        def _try_get_video() -> Optional[str]:
            """Busca y descarga un video real HD desde Pexels, Pixabay o Internet Archive."""
            # Pexels Videos
            video_url = self._search_pexels(enriched_query, is_short=is_short, min_duration=min_duration)
            if not video_url and enriched_query != query:
                video_url = self._search_pexels(query, is_short=is_short, min_duration=min_duration)

            # Pixabay Videos
            if not video_url:
                video_url = self._search_pixabay(enriched_query, is_short=is_short, min_duration=min_duration)
            if not video_url and enriched_query != query:
                video_url = self._search_pixabay(query, is_short=is_short, min_duration=min_duration)

            if video_url:
                for dl_attempt in range(1, 3):
                    try:
                        req = urllib.request.Request(video_url, headers=self.headers)
                        with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=75) as resp:
                            if resp.status == 200:
                                dest_mp4 = out_file.with_suffix(".mp4")
                                with open(dest_mp4, "wb") as f:
                                    shutil.copyfileobj(resp, f, length=262144)

                                total_bytes = dest_mp4.stat().st_size if dest_mp4.is_file() else 0
                                if total_bytes > 50000:
                                    logger.info("Video real HD descargado: %s (%d KB)", dest_mp4.name, total_bytes // 1024)
                                    print(f"   🎥 [Video Real HD] Descargado: '{dest_mp4.name}' ({total_bytes // 1024} KB)")
                                    if cache_enabled:
                                        try:
                                            shutil.copy2(str(dest_mp4), str(cached_file_mp4))
                                        except Exception:
                                            pass
                                    return str(dest_mp4)
                                else:
                                    dest_mp4.unlink(missing_ok=True)
                    except Exception as dl_err:
                        logger.warning("Intento %d: Error descargando video de stock: %s", dl_attempt, dl_err)
                        if dl_attempt < 2:
                            time.sleep(1.0)

            # Internet Archive
            if getattr(config, "ENABLE_ARCHIVE_FOOTAGE", True):
                try:
                    from .archive_fetcher import fetch_archive_footage
                    archive_res = fetch_archive_footage(query, out_file)
                    if archive_res and Path(archive_res).is_file():
                        if cache_enabled:
                            try:
                                shutil.copy2(str(archive_res), str(cached_file_mp4))
                            except Exception:
                                pass
                        return str(archive_res)
                except Exception as arc_err:
                    logger.debug("Internet Archive sin video: %s", arc_err)

            return None

        def _try_get_archive_image() -> Optional[str]:
            """Busca y descarga una fotografía auténtica desde NASA o Wikimedia/Wikipedia."""
            # NASA Images API
            if getattr(config, "ENABLE_NASA_ARCHIVE", True):
                nasa_media = self._search_nasa(query, is_short=is_short)
                if nasa_media and nasa_media.get("url"):
                    downloaded = self._download_archive_media(
                        nasa_media, out_file, cache_dir, clean_slug, orient_str, cache_enabled
                    )
                    if downloaded:
                        return downloaded

            # Wikimedia Commons y Wikipedia
            if getattr(config, "ENABLE_WIKIMEDIA_MEDIA", True):
                wiki_media = self._search_wikimedia(query, is_short=is_short)
                if not wiki_media:
                    wiki_media = self._search_wikipedia(query, is_short=is_short)

                if wiki_media and wiki_media.get("url"):
                    downloaded = self._download_archive_media(
                        wiki_media, out_file, cache_dir, clean_slug, orient_str, cache_enabled
                    )
                    if downloaded:
                        return downloaded

            return None

        # ORDEN DE BÚSQUEDA HÍBRIDO SEGÚN PREFERENCIA:
        if prefer_video:
            # 1. Intentar video real primero
            vid = _try_get_video()
            if vid:
                return vid
            # 2. Si no hay video, foto auténtica de archivo
            img = _try_get_archive_image()
            if img:
                return img
        else:
            # 1. Intentar foto de archivo auténtica primero
            img = _try_get_archive_image()
            if img:
                return img
            # 2. Si no hay foto, video real de stock
            vid = _try_get_video()
            if vid:
                return vid

        return None

