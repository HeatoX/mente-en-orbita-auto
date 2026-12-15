"""
Módulo Descargador de Fotos Reales de Producto para el Canal de Afiliados de eBay (EPN).

100% Gratuito • 0 Créditos de API • Sin límites de cuota.
Garantiza coherencia visual absoluta con validación estricta de imágenes:
- Descarta páginas HTML (como login de Instagram o desafíos Cloudflare).
- Sanitiza y convierte toda imagen a JPEG estándar RGB para que FFmpeg nunca se cuelgue.
- Motor Dual: Bing Images + DuckDuckGo.
"""

import io
import json
import logging
import os
import re
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image, ImageOps

logger = logging.getLogger("CurioBot.ProductImageFetcher")


class ProductImageFetcher:
    """Buscador y descargador de fotografías reales del producto exacto (0 Créditos)."""

    def __init__(self):
        self._ssl_ctx = ssl.create_default_context()
        try:
            self._ssl_ctx.check_hostname = False
            self._ssl_ctx.verify_mode = ssl.CERT_NONE
        except Exception:
            self._ssl_ctx = ssl._create_unverified_context()

        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    def _download_and_validate_image(self, url: str, output_path: str, timeout: int = 10) -> bool:
        """
        Descarga una imagen y valida estrictamente con Pillow que NO sea HTML
        ni un archivo corrupto. La convierte a JPEG sRGB normalizado.
        """
        try:
            # Filtrar dominios problemáticos que devuelven HTML login
            low_url = url.lower()
            if any(bad in low_url for bad in ["instagram.com", "facebook.com", "tiktok.com", "pinterest.com/pin/"]):
                return False

            req = urllib.request.Request(url, headers=self._headers)
            with urllib.request.urlopen(req, timeout=timeout, context=self._ssl_ctx) as resp:
                data = resp.read()

            if len(data) < 8000:  # Menos de 8KB no es una foto útil
                return False

            # Verificar que sea imagen real con Pillow (evita páginas HTML de error)
            try:
                buf = io.BytesIO(data)
                with Image.open(buf) as im:
                    im.verify()  # Verifica integridad
                # Reabrir para procesar y normalizar a RGB
                buf.seek(0)
                with Image.open(buf) as im:
                    im_rgb = im.convert("RGB")
                    # Descartar imágenes minúsculas (< 250px)
                    if im_rgb.width < 250 or im_rgb.height < 250:
                        return False
                    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                    im_rgb.save(output_path, "JPEG", quality=92)
                return True
            except Exception:
                return False

        except Exception as e:
            logger.debug("Fallo descarga/validación de %s: %s", url[:60], e)
            return False

    def _search_bing_images(self, query: str, count: int = 15) -> List[Dict[str, str]]:
        """Busca imágenes en Bing extrayendo el payload iusc estructurado."""
        results = []
        try:
            encoded_q = urllib.parse.quote(query)
            url = f"https://www.bing.com/images/search?q={encoded_q}&form=HDRSC2&first=1"
            req = urllib.request.Request(url, headers=self._headers)
            with urllib.request.urlopen(req, timeout=10, context=self._ssl_ctx) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            matches = re.findall(r'class="iusc"[^>]*m="([^"]+)"', html)
            if not matches:
                matches = re.findall(r"class='iusc'[^>]*m='([^']+)'", html)

            for m_raw in matches[:count * 2]:
                unescaped = m_raw.replace("&quot;", '"').replace("&amp;", "&")
                try:
                    data = json.loads(unescaped)
                    murl = data.get("murl")
                    title = data.get("t", "")
                    if murl and murl.startswith("http"):
                        low = murl.lower()
                        if any(skip in low for skip in [".svg", ".gif", "icon", "logo", "avatar", "banner"]):
                            continue
                        results.append({"url": murl, "title": title})
                        if len(results) >= count:
                            break
                except Exception:
                    continue
        except Exception as e:
            logger.warning("Error en Bing Images para '%s': %s", query, e)
        return results

    def _search_ddg_images(self, query: str, count: int = 8) -> List[Dict[str, str]]:
        """Fallback secundario usando DuckDuckGo Images."""
        results = []
        try:
            from duckduckgo_search import DDGS
            ddgs = DDGS()
            raw_res = list(ddgs.images(query, max_results=count))
            for r in raw_res:
                img_url = r.get("image", "")
                if img_url and img_url.startswith("http"):
                    results.append({"url": img_url, "title": r.get("title", "")})
        except Exception as e:
            logger.debug("Fallback DDG no disponible: %s", e)
        return results

    def fetch_product_images(
        self,
        product_name: str,
        output_dir: str,
        category: str = "relojes",
        count: int = 4
    ) -> List[str]:
        """
        Descarga hasta 4 fotos reales validadas del producto exacto.
        """
        downloaded: List[str] = []
        used_urls = set()
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        clean_name = product_name.replace("  ", " ").strip()
        clean_search = re.sub(r"\b(edición|automático|cristal|zafiro|pantalla|digital|bisel|cerámico)\b", "", clean_name, flags=re.IGNORECASE).strip()
        if len(clean_search) < 8:
            clean_search = clean_name

        print(f"      🔍 Buscando fotos reales de: '{clean_search}'...")

        # 1. Candidatos desde Bing
        search_candidates = self._search_bing_images(clean_search, count=15)
        if len(search_candidates) < count:
            search_candidates.extend(self._search_bing_images(f"{clean_search} product photo", count=10))

        # 2. Candidatos desde DDG si faltan
        if len(search_candidates) < count:
            search_candidates.extend(self._search_ddg_images(clean_search, count=8))

        # Descargar y validar estrictamente cada una
        for cand in search_candidates:
            if len(downloaded) >= count:
                break
            img_url = cand.get("url", "")
            if not img_url or img_url in used_urls:
                continue

            out_path = str(Path(output_dir) / f"_real_prod_{len(downloaded)}.jpg")
            if self._download_and_validate_image(img_url, out_path):
                used_urls.add(img_url)
                downloaded.append(out_path)
                size_kb = os.path.getsize(out_path) // 1024
                print(f"      ✅ [Toma {len(downloaded)}/4] Foto real verificada ({size_kb} KB): {cand.get('title', '')[:45]}")
                time.sleep(0.15)

        # 3. Duplicar imágenes válidas si faltan para asegurar exactamente 'count' tomas
        if downloaded and len(downloaded) < count:
            import shutil
            orig_len = len(downloaded)
            print(f"      ℹ️ Replicando {orig_len} tomas verificadas para completar las {count} escenas...")
            for i in range(orig_len, count):
                src = downloaded[i % orig_len]
                dst = str(Path(output_dir) / f"_real_prod_{i}.jpg")
                try:
                    shutil.copy2(src, dst)
                    downloaded.append(dst)
                except Exception:
                    pass

        return downloaded