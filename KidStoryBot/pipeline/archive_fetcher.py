"""
Módulo de Obtención de Metraje Histórico y Documental (Archive Fetcher) para KidStoryBot.

Conecta con la biblioteca abierta de Internet Archive (archive.org) para descargar
clips de archivo histórico, misiones espaciales (NASA), naturaleza y expediciones
de dominio público (Creative Commons / Public Domain) 100% gratuitos y sin cuotas.
"""

import json
import logging
import os
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger("KidStoryBot.ArchiveFetcher")


class ArchiveFetcher:
    """
    Buscador y descargador de material documental y científico desde Internet Archive.
    """

    SEARCH_API = "https://archive.org/advancedsearch.php"
    METADATA_API = "https://archive.org/metadata/{identifier}/files"
    DOWNLOAD_BASE = "https://archive.org/download/{identifier}/{filename}"

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self.ssl_ctx = ssl._create_unverified_context()
        self.headers = {"User-Agent": "KidStoryBot/2.0 (Historical Documentary Assistant)"}

    def search_archive(self, query: str, max_results: int = 4) -> List[Dict[str, str]]:
        """
        Busca metraje de video en archive.org según palabras clave.
        """
        # Limpiar y preparar palabras clave en inglés
        clean_q = " ".join([w for w in query.replace('"', '').split() if len(w) > 2][:4])
        if not clean_q:
            clean_q = "nature documentary"

        search_q = f"({clean_q}) AND mediatype:(movies)"
        params = {
            "q": search_q,
            "fl[]": ["identifier", "title", "description", "downloads"],
            "sort[]": "downloads desc",
            "rows": str(max_results),
            "output": "json",
        }
        encoded_url = f"{self.SEARCH_API}?{urllib.parse.urlencode(params, doseq=True)}"

        try:
            req = urllib.request.Request(encoded_url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ssl_ctx) as response:
                data = json.loads(response.read().decode("utf-8", errors="replace"))

            docs = data.get("response", {}).get("docs", [])
            results = []
            for d in docs:
                ident = d.get("identifier")
                if ident:
                    results.append({
                        "identifier": ident,
                        "title": d.get("title", ident),
                    })
            return results

        except Exception as e:
            logger.warning(f"Error al buscar en Internet Archive ({query}): {e}")
            return []

    def get_best_mp4(self, identifier: str) -> Optional[str]:
        """
        Consulta los archivos asociados al identificador y elige el mejor archivo .mp4 ligero.
        """
        meta_url = self.METADATA_API.format(identifier=identifier)
        try:
            req = urllib.request.Request(meta_url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ssl_ctx) as response:
                data = json.loads(response.read().decode("utf-8", errors="replace"))

            files = data.get("result", [])
            mp4_candidates = []
            for f in files:
                name = f.get("name", "")
                if name.lower().endswith(".mp4"):
                    size = int(f.get("size", 0) or 0)
                    # Preferir clips entre 2 MB y 50 MB para descarga rápida
                    mp4_candidates.append((name, size))

            if not mp4_candidates:
                return None

            # Ordenar por tamaño razonable (menor a 60MB primero, pero mayor a 1MB)
            ideal = [c for c in mp4_candidates if 1_000_000 <= c[1] <= 60_000_000]
            if ideal:
                # El más cercano a 15 MB
                ideal.sort(key=lambda x: abs(x[1] - 15_000_000))
                return ideal[0][0]

            # Si no hay en rango ideal, tomar el más pequeño mayor a 500KB
            mp4_candidates.sort(key=lambda x: x[1])
            for name, sz in mp4_candidates:
                if sz > 500_000:
                    return name
            return mp4_candidates[0][0]

        except Exception as e:
            logger.warning(f"Error al obtener archivos para {identifier}: {e}")
            return None

    def fetch_broll(self, query: str, dest_path: Union[str, Path]) -> Optional[str]:
        """
        Busca y descarga un clip de metraje histórico documental.
        """
        dest_p = Path(dest_path).resolve()
        dest_p.parent.mkdir(parents=True, exist_ok=True)

        items = self.search_archive(query)
        if not items:
            return None

        for item in items:
            ident = item["identifier"]
            filename = self.get_best_mp4(ident)
            if not filename:
                continue

            dl_url = self.DOWNLOAD_BASE.format(
                identifier=ident,
                filename=urllib.parse.quote(filename)
            )

            try:
                logger.info(f"Descargando archivo histórico de {ident}: {filename}...")
                req = urllib.request.Request(dl_url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=25, context=self.ssl_ctx) as resp, open(dest_p, "wb") as f_out:
                    # Descargar como máximo 35 MB para evitar saturación
                    max_bytes = 35 * 1024 * 1024
                    downloaded = 0
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f_out.write(chunk)
                        downloaded += len(chunk)
                        if downloaded >= max_bytes:
                            break

                if dest_p.is_file() and dest_p.stat().st_size > 100_000:
                    logger.info(f"Clip de Archive.org guardado con éxito: {dest_p.name} ({dest_p.stat().st_size} bytes)")
                    return str(dest_p)
            except Exception as dl_err:
                logger.warning(f"Fallo descarga de {dl_url}: {dl_err}")
                if dest_p.exists():
                    try:
                        dest_p.unlink()
                    except Exception:
                        pass
                continue

        return None


# Instancia compartida
archive_fetcher = ArchiveFetcher()


def fetch_archive_footage(query: str, dest_path: Union[str, Path]) -> Optional[str]:
    """Función de conveniencia para descargar metraje histórico de archive.org."""
    return archive_fetcher.fetch_broll(query, dest_path)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Probar obtención de archivo histórico.")
    parser.add_argument("--test", action="store_true", help="Buscar y descargar un clip de prueba")
    args = parser.parse_args()

    if args.test:
        print("\n🏛️ --- PRUEBA MÓDULO 4: METRAJE HISTÓRICO (INTERNET ARCHIVE) ---")
        test_dir = Path("output/_test_archive")
        test_dir.mkdir(parents=True, exist_ok=True)
        clip_dest = test_dir / "clip_historico.mp4"

        term = "nature wildlife"
        print(f"1. Buscando metraje de dominio público para: '{term}'...")
        res = fetch_archive_footage(term, clip_dest)

        if res and Path(res).exists() and Path(res).stat().st_size > 100_000:
            print(f"2. Video descargado con éxito: {res} ({Path(res).stat().st_size} bytes)")
            print("✅ ¡MÓDULO 4 VERIFICADO EXITOSAMENTE!\n")
        else:
            print("⚠️ Búsqueda completada sin descarga (posible rate limit o sin clip en rango).")
    else:
        print("Usa --test para ejecutar la verificación de archive.org.")
