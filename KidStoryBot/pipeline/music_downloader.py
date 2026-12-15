"""
Motor de Descarga Dinamica de Biblioteca Musical Infinita para CurioBot.

Descarga pistas de Mixkit.co (licencia gratuita, sin atribucion requerida)
organizadas por genero tematico en subcarpetas de assets/music/.

Cada genero tiene multiples fuentes (paginas de Mixkit con tags, moods y generos)
y filtros de sub-genero para garantizar que solo se descarguen pistas apropiadas.

Uso:
    python -m pipeline.music_downloader                  # Descarga TODO
    python -m pipeline.music_downloader motivacion       # Solo motivacion
    python -m pipeline.music_downloader motivacion ciencia  # Varios generos
"""

import json
import os
import re
import ssl
import sys
import time
import urllib.request
from pathlib import Path

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURACION BASE
# ══════════════════════════════════════════════════════════════════════════════
BASE_DIR = Path(__file__).resolve().parent.parent
MUSIC_DIR = BASE_DIR / "assets" / "music"
CATALOG_FILE = MUSIC_DIR / "catalog.json"
MIXKIT_BASE = "https://mixkit.co"

SSL_CTX = ssl._create_unverified_context()
HEADERS = {"User-Agent": "CurioBotMusicCrawler/3.0 (curiobot@curiobot.org)"}

# Delay entre requests para ser respetuosos con Mixkit
REQUEST_DELAY = 1.5
DOWNLOAD_DELAY = 2.0

# ══════════════════════════════════════════════════════════════════════════════
# MAPEO DE GENEROS -> FUENTES DE MIXKIT + FILTROS
# ══════════════════════════════════════════════════════════════════════════════
GENRE_CONFIG = {
    # ── MOTIVACION & ESTOICISMO (Epicidad, fuerza, caracter, percusion) ──
    "motivacion": {
        "pages": [
            "/free-stock-music/tag/cinematic/",
            "/free-stock-music/tag/trailer/",
            "/free-stock-music/tag/motivational/",
            "/free-stock-music/tag/action/",
            "/free-stock-music/tag/epic-drama/",
            "/free-stock-music/tag/hero/",
            "/free-stock-music/tag/war/",
            "/free-stock-music/tag/combat/",
            "/free-stock-music/tag/fight/",
            "/free-stock-music/mood/heroic/",
            "/free-stock-music/mood/epic/",
            "/free-stock-music/mood/determined/",
            "/free-stock-music/mood/triumphant/",
            "/free-stock-music/mood/proud/",
            "/free-stock-music/mood/aggressive/",
            "/free-stock-music/mood/glorious/",
            "/free-stock-music/mood/propulsive/",
            "/free-stock-music/mood/driving/",
            "/free-stock-music/percussion-trailer/",
            "/free-stock-music/orchestral-hybrid/",
            "/free-stock-music/trailer-music/",
            "/free-stock-music/march-and-military/",
            "/free-stock-music/film-score/",
        ],
        "allow_genres": {
            "film score", "orchestral hybrid", "percussion trailer",
            "trailer music", "march & military", "metal", "hard rock",
            "rock", "sound elements", "classical", "film & orchestral",
            "orchestral pop", "nu metal", "breakbeat",
        },
        "max_tracks": 30,
        "min_seconds": 55,
    },

    # ── CIENCIA & COSMOS (Ambient espacial, eterea, contemplativa) ──
    "ciencia": {
        "pages": [
            "/free-stock-music/mood/atmospheric/",
            "/free-stock-music/mood/ethereal/",
            "/free-stock-music/mood/mystical/",
            "/free-stock-music/mood/hypnotic/",
            "/free-stock-music/tag/space/",
            "/free-stock-music/tag/science/",
            "/free-stock-music/tag/underwater/",
            "/free-stock-music/ambient/",
            "/free-stock-music/atmospheres/",
            "/free-stock-music/new-age/",
            "/free-stock-music/minimalism/",
        ],
        "allow_genres": {
            "ambient", "atmospheres", "electronica", "film score",
            "minimalism", "new age", "dream pop", "drone music",
            "classical", "downtempo", "chillout", "sound elements",
        },
        "max_tracks": 15,
        "min_seconds": 60,
    },

    # ── TECNOLOGIA & IA (Electronica moderna, sintetica, futurista) ──
    "tecnologia": {
        "pages": [
            "/free-stock-music/mood/futuristic/",
            "/free-stock-music/mood/mechanical/",
            "/free-stock-music/tag/technology/",
            "/free-stock-music/electronica/",
            "/free-stock-music/synthwave/",
            "/free-stock-music/synthpop/",
            "/free-stock-music/downtempo/",
        ],
        "allow_genres": {
            "electronica", "synthwave", "synthpop", "edm", "deep house",
            "future bass", "minimalism", "ambient", "film score",
            "downtempo", "chillout", "electro house", "tech house",
            "house", "atmospheres", "dream pop",
        },
        "max_tracks": 15,
        "min_seconds": 60,
    },

    # ── MISTERIOS & ENIGMAS (Suspenso, oscuridad, tension) ──
    "misterio": {
        "pages": [
            "/free-stock-music/mood/eerie/",
            "/free-stock-music/mood/ominous/",
            "/free-stock-music/mood/dark/",
            "/free-stock-music/mood/suspenseful/",
            "/free-stock-music/mood/tension/",
            "/free-stock-music/mood/menacing/",
            "/free-stock-music/mood/dangerous/",
            "/free-stock-music/tag/thriller/",
            "/free-stock-music/tag/mystery/",
            "/free-stock-music/tag/horror/",
            "/free-stock-music/tag/crime/",
            "/free-stock-music/tag/investigation/",
        ],
        "allow_genres": {
            "film score", "ambient", "atmospheres", "drone music",
            "electronica", "classical", "sound elements", "minimalism",
            "orchestral hybrid", "downtempo", "film & orchestral",
        },
        "max_tracks": 15,
        "min_seconds": 55,
    },

    # ── VIAJES & SLOW TRAVEL (Acustica calida, folk, pastoral) ──
    "viajes": {
        "pages": [
            "/free-stock-music/mood/carefree/",
            "/free-stock-music/mood/warm/",
            "/free-stock-music/mood/peaceful/",
            "/free-stock-music/mood/pastoral/",
            "/free-stock-music/mood/serene/",
            "/free-stock-music/mood/graceful/",
            "/free-stock-music/mood/beautiful/",
            "/free-stock-music/tag/travel/",
            "/free-stock-music/tag/landscape/",
            "/free-stock-music/tag/nature/",
            "/free-stock-music/indie-folk/",
            "/free-stock-music/contemporary-folk/",
            "/free-stock-music/easy-listening/",
            "/free-stock-music/bossa-nova/",
        ],
        "allow_genres": {
            "folk", "indie folk", "contemporary folk", "classical",
            "film score", "ambient", "easy listening", "pop",
            "bossa nova", "americana", "jazz", "folk pop", "lounge",
            "folktronica", "new age", "country", "bluegrass",
            "jazz blues", "nu jazz", "swing", "chillout",
        },
        "max_tracks": 15,
        "min_seconds": 60,
    },
}


# ══════════════════════════════════════════════════════════════════════════════
# FUNCIONES DE PARSING
# ══════════════════════════════════════════════════════════════════════════════

def parse_iso_duration(iso_str):
    """Convierte ISO 8601 (PT1M44S, PT3M3S) a segundos."""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_str or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fetch_page(url):
    """Descarga una pagina web con SSL bypass para Windows."""
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, context=SSL_CTX, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def extract_tracks_from_html(html):
    """Extrae items MusicRecording del JSON-LD embebido en la pagina."""
    tracks = []
    pattern = r'<script\s+type="application/ld\+json">(.*?)</script>'
    for match in re.finditer(pattern, html, re.DOTALL):
        try:
            data = json.loads(match.group(1))
            graph = data.get("@graph", [data])
            for item in graph:
                if item.get("@type") == "ItemList":
                    for elem in item.get("itemListElement", []):
                        if elem.get("@type") == "MusicRecording" and elem.get("url"):
                            tracks.append({
                                "name": elem.get("name", "Unknown"),
                                "genre": elem.get("genre", "Unknown"),
                                "artist": elem.get("byArtist", "Unknown"),
                                "duration_iso": elem.get("duration", ""),
                                "duration_sec": parse_iso_duration(elem.get("duration", "")),
                                "url": elem["url"],
                            })
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
    return tracks


def extract_track_id(url):
    """Extrae el ID numerico de una URL de Mixkit (ej: /music/80/80.mp3 -> 80)."""
    m = re.search(r"/music/(\d+)/\d+\.mp3", url)
    return m.group(1) if m else "0"


def sanitize_filename(name):
    """Convierte un nombre de track a un nombre de archivo seguro."""
    name = re.sub(r"[^\w\s-]", "", name).strip()
    name = re.sub(r"\s+", "_", name).lower()
    return name[:50]  # Limitar longitud


# ══════════════════════════════════════════════════════════════════════════════
# MOTOR DE DESCUBRIMIENTO
# ══════════════════════════════════════════════════════════════════════════════

def discover_tracks_for_genre(genre, config):
    """
    Escanea todas las paginas de Mixkit para un genero y devuelve
    tracks unicos filtrados por sub-genero apropiado.
    """
    all_tracks = {}  # URL -> track_info (deduplicacion automatica)
    allowed_genres = {g.lower() for g in config["allow_genres"]}
    min_sec = config.get("min_seconds", 60)

    for page_path in config["pages"]:
        url = MIXKIT_BASE + page_path
        try:
            sys.stdout.write(f"  Escaneando: {page_path} ... ")
            sys.stdout.flush()
            html = fetch_page(url)
            page_tracks = extract_tracks_from_html(html)

            added = 0
            for track in page_tracks:
                # Filtrar por sub-genero apropiado
                if track["genre"].lower() not in allowed_genres:
                    continue
                # Filtrar por duracion minima
                if track["duration_sec"] < min_sec:
                    continue
                # Deduplicar por URL
                if track["url"] not in all_tracks:
                    all_tracks[track["url"]] = track
                    added += 1

            print(f"+{added} pistas (total: {len(all_tracks)})")
            time.sleep(REQUEST_DELAY)

        except Exception as e:
            print(f"Error: {e}")
            continue

    return all_tracks


# ══════════════════════════════════════════════════════════════════════════════
# MOTOR DE DESCARGA
# ══════════════════════════════════════════════════════════════════════════════

def download_tracks_for_genre(genre, tracks, max_tracks=25):
    """
    Descarga tracks a la subcarpeta del genero.
    Solo descarga tracks nuevos (incrementales).
    """
    genre_dir = MUSIC_DIR / genre
    genre_dir.mkdir(parents=True, exist_ok=True)

    existing_files = {f.name for f in genre_dir.glob("*.mp3")}
    existing_ids = set()
    for f in existing_files:
        m = re.search(r"_(\d+)_", f)
        if m:
            existing_ids.add(m.group(1))

    downloaded = []
    skipped = 0
    track_list = list(tracks.values())

    for info in track_list[:max_tracks]:
        track_id = extract_track_id(info["url"])
        safe_name = sanitize_filename(info["name"])
        filename = f"{genre}_{track_id}_{safe_name}.mp3"

        # Verificar si ya existe (por ID o nombre)
        if track_id in existing_ids or filename in existing_files:
            skipped += 1
            downloaded.append({"filename": filename, "status": "exists", **info})
            continue

        dest = genre_dir / filename
        try:
            sys.stdout.write(f"  [{len(downloaded)+1}] {info['name']} ({info['genre']}, {info['duration_iso']})... ")
            sys.stdout.flush()

            req = urllib.request.Request(info["url"], headers=HEADERS)
            with urllib.request.urlopen(req, context=SSL_CTX, timeout=60) as r:
                data = r.read()

            if len(data) < 10000:
                print(f"OMITIDO (solo {len(data)} bytes)")
                continue

            with open(dest, "wb") as f:
                f.write(data)

            size_kb = len(data) // 1024
            print(f"OK ({size_kb} KB)")
            downloaded.append({"filename": filename, "status": "new", **info})
            time.sleep(DOWNLOAD_DELAY)

        except Exception as e:
            print(f"ERROR: {e}")
            continue

    if skipped:
        print(f"  ({skipped} pistas ya existentes, omitidas)")

    return downloaded


# ══════════════════════════════════════════════════════════════════════════════
# FUNCION PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

def download_library(genres=None):
    """
    Descarga la biblioteca musical completa o para generos especificos.
    Es INCREMENTAL: solo descarga pistas que no esten ya en disco.
    """
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)

    # Cargar catalogo existente si existe
    catalog = {}
    if CATALOG_FILE.exists():
        try:
            catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
        except Exception:
            catalog = {}

    target_genres = genres or list(GENRE_CONFIG.keys())

    for genre in target_genres:
        if genre not in GENRE_CONFIG:
            print(f"Genero desconocido: {genre}")
            continue

        config = GENRE_CONFIG[genre]
        max_tracks = config.get("max_tracks", 25)

        print(f"\n{'='*65}")
        print(f"  GENERO: {genre.upper()} (max {max_tracks} pistas)")
        print(f"{'='*65}")

        # Fase 1: Descubrimiento
        print(f"\n[1/2] Descubriendo pistas en Mixkit ({len(config['pages'])} paginas)...")
        tracks = discover_tracks_for_genre(genre, config)
        print(f"\n  TOTAL descubiertas: {len(tracks)} pistas unicas")

        if not tracks:
            print("  Sin pistas encontradas, continuando...")
            continue

        # Fase 2: Descarga
        print(f"\n[2/2] Descargando pistas nuevas (max {max_tracks})...")
        downloaded = download_tracks_for_genre(genre, tracks, max_tracks=max_tracks)

        new_count = sum(1 for d in downloaded if d.get("status") == "new")
        exist_count = sum(1 for d in downloaded if d.get("status") == "exists")
        print(f"\n  Resultado: {new_count} nuevas + {exist_count} existentes = {len(downloaded)} total")

        catalog[genre] = downloaded

    # Guardar catalogo actualizado
    with open(CATALOG_FILE, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    # Resumen final
    print(f"\n{'='*65}")
    print("  RESUMEN DE BIBLIOTECA MUSICAL CURIOBOT")
    print(f"{'='*65}")
    for genre in target_genres:
        if genre in GENRE_CONFIG:
            genre_dir = MUSIC_DIR / genre
            count = len(list(genre_dir.glob("*.mp3"))) if genre_dir.is_dir() else 0
            print(f"  {genre.upper():15s}: {count:3d} pistas en disco")

    total = sum(
        len(list((MUSIC_DIR / g).glob("*.mp3")))
        for g in GENRE_CONFIG
        if (MUSIC_DIR / g).is_dir()
    )
    print(f"  {'TOTAL':15s}: {total:3d} pistas")
    print(f"\n  Catalogo: {CATALOG_FILE}")
    print(f"  Directorio: {MUSIC_DIR}")

    return catalog


def get_library_stats():
    """Devuelve estadisticas de la biblioteca actual."""
    stats = {}
    for genre in GENRE_CONFIG:
        genre_dir = MUSIC_DIR / genre
        if genre_dir.is_dir():
            files = list(genre_dir.glob("*.mp3"))
            stats[genre] = {
                "count": len(files),
                "size_mb": sum(f.stat().st_size for f in files) / (1024 * 1024),
            }
        else:
            stats[genre] = {"count": 0, "size_mb": 0}
    return stats


if __name__ == "__main__":
    # Forzar UTF-8 en Windows
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("=" * 65)
    print("  CURIOBOT - Motor de Descarga de Biblioteca Musical Infinita")
    print("  Fuente: Mixkit.co (Licencia gratuita, sin atribucion)")
    print("=" * 65)

    args = sys.argv[1:]
    download_library(genres=args if args else None)
