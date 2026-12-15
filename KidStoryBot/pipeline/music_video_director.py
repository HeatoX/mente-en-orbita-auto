"""
Módulo 7: Music Video Director — Enjambre Autónomo de Videoclips Musicales y Lyric Videos.
Genera automáticamente producciones audiovisuales completas (16:9 Oficial + 9:16 Short)
adaptando la narrativa visual verso por verso, el ritmo de corte (pacing), la velocidad de
movimiento y el etalonaje según el análisis lírico y musical.

Características Pro v3.0:
1. Dirección Visual Verso a Verso (IA Gemini + Diccionario Semántico Extendido): Traduce cada línea
   de cualquier canción presente o futura a escenas visuales específicas en inglés.
2. Karaoke Progresivo Palabra por Palabra (\\kf en ASS): Cada palabra del verso se ilumina en
   dorado/color de acento en tiempo real a medida que el cantante la pronuncia.
3. Impacto Visual en el Coro (Warm Sun-Flash + Zoom Punch + Brillo): Detecta automáticamente la
   entrada de cada estribillo aplicando un destello cálido de luz y mayor energía visual.
4. Espectro de Onda Acústica Dorada en Tiempo Real (FFmpeg showwaves): Onda de audio elegante
   en la parte inferior que vibra al ritmo del bajo y la guitarra de la canción.
5. Autocorrección de Subtítulos con 5_LETRA_COMPLETA.txt y Registro Global Anti-Repetición.
6. Codificación universal H.264 Baseline Level 4.0 (0 B-frames, yuv420p, +faststart).
"""

import difflib
import json
import logging
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Any, List, Optional, Set, Tuple

logger = logging.getLogger("MusicVideoDirector")

try:
    import config
except ImportError:
    ROOT_DIR = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(ROOT_DIR))
    import config

DEFAULT_MUSIC_BASE_DIR = Path(r"C:\Users\PABLO\Desktop\Banda Msuical\musica para subir a youtube")

# Tamaños en bytes de clips antiguos ("Sabor a Calma") bloqueados permanentemente para evitar repetición
BANNED_FILE_SIZES: Set[int] = {
    5238779, 5286114, 68134517, 5508288, 6261996, 13474726, 10628002,
    349985567, 98447926, 32423736, 102350133, 32738011, 41854030, 94710615, 92544419
}

# Palabras discordantes para ambientes cálidos/tropicales (evita lagos fríos de pinos o nieve)
COLD_OR_OFFTHEME_WORDS: Set[str] = {
    "winter", "snow", "snowy", "ice", "icy", "pine", "pines", "conifer", "fir",
    "spruce", "alps", "alpine", "glacier", "cold", "freezing", "blizzard", "autumn",
    "hospital", "doctor", "medicine", "pill", "pills", "clinic", "surgery", "cemetery",
    "funeral", "crying", "sadness", "depression", "office", "corporate", "factory"
}

# Presets de color grading cinemático
COLOR_GRADE_PRESETS: Dict[str, str] = {
    "golden_tropics": "eq=contrast=1.14:brightness=0.03:saturation=1.28,colorbalance=rs=0.06:gs=0.02:bs=-0.05:rh=0.06:gh=0.03:bh=-0.04,unsharp=3:3:0.5:3:3:0.0",
    "warm_film": "eq=contrast=1.15:brightness=0.02:saturation=1.20,colorbalance=rs=0.08:gs=0.03:bs=-0.04:rh=0.06:gh=0.02:bh=-0.03,unsharp=3:3:0.5:3:3:0.0",
    "cool_nordic": "eq=contrast=1.12:brightness=0.01:saturation=1.05,colorbalance=rs=-0.04:gs=0.01:bs=0.06:rh=-0.03:gh=0.01:bh=0.05,unsharp=3:3:0.5:3:3:0.0",
    "moody_cinematic": "eq=contrast=1.18:brightness=-0.01:saturation=1.15,colorbalance=rs=0.04:gs=0.01:bs=-0.03:rh=0.04:gh=0.01:bh=-0.03,unsharp=3:3:0.5:3:3:0.0",
    "neon_vibrant": "eq=contrast=1.22:brightness=0.02:saturation=1.35,colorbalance=rs=0.05:gs=0.02:bs=0.05:rh=0.05:gh=0.01:bh=0.05,unsharp=3:3:0.5:3:3:0.0",
    "vintage_polaroid": "eq=contrast=1.10:brightness=0.04:saturation=1.18,colorbalance=rs=0.07:gs=0.04:bs=-0.02:rh=0.05:gh=0.03:bh=-0.02,unsharp=3:3:0.5:3:3:0.0",
}

# Mapa estricto de países y gentilicios para rechazar mezclas culturales erróneas
WORLD_COUNTRIES_MAP: Dict[str, Set[str]] = {
    "venezuela": {"venezuela", "venezuelan", "venezolano", "venezolana", "caracas", "maiquetia", "avila", "morrocoy", "maracaibo", "valencia"},
    "colombia": {"colombia", "colombian", "colombiano", "colombiana", "bogota", "medellin", "cali", "cartagena"},
    "ecuador": {"ecuador", "ecuadorian", "ecuatoriano", "ecuatoriana", "quito", "guayaquil"},
    "argentina": {"argentina", "argentine", "argentino", "argentina", "buenos aires", "tango"},
    "chile": {"chile", "chilean", "chileno", "santiago"},
    "peru": {"peru", "peruvian", "peruano", "lima", "machu picchu"},
    "brazil": {"brazil", "brazilian", "brasil", "rio de janeiro", "sao paulo", "belo horizonte"},
    "panama": {"panama", "panamanian"},
    "mexico": {"mexico", "mexican", "mexicano", "mariachi", "tacos"},
    "france": {"france", "french", "francia", "paris"},
    "spain": {"spain", "spanish", "españa", "madrid", "barcelona"},
    "usa": {"usa", "american", "united states", "new york"},
    "india": {"india", "indian", "karnataka", "shiva", "tiranga"},
    "china": {"china", "chinese", "shanghai"},
    "japan": {"japan", "japanese", "tokyo", "shibuya"},
}

IRRELEVANT_FLAG_TERMS: Set[str] = {"pride", "rainbow", "lgbt", "lgbtq", "transgender", "queer", "gay"}

# Perfiles de Estilo Visual y Temático según la Lírica
LYRICAL_THEMES = {
    "VENEZUELA_RETORNO_PATRIA": {
        "name": "Venezuela: Retorno, Emoción & Tierra Criolla",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   REGRESO A CASA",
        "cultural_context": "Venezuelan migrants returning home to Venezuela. Emotional homecoming at Maiquetía Airport, Venezuelan flags, Venezuelan beaches (Los Roques, Caribbean coast), authentic food (arepas, empanadas, café colado), and intense joy of family reunion.",
        "keywords": [
            "venezuela", "venezolano", "venezolana", "venezolanos", "venezolanas",
            "maiquetia", "maquetia", "maiquetía", "cruz-diez", "cruz diez",
            "avila", "ávila", "caracas", "maracaibo", "barquisimeto", "valencia",
            "guayana", "los roques", "morrocoy", "margarita", "choroni", "choroní",
            "arepa", "arepas", "empanada", "empanadas", "cazon", "cazón", "maleta",
            "maletas", "aeropuerto", "aterrice", "aterricé", "vuelo", "inmigrante",
            "inmigrantes", "migrante", "migrantes", "diaspora", "diáspora",
            "bandera", "tricolor", "cuatro", "cuatro venezolano", "papelon", "papelón",
            "reencuentro", "viejita", "mama", "mamá", "regresar", "volver",
            "patria", "tierra bendita", "frontera", "abrazo", "lagrimas de alegria",
            "por fin en casa", "extranjero"
        ],
        "grade": (
            "eq=contrast=1.15:brightness=0.02:saturation=1.28,"
            "colorbalance=rs=0.06:gs=0.02:bs=-0.04:rh=0.06:gh=0.03:bh=-0.04,"
            "unsharp=3:3:0.5:3:3:0.0"
        ),
        "speed_factor": 0.84,
        "max_cut_sec": 3.8,
        "accent_color_ass": r"&H0000D7FF&",  # Amarillo tricolor venezolano (#FFD700)
        "wave_hex": "0xFFD700",
        "flash_hex": "0xFFEAA7",
        "time_of_day": "daytime_sunny",
        "blocked_words": ["nightclub", "snow", "winter", "neon_cyberpunk"],
        "intro_queries": [
            "Venezuelan flag waving in bright sky",
            "Venezuela beach turquoise aerial",
            "emotional airport arrival embrace tears of joy",
            "Caracas city skyline green mountains sunny",
            "family running to hug airport arrival",
            "golden empanadas street food close up"
        ],
        "broll_pool": [
            "Venezuela flag waving slow motion",
            "Venezuelan flag held by proud person",
            "Los Roques Venezuela crystal clear beach aerial",
            "emotional airport reunion hug crying tears of joy",
            "latin family embrace welcoming daughter son airport",
            "traveler dropping suitcase hugging mother airport",
            "Caracas green mountain valley sunny morning",
            "arepas cooking on hot griddle close up",
            "crispy golden empanadas fried street food",
            "pouring traditional black coffee morning sun",
            "tropical Caribbean sea waves golden hour coast",
            "happy friends jumping laughing welcoming home banner",
            "person smiling tear of joy emotional reunion",
            "traditional latin acoustic guitar strumming close up",
            "tropical coastal palms road scenic drive sunny",
            "hands holding Venezuelan flag proud sunshine"
        ]
    },
    "TROPICAL_COASTAL": {
        "name": "Tropi-Pop Soleado, Playa & Feel-Good",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   TROPI-POP ACÚSTICO",
        "keywords": [
            "mar", "playa", "sol", "brisa", "brisita", "arena", "ola", "olas", "malecon", "malecón",
            "vitamina", "vitamina sol", "descalzos", "descalzo", "cafe", "café", "cafecito", "riquito",
            "ukelele", "atardecer", "amanecer", "verano", "costa", "orilla", "muelle", "mandarina",
            "papelon", "papelón", "limon", "limón", "calor", "hielito", "termo", "sal",
            "viento", "tibio", "tibia", "palmeras", "sabor", "bendicion", "bendición", "sonreir",
            "sonreír", "sonrisa", "feliz"
        ],
        "grade": (
            "eq=contrast=1.14:brightness=0.03:saturation=1.28,"
            "colorbalance=rs=0.06:gs=0.02:bs=-0.05:rh=0.06:gh=0.03:bh=-0.04,"
            "unsharp=3:3:0.5:3:3:0.0"
        ),
        "speed_factor": 0.85,  # Movimiento natural fluido sin consumir excesivo metraje fuente
        "max_cut_sec": 3.8,    # Corte máximo de 3.8s (0% bucle garantizado con clips >= 6s)
        "accent_color_ass": r"&H0082E0FF&",  # Dorado cálido / Amber (#FFE082)
        "wave_hex": "0xFFE082",
        "flash_hex": "0xFFF0B5",
        "time_of_day": "daytime_sunny",
        "blocked_words": ["nightclub", "neon", "midnight", "rainy", "thunderstorm"],
        "intro_queries": [
            "tropical beach sunrise palm trees golden sun",
            "playing acoustic guitar sunny beach morning",
            "happy woman smiling bright summer sunshine beach",
            "aerial turquoise ocean waves sandy coast",
            "walking barefoot on warm sandy beach sunset",
            "palm fronds swaying against golden summer sky"
        ],
        "broll_pool": [
            "friends dancing sunny tropical beach party",
            "happy woman laughing bright sunshine outdoors",
            "couple dancing barefoot sandy beach waves",
            "convertible car summer road trip sunny coast",
            "pouring hot coffee morning sunlight balcony",
            "woman opening window curtains morning sunshine",
            "couple holding hands running sunny beach",
            "playing acoustic guitar singing sunny beach",
            "carefree girl riding bicycle palm trees street",
            "turquoise ocean waves tropical island aerial",
            "friends cheering jumping summer beach sun",
            "watering colorful garden flowers bright sun",
            "white fabric blowing sunny summer breeze",
            "hands heart shape bright golden sun sky",
            "colorful tropical street dancing sunshine",
            "sunset over calm caribbean sea boardwalk",
            "musician strumming spanish guitar golden hour",
            "smiling couple walking coastal promenade sunset",
            "fresh tropical fruit drinks beach table sun",
            "gentle ocean waves kissing sandy shore sunset",
            "young woman spinning happy on sunny beach",
            "friends laughing together outdoor terrace sun",
            "golden sunbeams through coconut palm trees",
            "peaceful wooden pier over turquoise lagoon",
            "acoustic guitar close up warm sunset light"
        ]
    },
    "BOHEMIAN_NIGHT_CANDLES": {
        "name": "Noche Bohemia, Velas & Acústico de Barrio",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   SESIÓN ACÚSTICA BOHEMIA",
        "keywords": [
            "vela", "velas", "vereda", "cuadra", "fosforo", "fósforo", "apago", "apagó",
            "luciernaga", "luciérnagas", "luna", "farol", "barrio", "domino", "dominó",
            "abuela", "ventilador", "planta", "cantar", "noche tibia", "bohemia", "fogata",
            "terraza", "canto mal", "te canto mal", "desafinando", "gallo", "acordes chuecos",
            "repertorio", "segunda voz", "gato negro", "noche de amigos"
        ],
        "grade": (
            "eq=contrast=1.16:brightness=0.01:saturation=1.20,"
            "colorbalance=rs=0.08:gs=0.03:bs=-0.06:rh=0.07:gh=0.02:bh=-0.05,"
            "unsharp=3:3:0.5:3:3:0.0"
        ),
        "speed_factor": 0.86,
        "max_cut_sec": 3.8,
        "accent_color_ass": r"&H0066CCFF&",  # Luz de vela dorada/naranja cálido (#FFCC66)
        "wave_hex": "0xFFCC66",
        "flash_hex": "0xFFD98E",
        "time_of_day": "night_candles",
        "blocked_words": [
            "sunny", "sunshine", "sunlight", "sunlit", "bright sun", "daylight", "daytime",
            "morning", "noon", "blue sky", "bikini", "beach party", "surf"
        ],
        "intro_queries": [
            "warm glowing candles night dark bokeh",
            "playing acoustic guitar night warm candlelight",
            "friends gathered around candles night street",
            "vintage lanterns glowing warm evening courtyard",
            "close up acoustic guitar strings warm night light",
            "moonlight over quiet neighborhood street night"
        ],
        "broll_pool": [
            "lighting match flame dark night close up",
            "glowing candles warm light night bokeh",
            "playing acoustic guitar night warm light",
            "friends laughing talking night warm lights",
            "fireflies glowing magical night summer",
            "full moon night sky glowing clouds",
            "older couple smiling warm evening light",
            "people singing together night campfire candles",
            "hands playing dominoes table night warm light",
            "cozy neighborhood street night warm lanterns",
            "couple dancing slowly under warm string lights night",
            "wax candles flickering warm golden glow dark",
            "musician playing guitar by candlelight night",
            "friends clinking glasses warm evening patio lights",
            "starry night sky over calm ocean water",
            "warm amber street lamp glowing at night",
            "smiling woman in warm candlelight bokeh",
            "acoustic jam session friends night terrace"
        ]
    },
    "PUNK_ROCK_SKATE": {
        "name": "Pop-Punk, Skate & Rock Urbano",
        "subtitle_tag": "OFFICIAL MUSIC VIDEO   •   POP-PUNK & SKATE ROCK",
        "keywords": [
            "skate", "skater", "moshpit", "calle", "tokyo", "rampa", "fuego", "grito",
            "rebelde", "amplificador", "bateria", "batería", "guitarra electrica", "eléctrica",
            "ruido", "romper", "velocidad", "concierto", "graffiti", "distorsion",
            "distorsión", "park", "kaiju", "punk", "rock", "salto", "rampage", "detonate",
            "outcast", "burnout", "crash", "hoodie", "rebellion"
        ],
        "grade": (
            "eq=contrast=1.28:brightness=-0.02:saturation=0.95,"
            "curves=blue='0/0 0.5/0.56 1/1':red='0/0 0.5/0.46 1/0.95',"
            "unsharp=3:3:0.7:3:3:0.0"
        ),
        "speed_factor": 0.72,
        "max_cut_sec": 3.5,
        "accent_color_ass": r"&H0000FFCC&",  # Verde lima / Amarillo punk (#CCFF00)
        "wave_hex": "0xCCFF00",
        "flash_hex": "0xE6FF66",
        "time_of_day": "night_urban",
        "blocked_words": ["bikini", "candlelight", "wedding", "spa"],
        "intro_queries": [
            "electric guitar close up rock concert lights",
            "skateboarder jumping ramp urban skatepark",
            "drummer playing drums energetic rock band"
        ],
        "broll_pool": [
            "skateboard trick street urban fast", "urban night city neon lights traffic",
            "electric guitar close up concert stage", "skater jumping ramp skatepark",
            "rock concert crowd jumping energetic", "graffiti alley city rebel youth",
            "friends running night street city neon", "skateboarding urban downtown stairs",
            "drummer playing drums dynamic concert", "neon city traffic night hyperlapse",
            "rock band performing stage lights", "electric guitar amplifier rock"
        ]
    },
    "INDIE_MELANCHOLY": {
        "name": "Indie Melancólico & Noche Lluviosa",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   INDIE & NOCHE ALTERNATIVA",
        "keywords": [
            "lluvia", "frio", "frío", "sombra", "adios", "adiós", "recuerdo", "silencio",
            "vacio", "vacío", "lagrimas", "lágrimas", "soledad", "olvidar", "gris",
            "cristal", "distancia", "perder", "oscuridad", "ghost", "shattered", "fractured"
        ],
        "grade": (
            "eq=contrast=1.16:brightness=-0.03:saturation=0.86,"
            "curves=blue='0/0 0.5/0.58 1/1':red='0/0 0.5/0.42 1/0.92',"
            "vignette=angle=PI/4.5"
        ),
        "speed_factor": 0.85,
        "max_cut_sec": 4.5,
        "accent_color_ass": r"&H00FFD880&",  # Cian celeste suave (#80D8FF)
        "wave_hex": "0x80D8FF",
        "flash_hex": "0xB3E8FF",
        "time_of_day": "night_rain",
        "blocked_words": ["sunny", "sunshine", "bikini", "beach party", "bright sun"],
        "intro_queries": [
            "rain drops on window night city lights",
            "lonely person walking rainy street night",
            "coffee cup by rainy window moody"
        ],
        "broll_pool": [
            "rain on window car night lights", "moody street neon rain reflection",
            "solitary walk foggy street dusk", "coffee shop window rain bokeh",
            "person looking out rainy window night", "twilight clouds dark moody ocean",
            "empty street wet asphalt night neon", "calm rain drops water puddles"
        ]
    },
    "POP_ROMANTIC": {
        "name": "Pop Romántico & Emocional",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   POP ROMÁNTICO ACÚSTICO",
        "keywords": [
            "amor", "beso", "besito", "corazon", "corazón", "mirada", "ojos", "piel", "bailar",
            "juntos", "siempre", "te quiero", "abrazar", "abrazo", "cariño"
        ],
        "grade": (
            "eq=contrast=1.12:brightness=0.03:saturation=1.22,"
            "colorbalance=rs=0.05:gs=0.01:bs=-0.03:rh=0.05:gh=0.02:bh=-0.02"
        ),
        "speed_factor": 0.80,
        "max_cut_sec": 4.2,
        "accent_color_ass": r"&H00AB80FF&",  # Rosa Coral (#FF80AB)
        "wave_hex": "0xFF80AB",
        "flash_hex": "0xFFB3CC",
        "time_of_day": "golden_hour",
        "blocked_words": ["nightclub", "neon", "thunderstorm"],
        "intro_queries": [
            "romantic couple holding hands golden hour",
            "smiling woman looking at camera sunlight",
            "couple dancing sunset beach warm light"
        ],
        "broll_pool": [
            "couple holding hands beach sunset", "romantic walk golden hour couple",
            "warm fairy lights bokeh celebration", "smiling woman looking sunset beach",
            "couple dancing golden hour park", "sunset couple silhouette embrace"
        ]
    },
    "WARM_RAIN_ROMANCE": {
        "name": "Lluvia Cálida & Romance Urbano",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   ACÚSTICO BAJO LA LLUVIA",
        "keywords": [
            "paraguas", "lluvia", "aguacero", "chaparron", "chaparrón", "tormenta",
            "mojarse", "charco", "goteras", "pavimento", "mojado", "llovizna",
            "hombro pegado", "quita el frio", "quita el frío"
        ],
        "grade": (
            "eq=contrast=1.14:brightness=0.01:saturation=1.12,"
            "colorbalance=rs=0.04:gs=0.02:bs=0.01:rh=0.04:gh=0.01:bh=-0.01,"
            "unsharp=3:3:0.4:3:3:0.0"
        ),
        "speed_factor": 0.84,
        "max_cut_sec": 3.8,
        "accent_color_ass": r"&H00FFBF80&",  # Naranja cálido suave (#80BFFF)
        "wave_hex": "0x80BFFF",
        "flash_hex": "0xB3D9FF",
        "time_of_day": "rain_warm",
        "blocked_words": ["sunny", "beach", "bikini", "surf", "desert", "blue sky", "bright sun"],
        "intro_queries": [
            "rain drops falling warm city street lights",
            "acoustic guitar player warm rainy cafe window",
            "couple sharing red umbrella walking rainy street",
            "warm street lights reflecting wet pavement rain",
            "cozy coffee shop window rainy afternoon bokeh",
            "rain drops on warm window glass close up"
        ],
        "broll_pool": [
            "romantic couple sharing umbrella walking warm rain",
            "couple laughing under umbrella rainy city street",
            "rain drops falling on red umbrella warm street lights",
            "happy couple hugging under umbrella rainy afternoon",
            "coffee cup by rainy window warm cafe bokeh",
            "wet pavement reflecting warm golden street lights rain",
            "rain falling on cobblestone street warm evening",
            "hands holding warm drink rainy window view",
            "couple dancing slowly in warm summer rain",
            "person looking out rainy window smile warm light",
            "warm cafe interior rainy day cozy atmosphere",
            "rain drops sliding down glass warm bokeh",
            "acoustic guitar by rainy window warm afternoon",
            "umbrella close up rain drops warm glow",
            "couple walking hand in hand rainy evening city"
        ]
    },
    "NEIGHBORHOOD_BALCONY_SUN": {
        "name": "Barrio Soleado, Balcones & Patio Acústico",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   ACÚSTICO DE BARRIO",
        "keywords": [
            "vecina", "vecino", "tercer piso", "balcon", "balcón", "sabanas", "sábanas",
            "ropa tendida", "ropa secando", "portal", "escaleras", "escalones",
            "cuatro acordes", "jardin", "jardín", "patio", "maceta", "flores",
            "riega", "portero", "cuadra nos pide", "perrito", "orejita", "patitas",
            "panaderia", "panadería", "callejon", "callejón", "se llama lunes", "lunes",
            "mango verde", "mango con sal", "carrito blanco", "bicicleta", "recreo"
        ],
        "grade": (
            "eq=contrast=1.14:brightness=0.04:saturation=1.18,"
            "colorbalance=rs=0.04:gs=0.02:bs=-0.02:rh=0.04:gh=0.02:bh=-0.01"
        ),
        "speed_factor": 0.84,
        "max_cut_sec": 3.8,
        "accent_color_ass": r"&H0066E0FF&",  # Amarillo / Ámbar claro (#FFE066)
        "wave_hex": "0xFFE066",
        "flash_hex": "0xFFEA8A",
        "time_of_day": "daytime_urban",
        "blocked_words": ["ocean", "surf", "bikini", "scuba", "underwater"],
        "intro_queries": [
            "man playing acoustic guitar sunny courtyard garden",
            "sunny apartment balcony flowers colorful morning",
            "white linen sheets hanging balcony sunny breeze",
            "colorful sunny neighborhood street latin houses",
            "smiling woman watering flowers sunny balcony",
            "friends greeting each other sunny residential street"
        ],
        "broll_pool": [
            "white linen sheets hanging balcony sunny breeze",
            "smiling woman on sunny apartment balcony flowers",
            "man playing acoustic guitar sunny courtyard garden",
            "neighbors smiling waving from sunny balcony",
            "colorful sunny colonial houses latin street",
            "woman watering colorful flowers sunny garden terrace",
            "clothes drying on balcony sunny neighborhood",
            "friends chatting staircase sunny apartment building",
            "acoustic guitar serenade sunny courtyard afternoon",
            "happy woman opening window morning colorful street",
            "sunny patio table coffee flowers afternoon",
            "walking through colorful latin neighborhood sunny day",
            "couple laughing sunny rooftop terrace city",
            "children playing sunny residential courtyard afternoon",
            "musician singing at doorstep sunny afternoon"
        ]
    },
    "COZY_HOME_NOSTALGIA": {
        "name": "Hogar Cálido, Cocina & Nostalgia Familiar",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   ACÚSTICO HOGAREÑO",
        "keywords": [
            "abuela", "radio de madera", "aparador", "cocina", "pan recien", "pan recién",
            "delantal", "sesenta anos", "sesenta años", "viejo", "bailar asi", "bailar así",
            "abuelo", "arroz", "ventana abierta", "olor a pan", "mama", "mamá", "primer sueldo",
            "sueldo", "quincena", "sobre de manila", "taller", "vitrina", "madre", "mi mama", "mi mamá"
        ],
        "grade": (
            "eq=contrast=1.10:brightness=0.04:saturation=1.16,"
            "colorbalance=rs=0.06:gs=0.03:bs=-0.04:rh=0.05:gh=0.02:bh=-0.03"
        ),
        "speed_factor": 0.86,
        "max_cut_sec": 4.0,
        "accent_color_ass": r"&H0055AAFF&",  # Dorado cálido intenso (#FFAA55)
        "wave_hex": "0xFFAA55",
        "flash_hex": "0xFFCC88",
        "time_of_day": "warm_interior",
        "blocked_words": ["ocean", "beach", "bikini", "surf", "surfing", "scuba", "underwater", "nightclub"],
        "intro_queries": [
            "vintage wooden radio warm golden afternoon light",
            "grandmother smiling warm sunlit kitchen baking bread",
            "acoustic guitar by sunny window warm living room",
            "hands kneading bread dough warm kitchen sunlight",
            "cozy kitchen morning sunlight coffee steam window",
            "elderly couple dancing slowly warm living room"
        ],
        "broll_pool": [
            "grandmother smiling warm sunlit kitchen baking bread",
            "vintage wooden radio warm golden afternoon light",
            "older woman dancing happily in cozy warm kitchen",
            "elderly couple dancing slowly warm living room afternoon",
            "hands kneading bread dough warm kitchen sunlight",
            "old family photos warm afternoon light nostalgia",
            "cozy kitchen morning sunlight coffee steam window",
            "warm sunlight streaming through kitchen window curtains",
            "acoustic guitar by sunny window warm living room",
            "grandmother hugging grandchild warm kitchen afternoon",
            "fresh baked bread on table warm rustic kitchen",
            "vintage vinyl record player warm afternoon light",
            "pouring coffee warm morning rustic kitchen window",
            "happy elderly woman singing in warm kitchen",
            "sunlit living room wooden furniture warm afternoon"
        ]
    },
    "SUNSET_ROAD_POSTCARD": {
        "name": "Carretera al Atardecer & Postal Costera",
        "subtitle_tag": "VIDEOCLIP OFICIAL   •   ACÚSTICO EN RUTA",
        "keywords": [
            "postal", "muelle", "faro", "estampilla", "puerto", "bus de las seis",
            "autobus", "autobús", "ventanilla", "chofer", "parada", "estacion", "estación",
            "mudanza", "cajas", "cinta de embalar", "colchon", "colchón", "vinilo",
            "carretera", "camino"
        ],
        "grade": (
            "eq=contrast=1.14:brightness=0.02:saturation=1.20,"
            "colorbalance=rs=0.06:gs=0.03:bs=-0.04:rh=0.06:gh=0.02:bh=-0.03"
        ),
        "speed_factor": 0.83,
        "max_cut_sec": 4.0,
        "accent_color_ass": r"&H0055CCFF&",  # Dorado atardecer (#FFCC55)
        "wave_hex": "0xFFCC55",
        "flash_hex": "0xFFDD88",
        "time_of_day": "golden_hour",
        "blocked_words": ["nightclub", "neon", "dark", "midnight"],
        "intro_queries": [
            "scenic coastal road sunset golden hour aerial",
            "passenger looking out bus window golden hour city",
            "wooden pier overlooking calm ocean sunset golden",
            "vintage car driving coastal highway sunset warm",
            "lighthouse golden hour ocean waves warm light",
            "acoustic guitar sunset pier overlooking ocean"
        ],
        "broll_pool": [
            "wooden pier overlooking calm turquoise ocean sunset",
            "writing postcard at sunny coastal cafe table",
            "scenic coastal lighthouse golden hour ocean waves",
            "passenger looking out bus window golden hour city",
            "city bus driving warm afternoon street lights",
            "vintage car driving coastal highway golden hour",
            "happy young couple unpacking cardboard boxes new home",
            "couple eating pizza sitting on floor laughing",
            "vintage vinyl records spinning warm sunlit room",
            "scenic road trip aerial coastal highway sunset",
            "woman looking at ocean from wooden pier sunset",
            "ferry boat crossing calm water golden hour",
            "acoustic guitar sunset pier overlooking ocean calm",
            "walking along coastal path golden hour warm breeze",
            "sunset silhouette dock fishing boat calm water"
        ]
    }
}

# ── Palabras Prohibidas por Contexto Horario/Climático del Tema ──
# Evita que un plano diurno de playa aparezca en una canción nocturna o de lluvia
THEME_BLOCKED_WORDS: Dict[str, Set[str]] = {}
for _tk, _td in LYRICAL_THEMES.items():
    THEME_BLOCKED_WORDS[_tk] = set(_td.get("blocked_words", []))


# Frases negativas que los buscadores de stock ignoran (devuelven justo el objeto negado)
NEGATION_QUERY_RE = re.compile(r"\b(without|ignoring|not|no|never|away from|instead of|absence)\b", re.IGNORECASE)


def contains_blocked_word(text: str, blocked) -> bool:
    """
    Comprueba palabras bloqueadas por PALABRA COMPLETA (admite plural 's'/'es'),
    tratando guiones/underscores de los slugs de Pexels como separadores.
    Evita falsos positivos como 'surf' en 'surface' o 'noon' en 'afternoon'.
    """
    if not text or not blocked:
        return False
    norm = " " + re.sub(r"[^a-z0-9]+", " ", text.lower()) + " "
    for bw in blocked:
        bw_norm = re.sub(r"[^a-z0-9]+", " ", str(bw).lower()).strip()
        if bw_norm and re.search(r"\b" + re.escape(bw_norm) + r"(?:s|es)?\b", norm):
            return True
    return False

# Diccionario Semántico Extendido Verso-a-Escena
VERSE_VISUAL_RULES: List[Tuple[List[str], List[str]]] = [
    (["alarma", "celular", "despertar", "desperto el calor"], [
        "woman waking up morning sunlight bed",
        "hand turning off phone alarm morning bed",
        "waking up stretching sunny morning bedroom"
    ]),
    (["ventana", "respirar", "abri la ventana", "cortina"], [
        "woman opening window curtains morning sunshine",
        "breathing fresh air sunny morning window",
        "bright morning sunlight streaming through window"
    ]),
    (["cafetera", "cafe", "cafecito", "colado", "huele rico", "tacita", "humo sube"], [
        "pouring hot coffee morning sunlight steam",
        "woman drinking coffee sunny morning smile",
        "fresh morning coffee cup golden sunlight",
        "steaming cup of coffee warm morning light",
        "barista pouring hot espresso coffee steam"
    ]),
    (["buenos dias", "mi gente", "hermano"], [
        "happy friends greeting smiling sunny morning",
        "smiling people waving hello sunny street",
        "cheerful friends laughing together morning sun"
    ]),
    (["sol en la cara", "besito", "mejillas", "sol dandote", "risa dulce", "miel"], [
        "golden sunlight on happy woman face smiling",
        "sun rays shining on smiling girl outdoors",
        "happy woman closing eyes enjoying warm sunshine"
    ]),
    (["ropa tendida", "bailando en el viento", "cara hacia el viento", "viento"], [
        "white linen fabric blowing in sunny wind",
        "woman in summer dress spinning in breeze",
        "happy woman feeling ocean breeze hair blowing"
    ]),
    (["millones", "bien me siento", "necesita poco", "volverse loco", "revivir", "no pido oro", "fortuna"], [
        "carefree happy woman arms wide open sunshine",
        "happy friends jumping laughing summer sunshine",
        "joyful woman spinning laughing outdoors sun",
        "friends celebrating having fun sunny day"
    ]),
    (["dame dame", "vitamina sol", "vitamina", "alegría que llena", "alegria"], [
        "friends dancing sunny tropical beach party",
        "happy people jumping celebrating sunny beach",
        "convertible car summer road trip sunny coast",
        "couple running into turquoise ocean sunshine",
        "young woman dancing in bright summer sun",
        "friends cheering dancing beach golden hour"
    ]),
    (["papelon con limon", "hielito", "termo", "trago bien frio", "para esta calor"], [
        "pouring cold lemonade with ice cubes sunny beach",
        "refreshing cold lemon drink with ice summer sun",
        "friends clinking cold tropical drinks beach sunshine",
        "squeezing fresh lemon into cold icy drink sun"
    ]),
    (["beso se cura", "con tu beso"], [
        "romantic couple kissing sunny tropical beach",
        "happy couple embracing kissing golden hour sun"
    ]),
    (["ojos el agua", "en tus ojos"], [
        "close up beautiful woman eyes sparkling sunlight",
        "smiling woman looking at camera turquoise ocean"
    ]),
    (["pisa el pedal", "sube la musica"], [
        "convertible car driving sunny coastal highway",
        "friends singing in car summer road trip sun"
    ]),
    (["sonrisa", "sonreir", "cura el corazon", "pone bonito"], [
        "close up radiant girl laughing bright sunshine",
        "happy woman big smile golden sunlight",
        "couple laughing together sunny beach"
    ]),
    (["brisita", "brisa tibia", "mano en la mia", "mano en mi mano", "tu mano"], [
        "couple holding hands walking sunny tropical beach",
        "close up couple holding hands beach sunshine",
        "palm trees swaying sunny ocean breeze"
    ]),
    (["bailando descalzos", "bailando en la arena", "descalzos", "nacer el dia"], [
        "couple dancing barefoot on sandy beach sun",
        "barefoot feet dancing splashing beach waves",
        "friends dancing barefoot tropical beach morning"
    ]),
    (["olas rompiendo", "orilla", "mar nos llama", "vamonos pa la playa", "sol y con sal"], [
        "turquoise ocean waves breaking sandy beach sun",
        "aerial tropical beach turquoise waves palm trees",
        "couple running into sunny ocean waves beach"
    ]),
    (["reloj olvidado", "sin prisa", "no hay que correr", "vamos despacio"], [
        "carefree woman relaxing hammock tropical beach",
        "couple strolling slowly sunny palm boardwalk"
    ]),
    (["se apago la cuadra", "fosforo", "velas en la vereda", "vela"], [
        "lighting match flame in dark close up",
        "glowing candles warm candlelight night bokeh",
        "hands lighting candles warm evening glow",
        "many glowing candles night warm atmosphere"
    ]),
    (["domino", "hielo y domino"], [
        "friends playing board game night warm light laughing",
        "people gathered around table night warm lantern"
    ]),
    (["luciernagas", "niño cuenta"], [
        "magical glowing fireflies warm summer night",
        "golden bokeh lights floating night garden"
    ]),
    (["abuela", "viejo amor"], [
        "happy elderly couple smiling warm light",
        "grandmother smiling warm candlelight evening"
    ]),
    (["perro", "ladra a la luna", "luna es el farol", "luz de la luna"], [
        "bright full moon glowing in night sky clouds",
        "cute dog looking up evening warm light",
        "moonlight reflecting over calm night ocean"
    ]),
    (["bendicion", "tengo a vos", "hace falta nada", "nunca este amor"], [
        "happy couple hugging spinning sunny beach",
        "romantic couple laughing tropical beach sun",
        "aerial turquoise tropical beach palm trees sun"
    ]),
    (["caminar", "vereda", "malecon"], [
        "happy woman walking sunny palm tree street",
        "couple strolling sunny coastal boardwalk sea",
        "walking down colorful sunny street summer"
    ]),
    (["nubes", "dios quiera", "cielo"], [
        "bright blue summer sky fluffy white clouds sun",
        "sunbeams shining through white clouds blue sky",
        "looking up at tropical palm trees blue sky sun"
    ]),
    (["vecino", "riega", "flores"], [
        "watering colorful garden flowers bright sunshine",
        "blooming colorful tropical flowers sunlight",
        "woman smiling with colorful flowers sunny garden"
    ]),
    (["cantarle", "mundo", "mil amores", "quedo a cantar", "barrio entero canto", "guitarra"], [
        "musician playing acoustic guitar singing sunshine",
        "happy friends singing playing guitar together",
        "young man playing acoustic guitar outdoors"
    ]),
    (["problemas", "buzon"], [
        "carefree woman riding bicycle sunny palm street",
        "friends skateboarding sunny coastal boardwalk",
        "happy person cruising sunny beach road"
    ]),
    (["tristeza", "callejon", "toda pena"], [
        "woman dancing in colorful vibrant sunny street",
        "happy friends walking colorful colonial street sun",
        "joyful dancer colorful tropical town sunshine"
    ]),
    (["medicina", "pastilla", "sabor", "celebramos"], [
        "friends dancing outdoor summer fiesta sunshine",
        "people cheering laughing tropical beach party",
        "energetic outdoor dance party bright sun"
    ]),
    (["sol en el corazon", "poquito de sol"], [
        "hands making heart shape against bright sun",
        "silhouette hands heart golden sun sky",
        "couple holding hands golden sun flare beach"
    ]),
    (["la-ra-la", "lara", "suavecito"], [
        "friends dancing sunset beach golden hour",
        "golden sun shining over turquoise ocean waves",
        "happy couple dancing tropical sunset beach"
    ]),
    (["paraguas", "lluvia", "aguacero", "chaparron", "tormenta", "hombro pegado", "quita el frio"], [
        "romantic couple sharing umbrella walking warm rain",
        "couple laughing under umbrella rainy city street",
        "rain drops falling on red umbrella warm street lights",
        "happy couple hugging under umbrella rainy afternoon"
    ]),
    (["autobus", "bus de las seis", "parada", "estacion", "ventanilla", "chofer"], [
        "passenger looking out bus window golden hour city",
        "city bus driving warm afternoon street lights",
        "young woman reading book by window warm light"
    ]),
    (["sabanas", "ropa secando", "vecina", "tercer piso", "balcon", "jardin", "cuatro acordes"], [
        "white linen sheets hanging balcony sunny breeze",
        "smiling woman on sunny apartment balcony flowers",
        "man playing acoustic guitar sunny courtyard garden",
        "neighbors smiling waving from sunny balcony"
    ]),
    (["pan recien", "abuela", "delantal", "radio de madera", "aparador"], [
        "grandmother smiling warm sunlit kitchen baking bread",
        "vintage wooden radio warm golden afternoon light",
        "older woman dancing happily in cozy warm kitchen"
    ]),
    (["patalea", "flotador", "nadar", "piscina", "chapuzon", "flotar"], [
        "friends jumping into turquoise water sunny summer",
        "swimming in crystal clear turquoise water sunshine",
        "happy couple laughing splashing in sunny pool"
    ]),
    (["postal", "muelle de tablas", "pelicanos", "faro", "estampilla", "puerto"], [
        "wooden pier overlooking calm turquoise ocean sunset",
        "writing postcard at sunny coastal cafe table",
        "scenic coastal lighthouse golden hour ocean waves"
    ]),
    (["cinta de embalar", "cajas", "mudanza", "vinilo", "colchon", "pizza"], [
        "happy young couple unpacking cardboard boxes new home",
        "couple eating pizza sitting on floor laughing",
        "vintage vinyl records spinning warm sunlit room"
    ]),
    (["se llama lunes", "orejita", "cuatro patitas", "rabo feliz", "perrito"], [
        "cute happy dog walking with owner sunny street",
        "playful dog running sunny park golden hour",
        "petting happy dog warm morning sunlight"
    ]),
    (["primer sueldo", "mama", "vitrina", "taller", "delantal"], [
        "son hugging happy mother warm sunlit home",
        "giving gift box to smiling mother kitchen",
        "happy family embracing warm golden light"
    ]),
    (["mango verde", "carrito blanco", "recreo", "bicicleta", "limon natural"], [
        "cutting fresh tropical mango fruit street market sun",
        "kids riding bicycles sunny neighborhood street",
        "fresh green mango with lime tropical sunshine"
    ]),
    (["karaoke", "desafino", "gallo", "segunda voz", "tres acordes"], [
        "friends singing together with acoustic guitar terrace",
        "couple laughing singing into microphone warm lights",
        "acoustic jam session friends clapping evening terrace"
    ]),
]


class MusicVideoDirector:
    """Director autónomo para generación y etalonaje de videoclips musicales y lyric videos."""

    def __init__(self, base_music_dir: Optional[Path] = None):
        self.base_dir = Path(base_music_dir) if base_music_dir else DEFAULT_MUSIC_BASE_DIR
        self.scratch_dir = Path(config.OUTPUT_DIR).parent / "scratch" / "music_video_cache"
        self.scratch_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.scratch_dir / "used_urls_registry.json"
        self.ssl_ctx = ssl._create_unverified_context()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    @staticmethod
    def _strip_accents(s: str) -> str:
        replacements = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n", "ü": "u"}
        out = s.lower()
        for k, v in replacements.items():
            out = out.replace(k, v)
        return out

    def _load_used_registry(self, song_key: str) -> Set[str]:
        """Carga las URLs usadas por OTRAS canciones para nunca repetir metraje entre videos."""
        used: Set[str] = set()
        if self.registry_file.exists():
            try:
                data = json.loads(self.registry_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for k, urls in data.items():
                        if k != song_key and isinstance(urls, list):
                            used.update(urls)
            except Exception:
                pass
        return used

    def _save_used_registry(self, song_key: str, urls: List[str]) -> None:
        """Guarda las URLs empleadas en esta canción dentro del registro global."""
        data = {}
        if self.registry_file.exists():
            try:
                data = json.loads(self.registry_file.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    data = {}
            except Exception:
                data = {}
        data[song_key] = list(urls)
        try:
            self.registry_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def scan_catalog(self) -> List[Dict[str, Any]]:
        """Escanea el catálogo de música y devuelve todas las canciones con sus activos detectados."""
        if not self.base_dir.exists():
            return []

        entries = []
        for folder in sorted(self.base_dir.iterdir(), key=lambda p: p.name.lower()):
            if not folder.is_dir() or folder.name.startswith("."):
                continue

            audio_file = self._find_audio_file(folder)
            lyrics_file = self._find_lyrics_file(folder)
            if not audio_file and not lyrics_file:
                continue

            thumb_file = self._find_thumbnail_file(folder)
            meta_file = folder / "metadata_release.json"

            track_info = {
                "folder_path": str(folder.resolve()),
                "folder_name": folder.name,
                "name": folder.name,
                "has_audio": audio_file is not None,
                "audio_path": str(audio_file) if audio_file else None,
                "has_lyrics": lyrics_file is not None,
                "lyrics_path": str(lyrics_file) if lyrics_file else None,
                "has_thumb": thumb_file is not None,
                "has_video_16_9": (folder / "video_youtube_16_9.mp4").exists(),
                "has_video_9_16": (folder / "video_shorts_9_16.mp4").exists(),
                "has_metadata": meta_file.exists(),
            }
            entries.append(track_info)

        return entries

    def _find_audio_file(self, folder: Path) -> Optional[Path]:
        for pattern in ["4_AUDIO_MASTER_ESTUDIO.wav", "*.wav", "*.mp3", "*.flac"]:
            for f in folder.glob(pattern):
                if f.is_file() and f.stat().st_size > 500_000:
                    return f
        return None

    def _find_lyrics_file(self, folder: Path) -> Optional[Path]:
        for pattern in ["5_LETRA_COMPLETA.txt", "*letra*.txt", "*lyrics*.txt"]:
            for f in folder.glob(pattern):
                if f.is_file() and f.stat().st_size > 20:
                    return f
        return None

    def _find_thumbnail_file(self, folder: Path) -> Optional[Path]:
        for pattern in ["3_MINIATURA_YOUTUBE_ALTO_CTR.jpg", "thumbnail.png", "PORTADA*.jpg", "*.jpg", "*.png"]:
            for f in folder.glob(pattern):
                if f.is_file() and f.stat().st_size > 20_000 and "banner" not in f.name.lower() and "logo" not in f.name.lower():
                    return f
        return None

    def _analyze_song_deeply_ai(
        self,
        lyrics_text: str,
        folder_name: str = "",
        folder_path: Optional[Path] = None,
        track_title: str = ""
    ) -> Optional[Dict[str, Any]]:
        """
        Analizador Semántico Universal con IA (Gemini):
        Diseña un universo visual 100% exclusivo para CUALQUIER canción:
        - Tema central y narrativa emocional.
        - País objetivo (para activar filtros estrictos y no meter banderas ajenas).
        - Entorno geográfico y cultural exacto.
        - Elementos físicos que deben aparecer.
        - Horario, iluminación y color grading cinemático.
        - Banco de 25 búsquedas B-roll únicas para ESTA canción.
        - Exclusiones estrictas.
        """
        gemini_key = getattr(config, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
        if not gemini_key or not lyrics_text.strip():
            return None

        target_dir = folder_path
        if not target_dir and folder_name:
            cand = getattr(self, "base_music_dir", DEFAULT_MUSIC_BASE_DIR) / folder_name
            if cand.exists():
                target_dir = cand

        analysis_cache = (target_dir / "analisis_tematico_profundo.json") if target_dir else None
        if analysis_cache and analysis_cache.exists():
            try:
                cached = json.loads(analysis_cache.read_text(encoding="utf-8"))
                if cached.get("core_theme") and cached.get("custom_broll_pool"):
                    print(f"   🤖 [Analizador Semántico IA] Análisis cargado desde {analysis_cache.name}")
                    return cached
            except Exception:
                pass

        resolved_title = track_title or folder_name.split("_", 3)[-1].replace("_", " ")

        system_prompt = (
            "You are an elite Music Video Creative Director. Analyze the provided song lyrics and title "
            "to design a UNIQUE, authentic, tailored visual production blueprint for a professional music video.\n"
            "STRICT RULES:\n"
            "- Identify the EXACT target country (e.g. 'venezuela', 'colombia', 'argentina', 'spain', 'japan', or 'none').\n"
            "- NEVER use generic stock clichés. Include specific cultural symbols, food, landmarks, clothing, vehicles.\n"
            "- If the song is about a specific nation or homecoming, explicitly list forbidden foreign countries and conflicting flags in 'strict_exclusions'.\n\n"
            "Return ONLY valid JSON matching this schema:\n"
            "{\n"
            '  "core_theme": "1 concise sentence summarizing the emotional and conceptual theme",\n'
            '  "target_country": "lowercase country name like venezuela, argentina, colombia, or none",\n'
            '  "geographic_and_cultural_setting": "Country, region, city, cultural traditions, specific national symbols, food, local vibe",\n'
            '  "visual_mood_and_lighting": "daytime_sunny | golden_hour | rain_warm | night_candles | night_urban | night_rain | warm_interior",\n'
            '  "lighting_description": "detailed description of natural lighting, shadows, colors",\n'
            '  "accent_color_hex": "#RRGGBB color code matching the mood for subtitles/karaoke",\n'
            '  "color_grading_profile": "golden_tropics | warm_film | cool_nordic | neon_vibrant | vintage_polaroid | moody_cinematic",\n'
            '  "must_feature_elements": ["element 1", "element 2", "element 3", "element 4", "element 5", "element 6"],\n'
            '  "custom_broll_pool": [\n'
            '     "25 specific, filmable English Pexels/Pixabay video search queries (4-7 words each) uniquely matching THIS song world"\n'
            '  ],\n'
            '  "strict_exclusions": ["words/concepts that would ruin this specific song world and atmosphere"]\n'
            "}"
        )

        user_content = f"Song Title: {resolved_title}\nLyrics:\n{lyrics_text[:3500]}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": system_prompt},
                    {"text": user_content}
                ]
            }],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
        }

        models_to_try = [("gemini-3.5-flash-lite", 45), ("gemini-flash-latest", 60), ("gemini-3.8-flash", 45)]
        for model_name, timeout_s in models_to_try:
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key.strip()}"
            req = urllib.request.Request(
                api_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            try:
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=timeout_s) as resp:
                    if resp.status == 200:
                        body = json.loads(resp.read().decode("utf-8", errors="replace"))
                        txt = body["candidates"][0]["content"]["parts"][0]["text"]
                        parsed = json.loads(txt)
                        if parsed.get("core_theme") and parsed.get("custom_broll_pool"):
                            print(f"   🤖 [Analizador Semántico IA] {model_name} analizó la canción:")
                            print(f"      🎵 Tema: {parsed['core_theme'][:70]}...")
                            print(f"      🌍 País / Entorno: {str(parsed.get('target_country', '')).upper()} | {parsed.get('geographic_and_cultural_setting', '')[:65]}...")
                            print(f"      🎯 25 planos temáticos únicos generados a medida")
                            if analysis_cache:
                                try:
                                    analysis_cache.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
                                except Exception:
                                    pass
                            return parsed
            except Exception as e:
                logger.debug("Error analizando con %s: %s", model_name, e)

        return None

    def analyze_lyrics_theme(
        self,
        lyrics_text: str,
        folder_name: str = "",
        folder_path: Optional[Path] = None,
        track_title: str = ""
    ) -> Dict[str, Any]:
        """
        Analizador Universal de Canciones:
        1. Ejecuta análisis semántico profundo con IA para crear un universo visual 100% a medida.
        2. Si no hay conexión o falla la IA, usa clasificación heurística de respaldo (LYRICAL_THEMES).
        """
        # Paso 1: Intento con Analizador Semántico IA
        ai_data = self._analyze_song_deeply_ai(lyrics_text, folder_name, folder_path, track_title)
        if ai_data:
            grade_key = ai_data.get("color_grading_profile", "golden_tropics")
            grade_val = COLOR_GRADE_PRESETS.get(grade_key, COLOR_GRADE_PRESETS["golden_tropics"])
            acc_hex = ai_data.get("accent_color_hex", "#FFE082")
            if not acc_hex.startswith("#"):
                acc_hex = "#" + acc_hex

            clean_hex = acc_hex.lstrip("#")
            if len(clean_hex) == 6:
                r, g, b = clean_hex[0:2], clean_hex[2:4], clean_hex[4:6]
                ass_color = f"&H00{b}{g}{r}&"
            else:
                ass_color = r"&H0082E0FF&"

            time_of_day = ai_data.get("visual_mood_and_lighting", "daytime_sunny")
            broll_pool = ai_data.get("custom_broll_pool", [])
            intro_q = broll_pool[:6] if len(broll_pool) >= 6 else broll_pool

            return {
                "theme_key": "AI_CUSTOM_UNIVERSE",
                "theme_name": ai_data.get("core_theme", "Producción Cinematográfica Original"),
                "target_country": ai_data.get("target_country", ""),
                "cultural_context": ai_data.get("geographic_and_cultural_setting", ""),
                "must_feature_elements": ai_data.get("must_feature_elements", []),
                "subtitle_tag": "VIDEOCLIP OFICIAL   •   PRODUCCIÓN ORIGINAL",
                "grade": grade_val,
                "speed_factor": 0.84,
                "max_cut_sec": 3.8,
                "accent_color_ass": ass_color,
                "wave_hex": f"0x{clean_hex.upper()}",
                "flash_hex": f"0x{clean_hex.upper()}",
                "intro_queries": intro_q,
                "broll_pool": broll_pool,
                "time_of_day": time_of_day,
                "blocked_words": ai_data.get("strict_exclusions", []),
                "confidence_scores": {"AI_DEEP_SEMANTIC": 100}
            }

        # Paso 2: Respaldo Heurístico Tradicional (si la IA está desconectada)
        clean_text = self._strip_accents(lyrics_text + " " + folder_name)
        scores = {}
        for theme_key, theme_data in LYRICAL_THEMES.items():
            score = 0
            for kw in theme_data["keywords"]:
                clean_kw = self._strip_accents(kw)
                count = clean_text.count(clean_kw)
                score += count * 3 if len(clean_kw) > 5 else count
            scores[theme_key] = score

        best_theme_key = max(scores, key=scores.get) if scores and max(scores.values()) > 0 else "TROPICAL_COASTAL"
        selected = LYRICAL_THEMES[best_theme_key]

        speed_factor = selected.get("speed_factor", 0.78)
        max_cut_sec = selected.get("max_cut_sec", 4.2)
        if any(w in clean_text for w in ["calma", "sin prisa", "despacito", "suavecito"]) and "vitamina" not in clean_text:
            speed_factor = min(0.86, speed_factor + 0.05)
            max_cut_sec = 4.6

        target_country = "venezuela" if best_theme_key == "VENEZUELA_RETORNO_PATRIA" else ""

        return {
            "theme_key": best_theme_key,
            "theme_name": selected["name"],
            "target_country": target_country,
            "cultural_context": selected.get("cultural_context", ""),
            "must_feature_elements": selected.get("must_feature_elements", []),
            "subtitle_tag": selected.get("subtitle_tag", "VIDEOCLIP OFICIAL   •   PRODUCCIÓN ORIGINAL"),
            "grade": selected["grade"],
            "speed_factor": speed_factor,
            "max_cut_sec": max_cut_sec,
            "accent_color_ass": selected["accent_color_ass"],
            "wave_hex": selected.get("wave_hex", "0xFFE082"),
            "flash_hex": selected.get("flash_hex", "0xFFF0B5"),
            "intro_queries": selected.get("intro_queries", selected["broll_pool"][:3]),
            "broll_pool": selected["broll_pool"],
            "time_of_day": selected.get("time_of_day", "daytime_sunny"),
            "blocked_words": selected.get("blocked_words", []),
            "confidence_scores": scores
        }

    def _generate_ai_verse_queries(self, aligned_lines: List[Dict[str, Any]], theme_info: Dict[str, Any], title: str = "") -> Dict[int, List[str]]:
        """
        Director Visual con IA v5.0: Usa Gemini API para generar 4 búsquedas cinematográficas
        por verso basadas en el contexto completo de la canción (título, hora del día, escenario
        maestro, historia narrativa), produciendo planos de videoclip profesional.
        """
        gemini_key = getattr(config, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
        if not gemini_key or not aligned_lines:
            return {}

        theme_name = theme_info.get("theme_name", "")
        cultural_ctx = theme_info.get("cultural_context", "")
        time_of_day = theme_info.get("time_of_day", "daytime_sunny")
        blocked = list(theme_info.get("blocked_words", []))

        # Guion visual guardado por canción: re-renders estables y sin gastar API
        verse_texts = [l.get("text", "") for l in aligned_lines]
        ai_cache_path: Optional[Path] = getattr(self, "_ai_cache_path", None)
        if ai_cache_path and Path(ai_cache_path).exists():
            try:
                cached = json.loads(Path(ai_cache_path).read_text(encoding="utf-8"))
                if cached.get("theme_key") == theme_info.get("theme_key") and cached.get("verses") == verse_texts:
                    out_cached = {int(k): v for k, v in cached.get("shots", {}).items() if v}
                    if out_cached:
                        print(f"   🤖 [Director Visual IA v5.0] Guion visual cargado ({len(out_cached)} versos) desde {Path(ai_cache_path).name}")
                        return out_cached
            except Exception:
                pass

        time_label_map = {
            "daytime_sunny": "bright sunny daytime, warm golden sunlight",
            "golden_hour": "golden hour / sunset, warm amber light",
            "rain_warm": "warm rainy afternoon or evening, wet streets, warm café light, cozy umbrellas",
            "warm_interior": "warm sunlit interior, cozy kitchen, afternoon golden light through windows",
            "daytime_urban": "sunny daytime in a colorful residential neighborhood with balconies and patios",
            "night_candles": "warm candlelit night, moonlight, amber lanterns, intimate darkness",
            "night_urban": "urban night, neon signs, street lights, energetic city nightlife",
            "night_rain": "moody rainy night, wet asphalt reflections, cool city lights",
        }
        lighting_desc = time_label_map.get(time_of_day, "warm natural light")

        must_elements = theme_info.get("must_feature_elements", [])
        must_str = ", ".join(must_elements) if must_elements else ""
        target_country = str(theme_info.get("target_country", "")).lower()

        numbered_verses = "\n".join(f"{i}: {l['text']}" for i, l in enumerate(aligned_lines))
        prompt = (
            f"You are an expert Music Video Director designing cinematographic shots for a professional videoclip.\n"
            f"Song Title: \"{title}\"\n"
            f"Visual Narrative & Core Theme: {theme_name}\n"
            + (f"Geographic & Cultural Setting: {cultural_ctx}\n" if cultural_ctx else "")
            + (f"Key Visual & Tangible Elements: {must_str}\n" if must_str else "")
            + f"Lighting & Time of Day: {lighting_desc}\n"
            f"NEVER use these words in any query: {', '.join(blocked) if blocked else 'none'}.\n\n"
            "For EACH numbered lyric line below, provide exactly 4 short English video search queries (4-7 words each) "
            "optimized to find authentic clips in stock video libraries (Pexels / Pixabay):\n"
            "  Shot 1: The literal emotional action described in the verse (people, actions, emotional events)\n"
            "  Shot 2: Close-up cultural, symbolic or emotional detail (drawing from the key tangible elements above)\n"
            "  Shot 3: Key narrative/story element of the song (advancing the protagonist/setting storyline)\n"
            "  Shot 4: Atmospheric establishing shot of the real environment (SAME time of day and setting)\n"
            "ALL shots must match the lighting/time-of-day above. For instrumental sections [Intro/Solo/Outro], "
            "provide 4 varied atmospheric and thematic shots.\n"
            "STRICT RULES:\n"
            f"- TARGET COUNTRY / CULTURE: '{target_country.upper() if target_country else 'General'}'. "
            "If a country is specified, ALWAYS write the exact country/nationality name (e.g. 'Venezuelan flag waving', 'arepas cooking on griddle', 'Morrocoy beach aerial'). NEVER use generic words like 'national flag' (which returns Pride or foreign flags) - ALWAYS name the specific nation!\n"
            "- Do NOT generate repetitive stock shots of 'musician playing guitar in room' unless the lyric explicitly mentions instruments. Prioritize the real human story and unique world of THIS song!\n"
            "- Never write 'sunny', 'sunlight' or 'daytime' if the lighting is night/candles/rain; use concrete, filmable nouns that exist in stock footage (people, hands, objects, places), avoid abstract words (love, hope, soul) and never include text, logos or brand names.\n"
            "NEGATIONS: if the lyric says something is ABSENT or NOT happening, NEVER name that object in the query; film the positive alternative instead.\n"
            "Return ONLY valid JSON: {\"0\": [\"shot1\", \"shot2\", \"shot3\", \"shot4\"], ...}\n\n"
            f"{numbered_verses}"
        )

        # Modelo principal con más tiempo (respuesta larga: ~20 versos x 4 planos), luego respaldos
        models_to_try = [("gemini-3.5-flash-lite", 60), ("gemini-flash-latest", 90), ("gemini-3.8-flash", 60)]
        for model_name, model_timeout in models_to_try:
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key.strip()}"
            payload = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json", "maxOutputTokens": 8192}
            }).encode("utf-8")

            req = urllib.request.Request(api_url, data=payload, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=model_timeout) as resp:
                    if resp.status == 200:
                        body = json.loads(resp.read().decode("utf-8", errors="replace"))
                        txt = body["candidates"][0]["content"]["parts"][0]["text"]
                        parsed = json.loads(txt)
                        out: Dict[int, List[str]] = {}
                        for k, v in parsed.items():
                            if str(k).isdigit() and isinstance(v, list):
                                # Filter blocked words from AI output
                                clean_queries = []
                                for q_str in v:
                                    # Los bancos de video ignoran negaciones: "without phones" devuelve teléfonos
                                    if NEGATION_QUERY_RE.search(str(q_str)):
                                        continue
                                    if not contains_blocked_word(str(q_str), blocked):
                                        clean_queries.append(str(q_str).strip())
                                if clean_queries:
                                    out[int(k)] = clean_queries
                        if out:
                            print(f"   🤖 [Director Visual IA v5.0] Gemini ({model_name}) generó {len(out)} guiones de escena con 4 planos cada uno")
                            if ai_cache_path:
                                try:
                                    Path(ai_cache_path).write_text(json.dumps({
                                        "version": "5.0",
                                        "model": model_name,
                                        "theme_key": theme_info.get("theme_key"),
                                        "time_of_day": time_of_day,
                                        "verses": verse_texts,
                                        "shots": {str(k): v for k, v in sorted(out.items())},
                                    }, ensure_ascii=False, indent=2), encoding="utf-8")
                                except Exception:
                                    pass
                            return out
            except Exception as e:
                logger.debug("Gemini model %s falló: %s", model_name, e)
                continue

        logger.debug("Fallback completo a diccionario semántico local (ningún modelo Gemini respondió)")
        return {}

    def verse_to_visual_queries(
        self,
        verse_text: str,
        theme_info: Dict[str, Any],
        idx: int,
        ai_queries: Optional[List[str]] = None
    ) -> List[str]:
        """
        Director Visual v5.0: Prioriza los 4 planos cinematográficos de la IA (cuando disponibles),
        luego complementa con el diccionario semántico verso-a-escena y finalmente con el pool del
        tema. Filtra búsquedas que contengan palabras bloqueadas por el contexto horario/climático.
        """
        blocked = set(w.lower() for w in theme_info.get("blocked_words", []))
        clean_v = self._strip_accents(verse_text)
        matched_queries: List[str] = []

        def _add_if_clean(q: str) -> None:
            if q and q not in matched_queries:
                if not contains_blocked_word(q, blocked) and not NEGATION_QUERY_RE.search(q):
                    matched_queries.append(q)

        # 1. Prioridad máxima: Planos cinematográficos generados por IA (4 planos por verso)
        if ai_queries:
            for q in ai_queries:
                _add_if_clean(q)

        # 2. Diccionario semántico local verso-a-escena (complemento)
        for triggers, queries in VERSE_VISUAL_RULES:
            for trig in triggers:
                if self._strip_accents(trig) in clean_v:
                    shifted = queries[idx % len(queries):] + queries[:idx % len(queries)]
                    for q in shifted:
                        _add_if_clean(q)

        # 3. Pool rotativo del tema (solo si faltan consultas)
        if len(matched_queries) < 4:
            pool = theme_info["broll_pool"]
            for offset in range(len(pool)):
                _add_if_clean(pool[(idx + offset) % len(pool)])
                if len(matched_queries) >= 6:
                    break

        return matched_queries

    def _is_chorus_verse(self, text: str) -> bool:
        """Detecta si un verso pertenece al estribillo/coro de alto impacto."""
        clean = self._strip_accents(text)
        if text.strip().startswith(("¡", "¿")):
            return True
        chorus_markers = [
            "dame dame", "vitamina", "bailando descalzos", "bendicion",
            "cafecito", "riquito", "velas en la vereda", "velas encendidas",
            "papelon con limon", "borra el dolor", "sabor a calma", "moshpit",
            "paraguas para los dos", "vecina del tercer piso", "abuela baila sola",
            "patalea", "postal sin enviar", "caja por caja", "bus de las seis",
            "se llama lunes", "primer sueldo", "mango verde con sal", "te canto mal"
        ]
        return any(m in clean for m in chorus_markers)

    def build_scene_timeline(
        self,
        aligned_lines: List[Dict[str, Any]],
        total_duration: float,
        theme_info: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Construye una línea de tiempo de escenas cortadas al ritmo de cada verso e interludio,
        garantizando que ningún plano supere max_cut_sec (~3.8s) para eliminar al 100% cualquier
        bucle de video, y asignando una consulta visual primaria única a cada corte.
        """
        import math
        scenes: List[Dict[str, Any]] = []
        first_vocal = float(aligned_lines[0]["start"]) if aligned_lines else min(10.0, total_duration)
        max_cut = min(3.8, float(theme_info.get("max_cut_sec", 3.8)))
        pool = list(theme_info.get("broll_pool", []))
        intro_qs = list(theme_info.get("intro_queries", pool[:6]))

        ai_map = self._generate_ai_verse_queries(aligned_lines, theme_info, getattr(self, '_current_title', ''))
        used_primary_queries: Set[str] = set()
        pool_cursor = 0

        def _pick_unique_queries(candidates: List[str]) -> List[str]:
            nonlocal pool_cursor
            ordered: List[str] = []
            for q in candidates:
                if q and q not in ordered:
                    ordered.append(q)
            for _ in range(len(pool)):
                pq = pool[pool_cursor % len(pool)]
                pool_cursor += 1
                if pq not in ordered:
                    ordered.append(pq)
                if len(ordered) >= 6:
                    break
            # Put the first unused primary query at index 0
            for idx_q, q in enumerate(ordered):
                if q not in used_primary_queries:
                    used_primary_queries.add(q)
                    return [q] + ordered[:idx_q] + ordered[idx_q + 1:]
            return ordered

        def _append_subdivided_interval(
            t_st: float,
            t_en: float,
            label: str,
            base_queries: List[str],
            is_ch: bool,
            is_drop_first: bool,
        ) -> None:
            dur = round(t_en - t_st, 2)
            if dur <= 0.35:
                return
            n_cuts = max(1, int(math.ceil(dur / max_cut)))
            step = dur / n_cuts
            for c_idx in range(n_cuts):
                cst = round(t_st + c_idx * step, 2)
                cen = round(t_st + (c_idx + 1) * step if c_idx < n_cuts - 1 else t_en, 2)
                cdur = round(cen - cst, 2)
                if cdur <= 0.25:
                    continue
                shifted_base = base_queries[c_idx % max(1, len(base_queries)):] + base_queries[:c_idx % max(1, len(base_queries))]
                qs = _pick_unique_queries(shifted_base)
                cut_label = label if c_idx == 0 else f"{label} ({c_idx + 1}/{n_cuts})"
                scenes.append({
                    "start": cst,
                    "end": cen,
                    "duration": cdur,
                    "lyric": cut_label,
                    "queries": qs,
                    "is_chorus": is_ch,
                    "is_chorus_drop": (is_drop_first and c_idx == 0),
                })

        # 1. Intro Instrumental (subdividida en cortes <= 3.6s con consultas únicas)
        if first_vocal > 1.5:
            _append_subdivided_interval(
                0.0, first_vocal, "[Intro Instrumental]", intro_qs + pool, False, False
            )

        # 2. Versos cantados + Interludios / Solos Instrumentales intermedios
        prev_was_chorus = False
        for i, line in enumerate(aligned_lines):
            seg_start = scenes[-1]["end"] if scenes else 0.0
            next_start = float(aligned_lines[i + 1]["start"]) if i < len(aligned_lines) - 1 else total_duration
            line_end = min(total_duration, max(seg_start + 0.8, float(line["end"])))
            seg_end = min(total_duration, max(line_end, next_start))

            if seg_end - seg_start <= 0.35:
                continue

            queries = self.verse_to_visual_queries(line["text"], theme_info, i, ai_map.get(i))
            is_ch = self._is_chorus_verse(line["text"])
            is_drop = is_ch and not prev_was_chorus
            prev_was_chorus = is_ch

            gap_after = round(seg_end - line_end, 2)
            if gap_after >= 2.2:
                # Separar la parte cantada del interludio/solo instrumental para no estirar ni repetir planos
                _append_subdivided_interval(
                    seg_start, line_end, line["text"], queries, is_ch, is_drop
                )
                interlude_label = "[Outro Instrumental]" if i == len(aligned_lines) - 1 else "[Solo / Interludio Acústico]"
                _append_subdivided_interval(
                    line_end, seg_end, interlude_label, intro_qs + pool, False, False
                )
            else:
                _append_subdivided_interval(
                    seg_start, seg_end, line["text"], queries, is_ch, is_drop
                )

        return scenes

    def _is_clip_appropriate(
        self,
        text_meta: str,
        theme_key: str,
        query: str = "",
        theme_info: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Filtro Semántico Estricto de Contenido:
        1. Bloquea banderas de orgullo/LGBT/protesta cuando la búsqueda es nacional o familiar.
        2. Bloquea países/gentilicios/banderas que no coinciden con el país objetivo.
        3. Bloquea comidas ajenas (ej. empanadas argentinas o tacos mexicanos si el país es Venezuela).
        4. Bloquea exclusiones específicas generadas por el analizador IA de la canción.
        5. Bloquea conceptos climáticos contradictorios (nieve/invierno en canciones tropicales).
        """
        meta_low = text_meta.lower()
        words = set(re.split(r"[\s,/_-]+", meta_low))
        q_low = query.lower()

        # 1. Filtro estricto de banderas no relacionadas (Pride / Rainbow / Protesta)
        if words.intersection(IRRELEVANT_FLAG_TERMS):
            if "pride" not in q_low and "lgbt" not in q_low and "rainbow" not in q_low:
                return False

        # Extraer país objetivo
        target_country = ""
        if theme_info:
            target_country = str(theme_info.get("target_country", "")).lower().strip()
        if not target_country and theme_key == "VENEZUELA_RETORNO_PATRIA":
            target_country = "venezuela"
        if not target_country:
            for c_name, c_tokens in WORLD_COUNTRIES_MAP.items():
                if any(t in q_low for t in c_tokens):
                    target_country = c_name
                    break

        # 2. Validación de Banderas Específicas
        is_flag_query = "flag" in q_low or "bandera" in q_low
        if is_flag_query and target_country:
            target_tokens = WORLD_COUNTRIES_MAP.get(target_country, {target_country})
            # El video DEBE tener una palabra que certifique al país objetivo
            if not any(tt in meta_low for tt in target_tokens):
                return False
            # Y no debe pertenecer a ningún otro país
            for other_country, other_tokens in WORLD_COUNTRIES_MAP.items():
                if other_country != target_country and words.intersection(other_tokens):
                    return False

        # 3. Validación de País Objetivo en General
        if target_country:
            # Si el video nombra a otro país o ciudad en conflicto (ej. 'colombian', 'ecuadorian', 'bogota'):
            for other_country, other_tokens in WORLD_COUNTRIES_MAP.items():
                if other_country != target_country:
                    if words.intersection(other_tokens):
                        target_tokens = WORLD_COUNTRIES_MAP.get(target_country, {target_country})
                        if not any(tt in meta_low for tt in target_tokens):
                            return False

            # Validación de comida típica
            if target_country == "venezuela":
                if "empanada" in q_low or "arepa" in q_low or "food" in q_low:
                    if any(k in meta_low for k in ["argentine", "argentina", "taco", "tacos", "mexican", "paella", "tapas"]):
                        return False

        # 4. Exclusiones específicas del blueprint de la canción
        if theme_info:
            custom_exclusions = theme_info.get("blocked_words", [])
            for excl in custom_exclusions:
                excl_clean = excl.lower().strip()
                if len(excl_clean) > 2 and excl_clean in meta_low:
                    return False

        # 5. Regla global de palabras fuera de tema (invierno / hospitales / muerte)
        if words.intersection(COLD_OR_OFFTHEME_WORDS):
            # Para reencuentros emotivos, permitir lágrimas de alegría ('crying', 'tears') si no hay muerte ni hospital
            if target_country == "venezuela" or theme_key == "VENEZUELA_RETORNO_PATRIA":
                death_hospital = {"winter", "snow", "snowy", "ice", "icy", "glacier", "cold", "blizzard", "hospital", "doctor", "surgery", "cemetery", "funeral"}
                if words.intersection(death_hospital):
                    return False
            else:
                return False

        # 6. Regla por tema histórico
        theme_blocked = THEME_BLOCKED_WORDS.get(theme_key, set())
        if theme_blocked and contains_blocked_word(meta_low, theme_blocked):
            return False

        return True

    # Rango de brillo medio (luma 0-255) aceptado por hora del día del tema.
    # Calibrado con clips reales: noches con velas/fuego ~0-85, escenas diurnas ~90-130.
    LUMA_LIMITS_BY_TIME = {
        "night_candles": (6.0, 90.0),
        "night_urban": (6.0, 100.0),
        "night_rain": (6.0, 100.0),
        "rain_warm": (8.0, 125.0),
        "daytime_sunny": (28.0, 255.0),
        "daytime_urban": (25.0, 255.0),
        "warm_interior": (18.0, 255.0),
        "golden_hour": (18.0, 255.0),
    }

    def _clip_mean_luma(self, clip_path: Path) -> float:
        """Brillo medio real del clip (primeros 6s, 1 fps, 32x18 en gris). -1 si falla."""
        try:
            res = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(clip_path), "-t", "6",
                 "-vf", "fps=1,scale=32:18,format=gray", "-f", "rawvideo", "-"],
                capture_output=True, timeout=20
            )
            data = res.stdout
            if data:
                return sum(data) / len(data)
        except Exception:
            pass
        return -1.0

    def _clip_matches_lighting(self, clip_path: Path, time_of_day: str) -> Tuple[bool, float]:
        """Verifica que la iluminación real del clip coincida con la hora del día de la canción."""
        lo, hi = self.LUMA_LIMITS_BY_TIME.get(time_of_day, (0.0, 255.0))
        if lo <= 0.0 and hi >= 255.0:
            return True, -1.0
        luma = self._clip_mean_luma(clip_path)
        if luma < 0:
            return True, luma  # Si no se puede medir, no bloquear
        return (lo <= luma <= hi), luma

    def _get_clip_duration(self, clip_path: Path) -> float:
        """Obtiene la duración real en segundos de un archivo MP4 con ffprobe."""
        try:
            res = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(clip_path)],
                capture_output=True, text=True, timeout=6
            )
            if res.returncode == 0 and res.stdout:
                return float(json.loads(res.stdout)["format"]["duration"])
        except Exception:
            pass
        return 0.0

    _SEMANTIC_STOPWORDS = {
        "a", "an", "the", "of", "in", "on", "at", "with", "and", "or", "to", "for", "by",
        "from", "into", "over", "under", "is", "are", "video", "videos", "footage", "shot",
        "close", "up", "closeup", "cinematic", "slow", "motion", "4k", "hd", "stock",
    }

    def _semantic_score(self, query: str, meta_text: str, rank: int) -> float:
        """
        Puntúa qué tan bien coincide un video con la búsqueda (Director Visual v5.0).
        Cuenta palabras clave de la query presentes en el slug/tags del video (con
        coincidencia por raíz: 'umbrella' ~ 'umbrellas', 'candle' ~ 'candles').
        El orden original de relevancia de la API se usa como desempate suave.
        """
        q_words = [
            w for w in re.split(r"[^a-z0-9]+", query.lower())
            if len(w) > 2 and w not in self._SEMANTIC_STOPWORDS
        ]
        if not q_words:
            return -rank * 0.01
        meta_words = set(w for w in re.split(r"[^a-z0-9]+", meta_text.lower()) if len(w) > 2)
        hits = 0.0
        for qw in q_words:
            root = qw[:5] if len(qw) >= 6 else qw
            if qw in meta_words:
                hits += 1.0
            elif any(mw.startswith(root) for mw in meta_words):
                hits += 0.7
        coverage = hits / len(q_words)
        return coverage * 10.0 - rank * 0.05

    def _search_pexels_candidates(self, query: str, theme_key: str, theme_info: Optional[Dict[str, Any]] = None) -> List[str]:
        """Devuelve múltiples URLs candidatas en HD (duración >= 6s para 0% bucle) desde Pexels Videos API."""
        if not hasattr(self, "_api_search_cache"):
            self._api_search_cache: Dict[Tuple[str, str, str], List[str]] = {}
        cache_key = ("pexels", query, theme_key)
        if cache_key in self._api_search_cache:
            return list(self._api_search_cache[cache_key])

        pexels_key = getattr(config, "PEXELS_API_KEY", "") or os.getenv("PEXELS_API_KEY", "")
        if not pexels_key:
            return []

        params = urllib.parse.urlencode({
            "query": query,
            "per_page": 24,
            "orientation": "landscape"
        })
        url = f"https://api.pexels.com/videos/search?{params}"
        req = urllib.request.Request(url, headers={**self.headers, "Authorization": pexels_key.strip()})
        candidates: List[str] = []
        scored: List[Tuple[float, str]] = []

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    for rank, v in enumerate(data.get("videos", [])):
                        dur = v.get("duration", 0)
                        if dur < 6 or dur > 26:
                            continue
                        v_url = v.get("url", "")
                        if not self._is_clip_appropriate(v_url, theme_key, query=query, theme_info=theme_info):
                            continue
                        files = v.get("video_files", [])
                        hd_files = [
                            f for f in files
                            if f.get("file_type") == "video/mp4"
                            and 1280 <= (f.get("width") or 0) <= 2560
                            and f.get("link")
                        ]
                        if hd_files:
                            chosen = sorted(hd_files, key=lambda x: abs((x.get("width") or 0) - 1920))[0]
                            score = self._semantic_score(query, v_url, rank)
                            scored.append((score, chosen["link"]))
        except Exception as e:
            logger.debug("Error Pexels para '%s': %s", query, e)

        # Director Visual v5.0: los clips cuyo slug describe mejor el verso van primero
        scored.sort(key=lambda t: t[0], reverse=True)
        candidates = [link for _, link in scored]

        self._api_search_cache[cache_key] = candidates
        return list(candidates)

    def _search_pixabay_candidates(self, query: str, theme_key: str, theme_info: Optional[Dict[str, Any]] = None) -> List[str]:
        """Devuelve múltiples URLs candidatas en HD (duración >= 6s para 0% bucle) desde Pixabay Videos API."""
        if not hasattr(self, "_api_search_cache"):
            self._api_search_cache = {}
        short_q = " ".join(query.split()[:4])
        cache_key = ("pixabay", short_q, theme_key)
        if cache_key in self._api_search_cache:
            return list(self._api_search_cache[cache_key])

        pixabay_key = getattr(config, "PIXABAY_API_KEY", "") or os.getenv("PIXABAY_API_KEY", "")
        if not pixabay_key:
            return []

        params = urllib.parse.urlencode({
            "key": pixabay_key.strip(),
            "q": short_q,
            "video_type": "film",
            "per_page": 24
        })
        url = f"https://pixabay.com/api/videos/?{params}"
        req = urllib.request.Request(url, headers=self.headers)
        candidates: List[str] = []

        try:
            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    scored_px: List[Tuple[float, str]] = []
                    for rank, hit in enumerate(data.get("hits", [])):
                        dur = hit.get("duration", 0)
                        if dur and (dur < 6 or dur > 26):
                            continue
                        tags_str = hit.get("tags", "") + " " + hit.get("pageURL", "")
                        if not self._is_clip_appropriate(tags_str, theme_key, query=query, theme_info=theme_info):
                            continue
                        v_data = hit.get("videos", {})
                        for size_key in ["large", "medium"]:
                            link = v_data.get(size_key, {}).get("url")
                            if link:
                                scored_px.append((self._semantic_score(query, tags_str, rank), link))
                                break
                    scored_px.sort(key=lambda t: t[0], reverse=True)
                    candidates = [link for _, link in scored_px]
        except Exception as e:
            logger.debug("Error Pixabay para '%s': %s", short_q, e)

        self._api_search_cache[cache_key] = candidates
        return list(candidates)

    def _generate_ai_cinema_clip(
        self,
        prompt: str,
        out_clip_path: Path,
        duration: float = 6.0,
        aspect_ratio: str = "16:9"
    ) -> bool:
        """
        Genera un plano cinematográfico por IA (FLUX.1-schnell / SDXL) o a partir
        de un archivo de imagen curada de alta fidelidad cultural (gastronomía típica),
        y lo convierte en un clip de video MP4 a 1080p con movimiento suave de cámara (Ken Burns) a 30fps.
        Garantiza fidelidad visual 100% precisa para elementos culturales y geográficos.
        """
        try:
            import sys
            import shutil
            root_banda = Path(r"C:\Users\PABLO\Desktop\Banda Msuical")
            if str(root_banda) not in sys.path:
                sys.path.insert(0, str(root_banda))

            out_clip_path.parent.mkdir(parents=True, exist_ok=True)
            temp_img = out_clip_path.with_suffix(".jpg")

            # Caso 1: Si es una ruta directa a una foto real curada (ej. gastronomía venezolana)
            if os.path.exists(str(prompt)):
                shutil.copy2(str(prompt), str(temp_img))
            else:
                # Caso 2: Generar por IA con prompt calibrado
                from engine.image_studio import KaijuImageStudio
                studio = KaijuImageStudio()
                success = studio._generate_to_path(prompt, str(temp_img), aspect_ratio=aspect_ratio)
                if not success or not temp_img.exists():
                    return False

            frames = int(max(4.0, duration) * 30)
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", str(temp_img),
                "-vf", f"scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,zoompan=z='min(zoom+0.0006,1.10)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=30",
                "-t", f"{duration:.2f}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
                str(out_clip_path)
            ]
            res = subprocess.run(cmd, capture_output=True)
            if res.returncode == 0 and out_clip_path.exists() and out_clip_path.stat().st_size > 100_000:
                return True
        except Exception as e:
            logger.warning("Fallo generación clip IA cinematográfico: %s", e)
        return False

    def _is_cultural_specific_scene(self, lyric: str, query: str, theme_info: Dict[str, Any]) -> Optional[str]:
        """
        Identifica si la escena contiene un elemento cultural, gastronómico, geográfico
        o patrio que los bancos de stock genéricos (Pexels/Pixabay) suelen distorsionar
        (ej. empanadas argentinas de trigo horneadas en lugar de auténticas empanadas venezolanas de maíz frito).
        Retorna la ruta a un asset curado auténtico o un prompt cinematográfico de alta fidelidad.
        """
        target_country = str(theme_info.get("target_country", "")).lower()
        combined = f"{lyric} {query}".lower()

        is_vzla = (
            target_country == "venezuela"
            or theme_info.get("theme_key") == "VENEZUELA_RETORNO_PATRIA"
            or any(k in combined for k in ["venezol", "empanada", "papelon", "papelón", "arepa", "budare", "guasacaca", "cuatro venezolano"])
        )

        if is_vzla:
            gastro_dir = Path(r"C:\Users\PABLO\Desktop\Banda Msuical\assets\gastronomia_venezolana\empanadas")

            # 1. Empanada de Queso / Mordisco / Queso derretido estirándose (Punto clave: 0:59)
            if any(k in combined for k in ["mordisco", "queso pull", "hilo de queso", "crujiente y con beso", "breaking open"]):
                pull_img = gastro_dir / "queso_pull_empanada.jpg"
                if pull_img.exists():
                    return str(pull_img)
                return (
                    "Authentic Venezuelan food photography: Hands holding a freshly fried, piping-hot golden yellow Venezuelan corn empanada, "
                    "breaking it gently in half to reveal rich melted gooey white cheese pulling in strings. "
                    "Thin crispy blistered fried cornmeal crust (Harina PAN). Tropical wooden table background, "
                    "warm golden hour lighting, mouth-watering macro food photography, 8k."
                )

            # 2. Fritura en caldero / Aceite hirviendo
            if any(k in combined for k in ["frita", "fritura", "caldero", "hirviendo", "doradita", "burbuja"]):
                frit_img = gastro_dir / "fritura_empanadas.jpg"
                if frit_img.exists():
                    return str(frit_img)
                return (
                    "Authentic Venezuelan gastronomy: A traditional black cast iron caldero pan on a kitchen stove filled with bubbling hot frying oil, "
                    "deep-frying vibrant golden yellow cornmeal empanadas with crisp blistered texture, "
                    "Caribbean home kitchen, warm cinematic lighting, 8k."
                )

            # 3. Masa de maíz / Amasar / Preparación con harina P.A.N.
            if any(k in combined for k in ["masa de maíz", "masa de maiz", "harina pan", "kneading corn", "shaping"]):
                masa_img = gastro_dir / "masa_harina_pan.jpg"
                if masa_img.exists():
                    return str(masa_img)
                return (
                    "Traditional Venezuelan home kitchen: Hands shaping smooth golden yellow corn dough (Harina PAN) on a clear plastic sheet "
                    "using a round bowl edge to seal authentic Venezuelan empanadas, warm morning sunshine, 8k."
                )

            # 4. Plato servido / Empanadas en tazón / Desayuno auténtico (Referencia exacta de bizcochosysancochos)
            if any(k in combined for k in ["en la mañana", "desayuno", "tazon", "tazón", "bowl"]):
                bowl_img = gastro_dir / "bowl_empanadas.jpg"
                if bowl_img.exists():
                    return str(bowl_img)
                return (
                    "Authentic Venezuelan fried corn empanadas (empanadas de harina de maiz Harina PAN), vibrant golden yellow color, "
                    "stacked upright inside a white ceramic bowl on a rustic coastal table next to a glass of cold papelon con limon drink. "
                    "Thin crispy blistered corn crust, smooth crescent shape without wheat braiding or repulgue, Caribbean sunlight, 8k food photography."
                )

            # 5. Papelón con limón / Guarapito
            if any(k in combined for k in ["papelon", "papelón", "guarapito"]):
                return (
                    "Tall frosty glass of traditional Venezuelan papelon con limon sugarcane cold beverage with lime slices and ice cubes, "
                    "condensation droplets on glass, tropical beach background, bright Caribbean morning sun, refreshing beverage photography"
                )

            # 6. Arepas criollas
            if "arepa" in combined:
                return (
                    "Authentic Venezuelan golden grilled arepas on a traditional black cast iron budare, steaming hot round corn cakes with crispy toasted crust, "
                    "sliced open revealing melted white shredded Venezuelan cheese. Warm kitchen lighting, food photography."
                )

            # 7. Bandera de Venezuela (8 estrellas)
            if any(k in combined for k in ["bandera", "flag"]):
                return (
                    "Official Venezuelan flag with yellow, blue, and red horizontal stripes and eight white stars in an arc, "
                    "waving gracefully in the Caribbean breeze, cinematic golden hour sunlight, majestic tropical mountains of Venezuela in the background, "
                    "hyperrealistic 8k photography, crisp fabric texture"
                )
            # 8. Piso de Cruz-Diez / Aeropuerto Maiquetía
            if any(k in combined for k in ["cruz-diez", "cruz diez", "colores del suelo", "piso de maiquetia"]):
                return (
                    "Close up low angle point of view of traveler shoes walking on the iconic colorful geometric kinetic art mosaic floor stripes inside "
                    "Maiquetia Caracas airport terminal, Cromointerferencia de color aditivo by Carlos Cruz-Diez, bright vibrant colored vertical ceramic lines, "
                    "cinematic travel photography, golden sunlight streaming through airport glass windows"
                )
            # 9. El Ávila / Montaña Verde
            if any(k in combined for k in ["avila", "ávila", "waraira"]):
                return (
                    "Magnificent panoramic view of El Avila mountain (Waraira Repano) towering green and majestic against a tropical golden hour sky, "
                    "seen from coastal road approaching Maiquetia and La Guaira, lush tropical vegetation, sun rays bursting over mountain ridge, "
                    "cinematic drone photography, 8k resolution"
                )
            # 10. Cuatro venezolano / Tambora
            if any(k in combined for k in ["cuatro venezolano", "tambora"]):
                return (
                    "Traditional Venezuelan cuatro guitar instrument resting against a warm wooden chair on a sunlit tropical coastal porch overlooking the ocean, "
                    "artisan craftsmanship, warm golden light, cinematic close up"
                )

        return None

    def fetch_timeline_broll(
        self,
        scenes: List[Dict[str, Any]],
        theme_info: Dict[str, Any],
        song_cache_dir: Path,
        song_key: str
    ) -> List[Path]:
        """
        Descarga un clip único y coherente (duración >= 6.0s) para cada escena de la línea de tiempo,
        priorizando Pexels HD y garantizando cero bucles y cero repetición dentro del mismo video.
        """
        song_cache_dir.mkdir(parents=True, exist_ok=True)
        other_songs_urls: Set[str] = self._load_used_registry(song_key)
        # v5.0: solo se consideran "usadas en esta canción" las URLs de los clips realmente
        # reutilizados en este render (antes el registro de la canción crecía sin límite).
        current_song_urls: Set[str] = set()
        used_sizes: Set[int] = set(BANNED_FILE_SIZES)
        session_urls: List[str] = []
        clip_paths: List[Path] = []
        theme_key = theme_info["theme_key"]
        pts_factor = float(theme_info.get("speed_factor", 0.85))

        manifest_file = song_cache_dir / "scenes_manifest_v5.json"
        try:
            old_manifest: Dict[str, Any] = json.loads(manifest_file.read_text(encoding="utf-8")) if manifest_file.exists() else {}
        except Exception:
            old_manifest = {}
        # Indexar por firma (sig) y respaldar clips existentes para reutilizar aunque cambie el índice de escena
        sig_to_prev: Dict[str, Tuple[Path, Dict[str, Any]]] = {}
        for fname, meta_entry in old_manifest.items():
            src_p = song_cache_dir / fname
            if src_p.exists() and meta_entry.get("sig"):
                bak_p = song_cache_dir / f"_bak_{fname}"
                try:
                    if not bak_p.exists():
                        shutil.copy2(src_p, bak_p)
                    sig_to_prev[meta_entry["sig"]] = (bak_p, meta_entry)
                except Exception:
                    pass
        new_manifest: Dict[str, Any] = {}
        time_of_day = theme_info.get("time_of_day", "daytime_sunny")
        lighting_rejects = 0
        light_rejected_urls: Set[str] = set()

        for i, sc in enumerate(scenes):
            clip_path = song_cache_dir / f"scene_{i+1:02d}.mp4"
            min_required_src_dur = max(5.5, round((sc["duration"] / max(0.70, pts_factor)) + 0.6, 2))
            scene_sig = f"{theme_key}|{sc['lyric']}|{sc['queries'][0] if sc['queries'] else ''}"

            # Reutiliza el clip en caché si corresponde exactamente al mismo verso y plano (incluso si cambió de índice)
            prev = old_manifest.get(clip_path.name, {})
            cand_clip = clip_path if (clip_path.exists() and prev.get("sig") == scene_sig) else None
            if cand_clip is None and scene_sig in sig_to_prev:
                bak_file, prev_meta = sig_to_prev[scene_sig]
                if bak_file.exists():
                    try:
                        shutil.copy2(bak_file, clip_path)
                        cand_clip = clip_path
                        prev = prev_meta
                    except Exception:
                        pass
            if cand_clip is not None and clip_path.exists() and prev.get("sig") == scene_sig:
                fsize_existing = clip_path.stat().st_size
                if fsize_existing > 800_000 and fsize_existing not in used_sizes:
                    c_dur = self._get_clip_duration(clip_path)
                    light_ok, c_luma = self._clip_matches_lighting(clip_path, time_of_day)
                    if c_dur >= min_required_src_dur and light_ok:
                        used_sizes.add(fsize_existing)
                        clip_paths.append(clip_path)
                        for tok in prev.get("urls", []):
                            current_song_urls.add(tok)
                            session_urls.append(tok)
                        new_manifest[clip_path.name] = prev
                        continue
                    # Clip en caché rechazado: no volver a descargar la misma fuente
                    if not light_ok:
                        light_rejected_urls.update(prev.get("urls", []))
                        lighting_rejects += 1
                    else:
                        current_song_urls.update(prev.get("urls", []))

            queries = list(sc["queries"])
            for pool_q in theme_info.get("broll_pool", []):
                if pool_q not in queries:
                    queries.append(pool_q)

            lyric_preview = sc["lyric"][:38]
            print(f"   🎬 Escena {i+1:02d}/{len(scenes)} ({sc['duration']:.1f}s) | «{lyric_preview}» -> '{queries[0]}'")

            downloaded = False

            # ── V5.1 HYBRID CINEMA: Si la escena requiere un elemento cultural específico, generarlo por IA ──
            cultural_prompt = self._is_cultural_specific_scene(sc["lyric"], queries[0], theme_info)
            if cultural_prompt:
                print(f"      🎨 [IA Cinema Trigger] Escena cultural detectada: «{sc['lyric'][:30]}»")
                ai_ok = self._generate_ai_cinema_clip(cultural_prompt, clip_path, duration=min_required_src_dur)
                if ai_ok:
                    c_dur = self._get_clip_duration(clip_path)
                    fsize = clip_path.stat().st_size
                    used_sizes.add(fsize)
                    clip_paths.append(clip_path)
                    downloaded = True
                    new_manifest[clip_path.name] = {
                        "sig": scene_sig,
                        "urls": ["ai_cinema_cultural"],
                        "query": queries[0],
                        "lyric": sc["lyric"],
                        "luma": 120.0,
                    }
                    print(f"      ✓ [IA Cinema HD] {clip_path.name} ({fsize / (1024*1024):.1f} MB | {c_dur:.1f}s) - {queries[0]}")
                    time.sleep(0.12)
                    continue

            # Pasadas: 1) inédito + luz correcta  2) permite metraje de otras canciones  3) relaja luz
            # (la 3ª solo ocurre si no hay alternativa: siempre es mejor que repetir un clip)
            for allow_other_song_reuse, enforce_light in ((False, True), (True, True), (True, False)):
                for q in queries:
                    candidates = self._search_pexels_candidates(q, theme_key, theme_info=theme_info)
                    if not candidates:
                        candidates = self._search_pixabay_candidates(q, theme_key, theme_info=theme_info)
                    else:
                        candidates.extend(self._search_pixabay_candidates(q, theme_key, theme_info=theme_info))

                    for cand_url in candidates:
                        vid_id_match = re.search(r"/video-files/(\d+)/", cand_url)
                        vid_token = vid_id_match.group(1) if vid_id_match else cand_url

                        if cand_url in current_song_urls or vid_token in current_song_urls:
                            continue
                        if enforce_light and (cand_url in light_rejected_urls or vid_token in light_rejected_urls):
                            continue
                        if not allow_other_song_reuse and (cand_url in other_songs_urls or vid_token in other_songs_urls):
                            continue

                        try:
                            req = urllib.request.Request(cand_url, headers=self.headers)
                            with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=30) as resp:
                                data = resp.read()
                            fsize = len(data)
                            if fsize < 800_000 or fsize in used_sizes:
                                current_song_urls.add(cand_url)
                                current_song_urls.add(vid_token)
                                continue

                            with open(clip_path, "wb") as f:
                                f.write(data)

                            c_dur = self._get_clip_duration(clip_path)
                            if c_dur > 0.0 and c_dur < min_required_src_dur:
                                current_song_urls.add(cand_url)
                                current_song_urls.add(vid_token)
                                continue

                            # v5.0: la iluminación REAL del clip debe coincidir con la hora del día
                            light_ok, c_luma = self._clip_matches_lighting(clip_path, time_of_day)
                            if not light_ok and enforce_light:
                                light_rejected_urls.add(cand_url)
                                light_rejected_urls.add(vid_token)
                                lighting_rejects += 1
                                continue

                            current_song_urls.add(cand_url)
                            current_song_urls.add(vid_token)
                            other_songs_urls.add(cand_url)
                            other_songs_urls.add(vid_token)
                            used_sizes.add(fsize)
                            session_urls.append(cand_url)
                            session_urls.append(vid_token)
                            clip_paths.append(clip_path)
                            downloaded = True
                            new_manifest[clip_path.name] = {
                                "sig": scene_sig,
                                "urls": [cand_url, vid_token],
                                "query": q,
                                "lyric": sc["lyric"],
                                "luma": round(c_luma, 1),
                            }
                            src_label = "Pexels HD" if "pexels.com" in cand_url else "Pixabay HD"
                            print(f"      ✓ [{src_label}] {clip_path.name} ({fsize / (1024*1024):.1f} MB | {c_dur:.1f}s)")
                            break
                        except Exception as dl_err:
                            logger.debug("Fallo descarga %s: %s", cand_url, dl_err)

                    if downloaded:
                        break
                if downloaded:
                    break

            if not downloaded:
                print(f"      🎨 [IA Cinema Fallback] Generando plano cinematográfico para: '{queries[0]}'")
                fb_prompt = (
                    f"Cinematic photorealistic shot of {queries[0]}, authentic {theme_info.get('target_country', 'tropical')} setting, "
                    f"warm golden hour lighting, 8k resolution, award-winning cinematography"
                )
                ai_ok = self._generate_ai_cinema_clip(fb_prompt, clip_path, duration=min_required_src_dur)
                if ai_ok:
                    c_dur = self._get_clip_duration(clip_path)
                    fsize = clip_path.stat().st_size
                    used_sizes.add(fsize)
                    clip_paths.append(clip_path)
                    downloaded = True
                    new_manifest[clip_path.name] = {
                        "sig": scene_sig,
                        "urls": ["ai_cinema_fallback"],
                        "query": queries[0],
                        "lyric": sc["lyric"],
                        "luma": 120.0,
                    }
                    print(f"      ✓ [IA Cinema Fallback] {clip_path.name} ({fsize / (1024*1024):.1f} MB | {c_dur:.1f}s)")

            if not downloaded and clip_paths:
                fallback_src = clip_paths[i % len(clip_paths)]
                shutil.copy2(fallback_src, clip_path)
                clip_paths.append(clip_path)

            time.sleep(0.12)

        try:
            manifest_file.write_text(json.dumps(new_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        if lighting_rejects:
            print(f"   💡 [Filtro de Iluminación v5.0] {lighting_rejects} clips descartados por no coincidir con la hora del día ({time_of_day})")

        if session_urls:
            self._save_used_registry(song_key, session_urls)

        return clip_paths

    def fetch_thematic_broll(self, queries: List[str], count: int, cache_dir: Optional[Path] = None) -> List[Path]:
        """Método de compatibilidad para llamadas externas."""
        target_dir = cache_dir if cache_dir else self.scratch_dir
        dummy_scenes = [
            {"duration": 4.0, "lyric": q, "queries": [q], "is_chorus": False, "is_chorus_drop": False}
            for q in (queries * ((count // max(1, len(queries))) + 1))[:count]
        ]
        theme_info = LYRICAL_THEMES["TROPICAL_COASTAL"]
        return self.fetch_timeline_broll(dummy_scenes, theme_info, target_dir, target_dir.name)

    def _clean_official_lyrics_lines(self, lyrics_text: str) -> List[str]:
        """Extrae los versos reales de 5_LETRA_COMPLETA.txt ignorando encabezados como [verse], [chorus], etc."""
        lines = []
        for idx, raw in enumerate(lyrics_text.splitlines()):
            s = raw.strip()
            if not s:
                continue
            if idx == 0 and (any(sep in s for sep in ("—", "-", "–", "?")) or "MALEC" in s.upper() or "KAIJU" in s.upper()) and s.isupper():
                continue
            if s.startswith("[") and s.endswith("]"):
                continue
            lines.append(s)
        return lines

    def enrich_word_timestamps(
        self,
        audio_path: Path,
        aligned_lines: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Calcula los timestamps exactos palabra por palabra (word.start, word.end) analizando
        la envolvente acústica de frecuencias vocales (300Hz-3400Hz) y las pausas de puntuación/respiración
        dentro de cada verso para que el Karaoke (\\kf + \\k) sincronice síncopas y pausas reales.
        """
        import numpy as np

        cmd = [
            "ffmpeg", "-v", "error", "-i", str(audio_path),
            "-af", "highpass=f=300,lowpass=f=3400",
            "-ar", "16000", "-ac", "1", "-f", "f32le", "-"
        ]
        res = subprocess.run(cmd, capture_output=True)
        sr = 16000
        vocal_audio = (
            np.frombuffer(res.stdout, dtype=np.float32)
            if res.returncode == 0 and len(res.stdout) > 0
            else np.zeros(sr * 300, dtype=np.float32)
        )

        def word_phonetic_weight(w: str) -> float:
            clean = re.sub(r"[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ]", "", w)
            if not clean:
                return 1.5
            vowels = len(re.findall(r"[aeiouáéíóúüAEIOUÁÉÍÓÚÜ]+", clean))
            weight = max(1, vowels) * 1.8 + len(clean) * 0.45
            if w.endswith(("!", "?", ",", ";", ":", ")")):
                weight += 0.6
            return weight

        for line in aligned_lines:
            l_start = float(line["start"])
            l_end = float(line["end"])
            txt = line["text"].strip()
            raw_words = txt.split()
            if not raw_words:
                line["words"] = []
                continue

            s_idx = max(0, int(l_start * sr))
            e_idx = min(len(vocal_audio), int(l_end * sr))
            seg = vocal_audio[s_idx:e_idx]
            hop = int(0.02 * sr)  # ventanas de 20ms

            if len(seg) > hop * 3:
                rms = np.array([
                    float(np.sqrt(np.mean(seg[i:i + hop] ** 2) + 1e-9))
                    for i in range(0, len(seg) - hop, hop)
                ])
                p20 = float(np.percentile(rms, 20))
                p85 = float(np.percentile(rms, 85))
                thresh = p20 + 0.20 * max(1e-6, p85 - p20)
                active_idx = np.where(rms > thresh)[0]
                if len(active_idx) > 0:
                    onset_delay = min(0.38, max(0.0, float(active_idx[0]) * 0.02))
                    tail_trim = min(0.55, max(0.08, (l_end - l_start) - float(active_idx[-1] + 2) * 0.02))
                else:
                    onset_delay = 0.06
                    tail_trim = max(0.12, (l_end - l_start) * 0.12)
            else:
                rms = np.ones(10, dtype=np.float32)
                onset_delay = 0.05
                tail_trim = max(0.10, (l_end - l_start) * 0.12)

            v_start = round(l_start + onset_delay, 2)
            v_end = round(max(v_start + 0.45, l_end - tail_trim), 2)
            active_dur = max(0.40, v_end - v_start)

            # Detectar pausas internas de fraseo (comas, paréntesis, signos de exclamación intermedios)
            pause_after_indices: Dict[int, float] = {}
            for wi in range(len(raw_words) - 1):
                w_cur = raw_words[wi]
                w_nxt = raw_words[wi + 1]
                if w_cur.endswith((",", ";", ":", "!", "?", ")")) or w_nxt.startswith("("):
                    pause_after_indices[wi] = 0.18 if len(raw_words) >= 4 else 0.14

            total_pause_sec = min(active_dur * 0.28, sum(pause_after_indices.values()))
            if total_pause_sec > 0 and sum(pause_after_indices.values()) > 0:
                scale_p = total_pause_sec / sum(pause_after_indices.values())
                pause_after_indices = {k: round(v * scale_p, 2) for k, v in pause_after_indices.items()}

            singing_dur = max(0.30, active_dur - sum(pause_after_indices.values()))
            weights = [word_phonetic_weight(w) for w in raw_words]
            total_w = max(0.1, sum(weights))

            word_items: List[Dict[str, Any]] = []
            cursor = v_start
            for wi, (w_str, w_weight) in enumerate(zip(raw_words, weights)):
                w_dur = max(0.08, singing_dur * (w_weight / total_w))
                w_st = round(cursor, 2)
                w_en = round(min(l_end, cursor + w_dur), 2)
                if w_en <= w_st:
                    w_en = round(w_st + 0.08, 2)
                word_items.append({
                    "word": w_str,
                    "start": w_st,
                    "end": w_en
                })
                cursor = w_en + pause_after_indices.get(wi, 0.0)

            line["words"] = word_items

        return aligned_lines

    @staticmethod
    def _norm_phonetic(s: str) -> str:
        s = s.lower()
        for a, b in [("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")]:
            s = s.replace(a, b)
        s = s.replace("v", "b").replace("z", "s").replace("ll", "y").replace("h", "")
        s = re.sub(r"[^a-z0-9\s]", "", s)
        return re.sub(r"\s+", " ", s).strip()

    @classmethod
    def _word_sim(cls, w1: str, w2: str) -> float:
        p1 = cls._norm_phonetic(w1)
        p2 = cls._norm_phonetic(w2)
        if not p1 or not p2:
            return 0.0
        if p1 == p2:
            return 1.0
        if len(p1) >= 3 and len(p2) >= 3 and (p1 in p2 or p2 in p1):
            return 0.85
        return difflib.SequenceMatcher(None, p1, p2).ratio()

    @classmethod
    def _filter_raw_whisper_words(cls, segments: Any, total_dur: float) -> List[Dict[str, Any]]:
        from collections import Counter
        words: List[Dict[str, Any]] = []
        for s in segments:
            seg_words: List[Dict[str, Any]] = []
            for w in (s.words or []):
                wt = w.word.strip()
                if not wt or "¶" in wt or "♪" in wt:
                    continue
                if w.end - w.start <= 0.02:
                    continue
                pn = cls._norm_phonetic(wt)
                if not pn:
                    continue
                if pn in ("suscribete", "canal", "adios") and w.start > total_dur - 15.0:
                    continue
                seg_words.append({
                    "word": wt,
                    "norm": pn,
                    "start": round(float(w.start), 2),
                    "end": round(float(w.end), 2),
                })
            if len(seg_words) >= 3:
                top_tok, top_cnt = Counter(x["norm"] for x in seg_words).most_common(1)[0]
                if len(top_tok) <= 3 and top_cnt >= max(3, int(len(seg_words) * 0.65)):
                    continue
            words.extend(seg_words)
        if len(words) >= 2 and words[-1]["norm"] in ("no", "ah", "oh") and (words[-1]["start"] - words[-2]["end"]) > 5.0:
            words.pop()
        return words

    @classmethod
    def _extract_whisper_words_dual(cls, model: Any, audio_data: Any, off_lines: List[str], total_dur: float) -> List[Dict[str, Any]]:
        prompt = " / ".join(off_lines[:8]) if off_lines else None
        segs_a, _ = model.transcribe(
            audio_data,
            language="es",
            word_timestamps=True,
            initial_prompt=prompt,
            condition_on_previous_text=False,
            no_speech_threshold=0.95,
            log_prob_threshold=None,
            compression_ratio_threshold=None,
            beam_size=5,
            temperature=0.0,
        )
        words_a = cls._filter_raw_whisper_words(segs_a, total_dur)

        segs_b, _ = model.transcribe(
            audio_data,
            language="es",
            word_timestamps=True,
            initial_prompt=None,
            condition_on_previous_text=False,
            no_speech_threshold=0.95,
            log_prob_threshold=None,
            compression_ratio_threshold=None,
            beam_size=5,
            temperature=0.0,
        )
        words_b = cls._filter_raw_whisper_words(segs_b, total_dur)

        if not words_a:
            return words_b
        if not words_b:
            return words_a

        gaps: List[Tuple[float, float]] = []
        if words_a[0]["start"] > 2.5:
            gaps.append((0.0, words_a[0]["start"] - 0.20))
        for k in range(len(words_a) - 1):
            g_st = words_a[k]["end"]
            g_en = words_a[k + 1]["start"]
            if g_en - g_st >= 2.2:
                gaps.append((g_st + 0.15, g_en - 0.15))
        if total_dur - words_a[-1]["end"] > 3.0:
            gaps.append((words_a[-1]["end"] + 0.20, total_dur))

        merged = list(words_a)
        for wb in words_b:
            if any(wb["start"] >= gst and wb["end"] <= gen for gst, gen in gaps):
                merged.append(wb)
        merged.sort(key=lambda x: (x["start"], x["end"]))
        return merged

    @classmethod
    def _align_words_to_official_lines(cls, w_stream: List[Dict[str, Any]], off_lines: List[str]) -> List[Tuple[int, str, int, int, float]]:
        N = len(w_stream)
        M = len(off_lines)
        if N == 0 or M == 0:
            return []

        line_norms = [cls._norm_phonetic(l) for l in off_lines]
        line_word_counts = [max(1, len(l.split())) for l in off_lines]

        INF = -1e9
        dp = [[INF] * (N + 1) for _ in range(M + 1)]
        parent: List[List[Optional[Tuple[int, int, Any]]]] = [[None] * (N + 1) for _ in range(M + 1)]
        dp[0][0] = 0.0

        for m in range(M + 1):
            for i in range(N + 1):
                if dp[m][i] <= INF / 2:
                    continue

                if i < N:
                    skip_w_score = dp[m][i] - 0.08
                    if skip_w_score > dp[m][i + 1]:
                        dp[m][i + 1] = skip_w_score
                        parent[m][i + 1] = (m, i, "skip_w")

                if m == M:
                    continue

                skip_line_score = dp[m][i] - 0.05
                if skip_line_score > dp[m + 1][i]:
                    dp[m + 1][i] = skip_line_score
                    parent[m + 1][i] = (m, i, "skip_line")

                target_str = line_norms[m]
                target_wc = line_word_counts[m]
                min_span = max(2, int(target_wc * 0.55))
                max_span = min(N - i, target_wc + 4)

                for span in range(min_span, max_span + 1):
                    j = i + span
                    max_internal_gap = 0.0
                    for k in range(i, j - 1):
                        gap = w_stream[k + 1]["start"] - w_stream[k]["end"]
                        if gap > max_internal_gap:
                            max_internal_gap = gap
                    if max_internal_gap > 2.8:
                        break

                    # Restricción estricta de frontera: si la última palabra del span actual
                    # coincide fonéticamente con la PRIMERA palabra del verso siguiente, se rechaza
                    # para evitar que este verso le 'robe' palabras al siguiente.
                    if m + 1 < M:
                        next_first_word = off_lines[m + 1].split()[0]
                        curr_last_word = off_lines[m].split()[-1]
                        cand_last_word = w_stream[j - 1]["word"]
                        if cls._word_sim(next_first_word, cand_last_word) >= 0.65 and cls._word_sim(curr_last_word, cand_last_word) < 0.40:
                            continue

                    cand_str = " ".join(w_stream[k]["norm"] for k in range(i, j))
                    sim = difflib.SequenceMatcher(None, target_str, cand_str).ratio()
                    first_sim = cls._word_sim(off_lines[m].split()[0], w_stream[i]["word"])
                    last_sim = cls._word_sim(off_lines[m].split()[-1], w_stream[j - 1]["word"])

                    if sim < 0.50 and (sim < 0.44 or (first_sim + last_sim) < 1.25):
                        continue

                    len_pen = abs(span - target_wc) * 0.06
                    gap_pen = max(0.0, max_internal_gap - 1.0) * 0.30

                    pause_bonus = 0.0
                    if j < N:
                        after_gap = w_stream[j]["start"] - w_stream[j - 1]["end"]
                        if after_gap >= 0.20:
                            pause_bonus = min(0.16, after_gap * 0.20)
                    else:
                        pause_bonus = 0.10

                    if i > 0:
                        before_gap = w_stream[i]["start"] - w_stream[i - 1]["end"]
                        if before_gap >= 0.20:
                            pause_bonus += min(0.12, before_gap * 0.15)

                    net_reward = (sim * 1.50 + first_sim * 0.22 + last_sim * 0.28 + pause_bonus - len_pen - gap_pen) - 0.82
                    if net_reward <= 0:
                        continue

                    total_sc = dp[m][i] + net_reward
                    if total_sc > dp[m + 1][j]:
                        dp[m + 1][j] = total_sc
                        parent[m + 1][j] = (m, i, ("match", i, j, round(sim, 2)))

        best_end_i = max(range(N + 1), key=lambda idx: dp[M][idx])
        matches: List[Tuple[int, str, int, int, float]] = []
        curr_m, curr_i = M, best_end_i
        while curr_m > 0 or curr_i > 0:
            p = parent[curr_m][curr_i]
            if not p:
                break
            prev_m, prev_i, action = p
            if isinstance(action, tuple) and action[0] == "match":
                _, wi_start, wi_end, sim_val = action
                matches.append((prev_m, off_lines[prev_m], wi_start, wi_end, sim_val))
            curr_m, curr_i = prev_m, prev_i

        matches.reverse()
        return matches

    @classmethod
    def _map_official_words_to_whisper_span(cls, off_line: str, w_span: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        import numpy as np
        raw_words = off_line.strip().split()
        if not raw_words or not w_span:
            return []
        if len(raw_words) == len(w_span):
            out = []
            cursor = float(w_span[0]["start"])
            for rw, ww in zip(raw_words, w_span):
                st = round(max(cursor, float(ww["start"])), 2)
                en = round(max(st + 0.08, float(ww["end"])), 2)
                out.append({"word": rw, "start": st, "end": en})
                cursor = en
            return out

        w_chars = [max(1, len(cls._norm_phonetic(x["word"]))) for x in w_span]
        tot_w_chars = sum(w_chars)
        anchors_x: List[float] = []
        anchors_t: List[float] = []
        cum = 0
        for ww, wc in zip(w_span, w_chars):
            f0 = cum / tot_w_chars
            cum += wc
            f1 = cum / tot_w_chars
            anchors_x.append(f0)
            anchors_t.append(float(ww["start"]))
            anchors_x.append(f1)
            anchors_t.append(float(ww["end"]))

        off_chars = [max(1, len(cls._norm_phonetic(rw))) for rw in raw_words]
        tot_off_chars = sum(off_chars)
        out = []
        cum_off = 0
        cursor = float(w_span[0]["start"])
        for rw, oc in zip(raw_words, off_chars):
            c0 = cum_off / tot_off_chars
            cum_off += oc
            c1 = cum_off / tot_off_chars
            t0 = float(np.interp(c0, anchors_x, anchors_t))
            t1 = float(np.interp(c1, anchors_x, anchors_t))
            st = round(max(cursor, t0), 2)
            en = round(max(st + 0.08, t1), 2)
            out.append({"word": rw, "start": st, "end": en})
            cursor = en
        return out

    def align_lyrics(self, audio_path: Path, lyrics_text: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Alineador Forzado Fonético por Flujo de Palabras (v4.0 Dual-Pass Whisper + Programación Dinámica):
        - Extrae el flujo continuo de palabras reales cantadas en el audio (sin depender de la
          segmentación arbitraria de Whisper que agrupaba 3-6 versos en un solo subtítulo).
        - Alinea globalmente cada verso oficial de 5_LETRA_COMPLETA.txt contra las palabras cantadas,
          descartando automáticamente estrofas no cantadas en audios antiguos y garantizando 1 solo
          verso limpio por subtítulo sincronizado a nivel de centésima de segundo.
        """
        print("🎙️ [Aligner v4.0] Alineando letra y voz palabra por palabra (Doble Pasada + DP Fonético)...")
        import numpy as np

        cmd = ["ffmpeg", "-v", "error", "-i", str(audio_path), "-ar", "16000", "-ac", "1", "-f", "f32le", "-"]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg no pudo decodificar el audio para Whisper: {res.stderr}")

        audio_data = np.frombuffer(res.stdout, dtype=np.float32)
        total_dur = round(len(audio_data) / 16000.0, 2)

        from faster_whisper import WhisperModel
        model = WhisperModel("base", device="cpu", compute_type="int8")

        official_lines = self._clean_official_lyrics_lines(lyrics_text) if lyrics_text else []
        w_stream = self._extract_whisper_words_dual(model, audio_data, official_lines, total_dur)

        aligned_lines: List[Dict[str, Any]] = []
        if official_lines and w_stream:
            matches = self._align_words_to_official_lines(w_stream, official_lines)
            matched_by_idx: Dict[int, Dict[str, Any]] = {}
            for idx_m, (line_idx, off_line, wi_s, wi_e, sim_val) in enumerate(matches):
                w_span = w_stream[wi_s:wi_e]
                mapped_words = self._map_official_words_to_whisper_span(off_line, w_span)
                if not mapped_words:
                    continue
                raw_st = mapped_words[0]["start"]
                raw_en = mapped_words[-1]["end"]

                # Sincronización acústica milimétrica: onset y offset limpios sin arrastre artificial
                prev_en = aligned_lines[-1]["end"] if aligned_lines else 0.0
                next_st = float(w_stream[matches[idx_m + 1][2]]["start"]) if (idx_m + 1) < len(matches) else total_dur
                st = round(max(prev_en + 0.02, raw_st), 2)
                en = round(min(next_st - 0.04, raw_en), 2)
                if en <= st:
                    en = round(raw_en, 2)

                item = {
                    "line_idx": line_idx,
                    "wi_s": wi_s,
                    "wi_e": wi_e,
                    "start": st,
                    "end": en,
                    "text": off_line,
                    "words": mapped_words,
                    "sim": sim_val,
                    "aligner_version": "5.0",
                }
                aligned_lines.append(item)
                matched_by_idx[line_idx] = item

            # Recuperación garantizada del 100% de las estrofas cantadas (cuando la letra tiene la estructura de <= 24 versos):
            # Si algún verso fue omitido por baja similitud fonética de Whisper (ej. puente o cierre con ukelele/coros),
            # se interpola en su hueco acústico real entre el verso anterior y el siguiente usando la banda vocal 300-3400Hz.
            M_total = len(official_lines)
            if 0 < len(matched_by_idx) < M_total and M_total <= 24:
                full_aligned: List[Dict[str, Any]] = []
                m_cursor = 0
                while m_cursor < M_total:
                    if m_cursor in matched_by_idx:
                        full_aligned.append(matched_by_idx[m_cursor])
                        m_cursor += 1
                        continue
                    m_end = m_cursor
                    while (m_end + 1) < M_total and (m_end + 1) not in matched_by_idx:
                        m_end += 1
                    n_miss = m_end - m_cursor + 1

                    prev_item = full_aligned[-1] if full_aligned else None
                    next_item = matched_by_idx.get(m_end + 1)
                    gap_st = round((prev_item["end"] + 0.22) if prev_item else max(8.0, float(w_stream[0]["start"]) - 3.6 * n_miss), 2)
                    gap_en = round(
                        (next_item["start"] - 0.18)
                        if next_item
                        else min(total_dur - 1.2, max(gap_st + 3.4 * n_miss, float(w_stream[-1]["end"]) + 0.4)),
                        2,
                    )
                    if gap_en <= gap_st + 0.6 * n_miss:
                        gap_en = round(min(total_dur - 0.5, gap_st + 3.0 * n_miss), 2)

                    wi_l = prev_item["wi_e"] if prev_item else 0
                    wi_r = next_item["wi_s"] if next_item else len(w_stream)
                    avail_words = w_stream[wi_l:wi_r] if wi_r > wi_l else []

                    span_dur = max(0.8 * n_miss, gap_en - gap_st)
                    step_dur = min(4.2, span_dur / n_miss)
                    for k_idx in range(n_miss):
                        cur_m = m_cursor + k_idx
                        off_l = official_lines[cur_m]
                        sub_w = []
                        if len(avail_words) >= n_miss:
                            w0 = int(round(k_idx * len(avail_words) / n_miss))
                            w1 = int(round((k_idx + 1) * len(avail_words) / n_miss))
                            sub_w = avail_words[w0:max(w0 + 1, w1)]
                        if sub_w:
                            mapped_w = self._map_official_words_to_whisper_span(off_l, sub_w)
                            l_st = round(max(gap_st, mapped_w[0]["start"]), 2)
                            l_en = round(min(gap_en, mapped_w[-1]["end"]), 2)
                            if l_en <= l_st:
                                l_en = round(l_st + 2.4, 2)
                        else:
                            l_st = round(gap_st + k_idx * step_dur, 2)
                            l_en = round(min(gap_en, l_st + step_dur - 0.12), 2)
                            if l_en <= l_st:
                                l_en = round(l_st + 1.8, 2)
                            dummy = [{" start": l_st, "end": l_en, "text": off_l}]
                            dummy[0]["start"] = l_st
                            enriched = self.enrich_word_timestamps(audio_path, dummy)
                            mapped_w = enriched[0].get("words", [])
                            if mapped_w:
                                l_st = mapped_w[0]["start"]
                                l_en = mapped_w[-1]["end"]
                        rec_item = {
                            "line_idx": cur_m,
                            "wi_s": wi_l,
                            "wi_e": wi_r,
                            "start": l_st,
                            "end": l_en,
                            "text": off_l,
                            "words": mapped_w,
                            "sim": 0.75,
                            "aligner_version": "5.0",
                        }
                        full_aligned.append(rec_item)
                    m_cursor = m_end + 1

                for clean_it in full_aligned:
                    clean_it.pop("line_idx", None)
                    clean_it.pop("wi_s", None)
                    clean_it.pop("wi_e", None)
                aligned_lines = full_aligned
            else:
                for clean_it in aligned_lines:
                    clean_it.pop("line_idx", None)
                    clean_it.pop("wi_s", None)
                    clean_it.pop("wi_e", None)

        if not aligned_lines and w_stream:
            # Fallback sin letra oficial: agrupar en frases cortas de máximo 6 palabras o pausa >= 0.65s
            chunk: List[Dict[str, Any]] = []
            for w_item in w_stream:
                if chunk and (len(chunk) >= 6 or (w_item["start"] - chunk[-1]["end"]) >= 0.65):
                    aligned_lines.append({
                        "start": round(max(0.0, chunk[0]["start"] - 0.10), 2),
                        "end": round(chunk[-1]["end"] + 0.15, 2),
                        "text": " ".join(x["word"] for x in chunk),
                        "words": [{"word": x["word"], "start": x["start"], "end": x["end"]} for x in chunk],
                        "aligner_version": "4.0",
                    })
                    chunk = []
                chunk.append(w_item)
            if chunk:
                aligned_lines.append({
                    "start": round(max(0.0, chunk[0]["start"] - 0.10), 2),
                    "end": round(chunk[-1]["end"] + 0.15, 2),
                    "text": " ".join(x["word"] for x in chunk),
                    "words": [{"word": x["word"], "start": x["start"], "end": x["end"]} for x in chunk],
                    "aligner_version": "4.0",
                })

        print(f"   ✓ [Aligner v4.0] {len(aligned_lines)}/{len(official_lines) or len(aligned_lines)} versos cantados sincronizados al centisegundo.")
        return aligned_lines

    def build_ass_subtitles(
        self,
        aligned_lines: List[Dict[str, Any]],
        title: str,
        artist: str,
        accent_color: str,
        is_short: bool,
        out_ass_path: Path,
        subtitle_tag: str = "VIDEOCLIP OFICIAL   •   TROPI-POP ACÚSTICO",
        total_duration: float = 0.0,
    ) -> Path:
        """
        Crea subtítulos ASS estilizados con tarjeta de apertura de lujo, tarjeta de cierre (Outro)
        y efecto Karaoke progresivo palabra por palabra (\\kf + \\k) con pausas acústicas reales.
        """
        w = 1080 if is_short else 1920
        h = 1920 if is_short else 1080
        accent_style = accent_color.rstrip("&")

        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: LyricMain,Montserrat,{60 if is_short else 48},{accent_style},&H00FFFFFF,&H00080E14,&H85000000,1,0,0,0,100,100,1.4,0,1,{5.2 if is_short else 3.8},{2.8 if is_short else 2.2},{5 if is_short else 2},60,60,{0 if is_short else 95},1
Style: Watermark,Montserrat,{30 if is_short else 24},&H60FFFFFF,&H000000FF,&H40000000,&H00000000,1,0,0,0,140,100,6.0,0,1,1.5,0.0,{2 if is_short else 3},40,40,{160 if is_short else 40},1
Style: TitleHero,Montserrat,{72 if is_short else 104},&H00FFFFFF,&H000000FF,&H00060C12,&HAA000000,1,0,0,0,100,100,{4 if is_short else 6},0,1,{5.0 if is_short else 5.0},{6.0 if is_short else 8.0},5,0,0,0,1
Style: TitleEyebrow,Montserrat,{28 if is_short else 28},{accent_style},&H000000FF,&H00060C12,&H80000000,1,0,0,0,110,100,{5 if is_short else 8},0,1,2.5,3.0,5,0,0,0,1
Style: TitleDivider,Montserrat,{22 if is_short else 26},{accent_style},&H000000FF,&H00060C12,&H80000000,1,0,0,0,100,100,4,0,1,2.0,3.0,5,0,0,0,1
Style: TitleCredits,Montserrat,{22 if is_short else 24},&H00F0F0F0,&H000000FF,&H00060C12,&H80000000,1,0,0,0,{105 if is_short else 110},100,{4 if is_short else 5},0,1,2.5,3.0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        event_lines = []
        brand_tag = f"{artist.upper()}   •   {title.upper()}"
        event_lines.append(f"Dialogue: 0,0:00:00.00,0:05:00.00,Watermark,,0,0,0,,{brand_tag}")

        def sec_to_ass(s: float) -> str:
            s = max(0.0, s)
            m, s_rem = divmod(s, 60)
            h_val, m = divmod(m, 60)
            cs = int(round((s_rem - int(s_rem)) * 100))
            if cs >= 100:
                cs = 99
            return f"{int(h_val)}:{int(m):02d}:{int(s_rem):02d}.{cs:02d}"

        # 1. Luxury Opening Title Sequence
        if not is_short:
            event_lines.append(f"Dialogue: 1,0:00:00.80,0:00:08.50,TitleEyebrow,,0,0,0,,{{\\fad(900,800)\\pos({w//2},430)}}✦   {artist.upper()}   ✦")
            event_lines.append(f"Dialogue: 1,0:00:01.10,0:00:08.50,TitleHero,,0,0,0,,{{\\fad(1100,800)\\pos({w//2},525)}}{title.upper()}")
            event_lines.append(f"Dialogue: 1,0:00:01.40,0:00:08.50,TitleDivider,,0,0,0,,{{\\fad(1300,800)\\pos({w//2},605)}}━━━━━   ★   ━━━━━")
            event_lines.append(f"Dialogue: 1,0:00:01.60,0:00:08.50,TitleCredits,,0,0,0,,{{\\fad(1500,800)\\pos({w//2},642)}}{subtitle_tag}")
        else:
            event_lines.append(f"Dialogue: 1,0:00:00.30,0:00:03.20,TitleEyebrow,,0,0,0,,{{\\fad(500,500)\\pos({w//2},460)}}✦   {artist.upper()}   ✦")
            event_lines.append(f"Dialogue: 1,0:00:00.50,0:00:03.20,TitleHero,,0,0,0,,{{\\fad(600,500)\\pos({w//2},535)}}{title.upper()}")
            event_lines.append(f"Dialogue: 1,0:00:00.70,0:00:03.20,TitleDivider,,0,0,0,,{{\\fad(700,500)\\pos({w//2},595)}}━━━━━   ★   ━━━━━")
            event_lines.append(f"Dialogue: 1,0:00:00.80,0:00:03.20,TitleCredits,,0,0,0,,{{\\fad(800,500)\\pos({w//2},630)}}🎧 ESCÚCHALA CON AUDÍFONOS")

        # 2. Karaoke Progresivo Palabra por Palabra con Pausas Vocales Reales (1 solo verso por subtítulo)
        for idx_line, line in enumerate(aligned_lines):
            st = sec_to_ass(line["start"])
            en = sec_to_ass(line["end"])
            txt = line["text"].strip()
            words = txt.split()
            if not words:
                continue

            word_objs = line.get("words")
            karaoke_parts = []
            if isinstance(word_objs, list) and len(word_objs) == len(words):
                cursor = float(line["start"])
                for idx_w, w_obj in enumerate(word_objs):
                    w_st = max(cursor, float(w_obj.get("start", cursor)))
                    w_en = max(w_st + 0.06, float(w_obj.get("end", w_st + 0.25)))
                    gap_cs = int(round((w_st - cursor) * 100))
                    sweep_cs = max(6, int(round((w_en - w_st) * 100)))
                    wait_prefix = f"{{\\k{gap_cs}}}" if gap_cs >= 4 else ""
                    karaoke_parts.append(f"{wait_prefix}{{\\kf{sweep_cs}}}{w_obj['word']}")
                    cursor = w_en
            else:
                dur_cs = max(30, int(round((line["end"] - line["start"]) * 100)))
                sweep_cs = max(20, int(dur_cs * 0.86))
                weights = [max(2, len(re.sub(r"[^a-zA-ZáéíóúÁÉÍÓÚñÑ]", "", w))) for w in words]
                total_w = max(1, sum(weights))
                for w_str, w_weight in zip(words, weights):
                    w_cs = max(6, int(round(sweep_cs * (w_weight / total_w))))
                    karaoke_parts.append(f"{{\\kf{w_cs}}}{w_str}")

            # Balanceo inteligente en 2 renglones cuando el verso es largo en Shorts (9:16) o 16:9
            wrap_char_limit = 26 if is_short else 46
            wrap_word_min = 5 if is_short else 7
            if len(txt) > wrap_char_limit and len(words) >= wrap_word_min:
                best_split = len(words) // 2
                best_diff = 999
                for sp in range(2, len(words) - 1):
                    l1_len = len(" ".join(words[:sp]))
                    l2_len = len(" ".join(words[sp:]))
                    if abs(l1_len - l2_len) < best_diff:
                        best_diff = abs(l1_len - l2_len)
                        best_split = sp
                karaoke_text = " ".join(karaoke_parts[:best_split]) + r"\N" + " ".join(karaoke_parts[best_split:])
            else:
                karaoke_text = " ".join(karaoke_parts)

            pos_tag = f"{{\\fad(120,120)\\pos({w//2},1080)}}" if is_short else r"{\fad(120,120)}"
            event_lines.append(f"Dialogue: 1,{st},{en},LyricMain,,0,0,0,,{pos_tag}{karaoke_text}")

            # Indicador sutil durante solos instrumentales largos (>= 7.5s entre versos)
            if not is_short and (idx_line + 1) < len(aligned_lines):
                gap_next = float(aligned_lines[idx_line + 1]["start"]) - float(line["end"])
                if gap_next >= 7.5 and float(line["end"]) >= 8.5:
                    inst_st = max(8.8, float(line["end"]) + 1.2)
                    inst_en = float(aligned_lines[idx_line + 1]["start"]) - 1.0
                    if inst_en - inst_st >= 3.2:
                        event_lines.append(
                            f"Dialogue: 1,{sec_to_ass(inst_st)},{sec_to_ass(inst_en)},TitleCredits,,0,0,0,,"
                            f"{{\\fad(600,600)\\pos({w//2},{h - 95})}}♪   SOLO INSTRUMENTAL ACÚSTICO   ♪"
                        )

        # 3. Tarjeta de Cierre / Outro Cinematográfico en los últimos segundos
        if not is_short and total_duration > 20.0:
            last_lyric_end = float(aligned_lines[-1]["end"]) if aligned_lines else (total_duration - 5.0)
            outro_start = max(last_lyric_end + 0.25, total_duration - 4.4)
            outro_end = max(outro_start + 1.8, total_duration - 0.15)
            if outro_end - outro_start >= 1.8 and outro_start < total_duration - 1.0:
                st_out = sec_to_ass(outro_start)
                en_out = sec_to_ass(outro_end)
                event_lines.append(f"Dialogue: 2,{st_out},{en_out},TitleEyebrow,,0,0,0,,{{\\fad(650,650)\\pos({w//2},430)}}✦   {artist.upper()}   ✦")
                event_lines.append(f"Dialogue: 2,{st_out},{en_out},TitleHero,,0,0,0,,{{\\fad(750,650)\\pos({w//2},525)}}{title.upper()}")
                event_lines.append(f"Dialogue: 2,{st_out},{en_out},TitleDivider,,0,0,0,,{{\\fad(850,650)\\pos({w//2},605)}}━━━━━   ★   ━━━━━")
                event_lines.append(f"Dialogue: 2,{st_out},{en_out},TitleCredits,,0,0,0,,{{\\fad(950,650)\\pos({w//2},642)}}SUSCRÍBETE AL CANAL   •   ACTIVA LA CAMPANITA 🔔")

        with open(out_ass_path, "w", encoding="utf-8") as f:
            f.write(header + "\n".join(event_lines) + "\n")

        return out_ass_path

    def build_luxury_thumbnails(
        self,
        folder: Path,
        artist_name: str,
        track_title: str,
        theme_info: Dict[str, Any],
        clips: List[Path],
        force: bool = False,
    ) -> Optional[Path]:
        """
        Diseña y actualiza automáticamente:
        1. Miniatura Oficial de YouTube 16:9 (3_MINIATURA_YOUTUBE_ALTO_CTR.jpg - 1920x1080)
        2. Miniatura Oficial de YouTube Shorts 9:16 (4_MINIATURA_SHORTS_9_16.jpg - 1080x1920)
        3. Portada Cuadrada de Álbum 1:1 (PORTADA_ALBUM_CD_*.jpg - 1400x1400)
        Genera arte temático 100% original e inédito por IA (FLUX.1-schnell) alineado a la letra y el concepto de la canción.
        """
        from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

        is_malecon = "MALECON" in folder.name.upper() or artist_name.lower() == "malecón"
        brand_slug = "MALECON" if is_malecon else "KAIJU_PARK"

        # ── 1. GENERACIÓN / OBTENCIÓN DE ARTE DE FONDO TEMÁTICO ORIGINAL ──
        bg_16_9 = folder / "thumb_bg_16_9.jpg"
        bg_9_16 = folder / "thumb_bg_9_16.jpg"

        if force or not bg_16_9.exists() or not bg_9_16.exists():
            print(f"🎨 [Miniaturas] Generando arte de fondo temático único por IA para '{track_title}'...")
            try:
                root_banda = Path(r"C:\Users\PABLO\Desktop\Banda Msuical")
                if str(root_banda) not in sys.path:
                    sys.path.insert(0, str(root_banda))
                from engine.image_studio import KaijuImageStudio
                studio = KaijuImageStudio()

                deep_file = folder / "analisis_tematico_profundo.json"
                deep_data = {}
                if deep_file.exists():
                    try:
                        deep_data = json.loads(deep_file.read_text(encoding="utf-8"))
                    except Exception:
                        pass

                core_theme = deep_data.get("core_theme") or theme_info.get("theme_name") or f"Acoustic Latin Pop song '{track_title}'"
                setting = deep_data.get("geographic_and_cultural_setting") or theme_info.get("cultural_context") or ""
                must_features = deep_data.get("must_feature_elements") or theme_info.get("must_feature_elements") or []
                
                # Filtrar elementos que contengan personas para preservar la estética editorial limpia sin personas
                clean_features = [
                    f for f in must_features 
                    if not any(w in f.lower() for w in ["mother", "madre", "crowd", "people", "gente", "woman", "mujer", "man", "hombre", "child", "niño", "niña", "face", "cara", "family", "familia"])
                ]
                feats_str = ", ".join(clean_features[:4]) if clean_features else "wooden acoustic guitar, warm sea breeze, coastal promenade"

                if is_malecon:
                    prompt_16 = (
                        f"Cinematic masterpiece music video widescreen cover photo for the song '{track_title}' by Latin acoustic pop artist Malecón. "
                        f"Theme: {core_theme}. Setting: {setting}. Visual elements: {feats_str}. "
                        "Atmosphere: warm golden hour tropical sunlight, crystal clear atmosphere, breathtaking cinematic composition, "
                        "intense warm amber and turquoise colors, 35mm photography, high dynamic range. "
                        "SCENERY AND STILL LIFE ONLY. ABSOLUTELY NO PEOPLE, NO HUMANS, NO FACES, NO BODIES, NO TEXT, NO LOGOS."
                    )
                    prompt_9 = (
                        f"Cinematic vertical photography portrait composition for music video thumbnail for '{track_title}' by Latin acoustic pop artist Malecón. "
                        f"Theme: {core_theme}. Setting: {setting}. Visual elements: {feats_str}. "
                        "Atmosphere: warm golden hour tropical sunlight, vivid sunset glow, 35mm photography, vertical 9:16 composition. "
                        "SCENERY AND STILL LIFE ONLY. ABSOLUTELY NO PEOPLE, NO HUMANS, NO FACES, NO BODIES, NO TEXT, NO LOGOS."
                    )
                else:
                    prompt_16 = (
                        f"Epic cinematic music video cover artwork for 2000s punk rock band Kaiju Park. "
                        f"Song: '{track_title}'. Theme: {core_theme}. Gritty skate punk aesthetics, vibrant electric lighting, "
                        "anime monster style, masterpiece quality. NO text, NO logos."
                    )
                    prompt_9 = (
                        f"Epic vertical music video cover thumbnail for 2000s punk rock band Kaiju Park. "
                        f"Song: '{track_title}'. Theme: {core_theme}. Gritty skate punk aesthetics, vertical 9:16 composition. "
                        "NO text, NO logos."
                    )

                if not bg_16_9.exists() or force:
                    studio._generate_to_path(prompt_16, str(bg_16_9), aspect_ratio="16:9")
                if not bg_9_16.exists() or force:
                    studio._generate_to_path(prompt_9, str(bg_9_16), aspect_ratio="9:16")

                if bg_16_9.exists():
                    try:
                        shutil.copy2(bg_16_9, folder / "cover_art_ai.jpg")
                    except Exception:
                        pass
            except Exception as gen_err:
                logger.warning(f"No se pudo generar arte IA para miniaturas: {gen_err}")

        # Fallback a clips o portada existente
        if not bg_16_9.exists():
            bg_cand = folder / "cover_art_ai.jpg"
            if bg_cand.exists():
                bg_16_9 = bg_cand
            elif clips:
                tmp_frame = self.scratch_dir / f"thumb_frame_{folder.name}.jpg"
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "1.5", "-i", str(clips[0]), "-frames:v", "1", str(tmp_frame)],
                    capture_output=True
                )
                if tmp_frame.exists():
                    bg_16_9 = tmp_frame

        if not bg_9_16.exists():
            bg_9_16 = bg_16_9

        if not bg_16_9.exists():
            logger.warning("No hay imagen de fondo disponible para miniaturas.")
            return None

        # ── 2. CONFIGURACIÓN TIPOGRÁFICA Y PALETA DE COLOR ──
        fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
        font_bold_path = fonts_dir / "Montserrat-Bold.ttf"
        if not font_bold_path.exists():
            font_bold_path = Path(r"C:\Windows\Fonts\arialbd.ttf")

        wave_hex = theme_info.get("wave_hex", "0xFFE082").replace("0x", "")
        try:
            accent_rgb = (int(wave_hex[0:2], 16), int(wave_hex[2:4], 16), int(wave_hex[4:6], 16))
        except Exception:
            accent_rgb = (245, 158, 11) if is_malecon else (255, 224, 130)

        subtitle_tag = theme_info.get("subtitle_tag", "VIDEOCLIP OFICIAL   •   SESIÓN ACÚSTICA" if is_malecon else "VIDEOCLIP OFICIAL   •   ESTRENO EXCLUSIVO")

        def draw_star(draw_ctx: ImageDraw.ImageDraw, cx: int, cy: int, r_out: int, r_in: int, color: Tuple[int, int, int]) -> None:
            pts = [
                (cx, cy - r_out), (cx + r_in, cy - r_in),
                (cx + r_out, cy), (cx + r_in, cy + r_in),
                (cx, cy + r_out), (cx - r_in, cy + r_in),
                (cx - r_out, cy), (cx - r_in, cy - r_in),
            ]
            draw_ctx.polygon([(x + 2, y + 3) for x, y in pts], fill=(0, 0, 0, 210))
            draw_ctx.polygon(pts, fill=color)

        # ── 3. RENDER CARD 16:9 (1920x1080) ──
        def render_card_16_9(src_file: Path, out_path: Path):
            raw_img = Image.open(src_file).convert("RGB")
            src_w, src_h = raw_img.size
            target_w, target_h = 1920, 1080
            target_ratio = target_w / target_h
            src_ratio = src_w / src_h

            if src_ratio > target_ratio:
                new_w = int(src_h * target_ratio)
                left = (src_w - new_w) // 2
                cropped = raw_img.crop((left, 0, left + new_w, src_h))
            else:
                new_h = int(src_w / target_ratio)
                top = int((src_h - new_h) * 0.5)
                cropped = raw_img.crop((0, top, src_w, top + new_h))

            canvas = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
            canvas = ImageEnhance.Color(canvas).enhance(1.22)
            canvas = ImageEnhance.Contrast(canvas).enhance(1.10)
            canvas = ImageEnhance.Brightness(canvas).enhance(1.05)

            overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            ov_draw = ImageDraw.Draw(overlay)

            grad_start_y = int(target_h * 0.48)
            for y in range(grad_start_y, target_h):
                prog = (y - grad_start_y) / max(1, (target_h - grad_start_y))
                alpha = int(min(235, (prog ** 1.35) * 230))
                ov_draw.line([(0, y), (target_w, y)], fill=(8, 12, 18, alpha))

            for y in range(0, int(target_h * 0.18)):
                prog = 1.0 - (y / max(1, int(target_h * 0.18)))
                alpha = int((prog ** 1.6) * 110)
                ov_draw.line([(0, y), (target_w, y)], fill=(8, 12, 18, alpha))

            composed = Image.alpha_composite(canvas.convert("RGBA"), overlay)
            draw = ImageDraw.Draw(composed)

            f_badge = ImageFont.truetype(str(font_bold_path), 24)
            f_artist = ImageFont.truetype(str(font_bold_path), 46)
            title_len = len(track_title)
            base_title_sz = 112
            if title_len > 18:
                base_title_sz = int(base_title_sz * (18.0 / title_len))
            f_title = ImageFont.truetype(str(font_bold_path), max(62, base_title_sz))
            f_sub = ImageFont.truetype(str(font_bold_path), 24)

            badge_text = "VIDEOCLIP OFICIAL   •   FULL HD"
            bx1, by1, bx2, by2 = draw.textbbox((0, 0), badge_text, font=f_badge)
            bw, bh = bx2 - bx1, by2 - by1
            dot_space = 26
            pad_x, pad_y = 26, 14
            total_pill_w = bw + dot_space + pad_x * 2
            total_pill_h = bh + pad_y * 2
            pill_x = 56
            pill_y = 46
            draw.rounded_rectangle(
                [pill_x, pill_y, pill_x + total_pill_w, pill_y + total_pill_h],
                radius=total_pill_h // 2,
                fill=(10, 14, 22, 190),
                outline=(*accent_rgb, 230),
                width=2
            )
            dot_cx = pill_x + pad_x + 6
            dot_cy = pill_y + total_pill_h // 2
            draw.ellipse([dot_cx - 6, dot_cy - 6, dot_cx + 6, dot_cy + 6], fill=(*accent_rgb, 255))
            draw.text((pill_x + pad_x + dot_space - bx1, pill_y + pad_y - by1), badge_text, font=f_badge, fill=(255, 255, 255, 250))

            artist_label = artist_name.upper()
            ax1, ay1, ax2, ay2 = draw.textbbox((0, 0), artist_label, font=f_artist)
            aw, ah = ax2 - ax1, ay2 - ay1
            artist_x = (target_w - aw) // 2 - ax1
            artist_y = int(target_h * 0.63) - ay1
            real_ax1, real_ay1, real_ax2, real_ay2 = draw.textbbox((artist_x, artist_y), artist_label, font=f_artist)
            mid_ay = (real_ay1 + real_ay2) // 2

            for dx, dy in [(-3, 3), (3, 3), (0, 4), (0, -2)]:
                draw.text((artist_x + dx, artist_y + dy), artist_label, font=f_artist, fill=(0, 0, 0, 235))
            draw.text((artist_x, artist_y), artist_label, font=f_artist, fill=(*accent_rgb, 255))

            star_offset = 36
            draw_star(draw, real_ax1 - star_offset, mid_ay, 12, 5, (*accent_rgb, 255))
            draw_star(draw, real_ax2 + star_offset, mid_ay, 12, 5, (*accent_rgb, 255))

            line_len = 130
            draw.line([(real_ax1 - star_offset - line_len - 20, mid_ay + 2), (real_ax1 - star_offset - 20, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax1 - star_offset - line_len - 20, mid_ay), (real_ax1 - star_offset - 20, mid_ay)], fill=(*accent_rgb, 225), width=3)
            draw.line([(real_ax2 + star_offset + 20, mid_ay + 2), (real_ax2 + star_offset + 20 + line_len, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax2 + star_offset + 20, mid_ay), (real_ax2 + star_offset + 20 + line_len, mid_ay)], fill=(*accent_rgb, 225), width=3)

            title_label = track_title.upper()
            tx1, ty1, tx2, ty2 = draw.textbbox((0, 0), title_label, font=f_title)
            tw, th = tx2 - tx1, ty2 - ty1
            title_x = (target_w - tw) // 2 - tx1
            title_y = real_ay2 + 24 - ty1

            for offset in range(12, 0, -2):
                draw.text((title_x, title_y + offset), title_label, font=f_title, fill=(4, 8, 14, 220))
            for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)]:
                draw.text((title_x + dx, title_y + dy), title_label, font=f_title, fill=(8, 12, 18, 245))
            draw.text((title_x, title_y), title_label, font=f_title, fill=(255, 255, 255, 255))

            real_tx1, real_ty1, real_tx2, real_ty2 = draw.textbbox((title_x, title_y), title_label, font=f_title)

            sx1, sy1, sx2, sy2 = draw.textbbox((0, 0), subtitle_tag, font=f_sub)
            sw = sx2 - sx1
            sub_x = (target_w - sw) // 2 - sx1
            sub_y = real_ty2 + 28 - sy1
            draw.text((sub_x, sub_y + 3), subtitle_tag, font=f_sub, fill=(0, 0, 0, 235))
            draw.text((sub_x, sub_y), subtitle_tag, font=f_sub, fill=(*accent_rgb, 245))

            composed.convert("RGB").save(out_path, "JPEG", quality=96, subsampling=0)

        # ── 4. RENDER CARD 9:16 SHORTS (1080x1920) ──
        def render_card_9_16(src_file: Path, out_path: Path):
            raw_img = Image.open(src_file).convert("RGB")
            src_w, src_h = raw_img.size
            target_w, target_h = 1080, 1920
            target_ratio = target_w / target_h
            src_ratio = src_w / src_h

            if src_ratio > target_ratio:
                new_w = int(src_h * target_ratio)
                left = (src_w - new_w) // 2
                cropped = raw_img.crop((left, 0, left + new_w, src_h))
            else:
                new_h = int(src_w / target_ratio)
                top = int((src_h - new_h) * 0.4)
                cropped = raw_img.crop((0, top, src_w, top + new_h))

            canvas = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
            canvas = ImageEnhance.Color(canvas).enhance(1.25)
            canvas = ImageEnhance.Contrast(canvas).enhance(1.12)
            canvas = ImageEnhance.Brightness(canvas).enhance(1.04)

            overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            ov_draw = ImageDraw.Draw(overlay)

            # Gradiente superior (0-380px)
            for y in range(0, 380):
                prog = 1.0 - (y / 380.0)
                alpha = int((prog ** 1.5) * 140)
                ov_draw.line([(0, y), (target_w, y)], fill=(8, 12, 18, alpha))

            # Gradiente en la zona de texto (1050px a 1620px)
            text_band_start = 1050
            text_band_end = 1620
            for y in range(text_band_start, text_band_end):
                prog = (y - text_band_start) / (text_band_end - text_band_start)
                alpha = int(min(220, (prog ** 0.8) * 210))
                ov_draw.line([(0, y), (target_w, y)], fill=(6, 10, 16, alpha))

            # Gradiente inferior (1620-1920px)
            for y in range(1620, target_h):
                prog = (y - 1620) / (target_h - 1620)
                alpha = int(min(240, 210 + prog * 30))
                ov_draw.line([(0, y), (target_w, y)], fill=(6, 10, 16, alpha))

            composed = Image.alpha_composite(canvas.convert("RGBA"), overlay)
            draw = ImageDraw.Draw(composed)

            f_badge = ImageFont.truetype(str(font_bold_path), 28)
            f_artist = ImageFont.truetype(str(font_bold_path), 40)

            words = track_title.upper().split()
            if len(track_title) > 16 and len(words) >= 2:
                mid = len(words) // 2
                line1 = " ".join(words[:mid])
                line2 = " ".join(words[mid:])
                title_lines = [line1, line2]
                title_size = 78
            else:
                title_lines = [track_title.upper()]
                title_size = 86 if len(track_title) <= 14 else 72

            f_title = ImageFont.truetype(str(font_bold_path), title_size)
            f_cta = ImageFont.truetype(str(font_bold_path), 26)

            badge_text = f"NUEVO SHORT   •   {artist_name.upper()}"
            bx1, by1, bx2, by2 = draw.textbbox((0, 0), badge_text, font=f_badge)
            bw, bh = bx2 - bx1, by2 - by1
            dot_space = 28
            pad_x, pad_y = 28, 16
            total_pill_w = bw + dot_space + pad_x * 2
            total_pill_h = bh + pad_y * 2
            pill_x = (target_w - total_pill_w) // 2
            pill_y = 210
            draw.rounded_rectangle(
                [pill_x, pill_y, pill_x + total_pill_w, pill_y + total_pill_h],
                radius=total_pill_h // 2,
                fill=(8, 12, 18, 200),
                outline=(*accent_rgb, 230),
                width=2
            )
            dot_cx = pill_x + pad_x + 6
            dot_cy = pill_y + total_pill_h // 2
            draw.ellipse([dot_cx - 7, dot_cy - 7, dot_cx + 7, dot_cy + 7], fill=(*accent_rgb, 255))
            draw.text((pill_x + pad_x + dot_space - bx1, pill_y + pad_y - by1), badge_text, font=f_badge, fill=(255, 255, 255, 250))

            artist_label = artist_name.upper()
            ax1, ay1, ax2, ay2 = draw.textbbox((0, 0), artist_label, font=f_artist)
            aw, ah = ax2 - ax1, ay2 - ay1
            artist_x = (target_w - aw) // 2 - ax1
            artist_y = 1180
            real_ax1, real_ay1, real_ax2, real_ay2 = draw.textbbox((artist_x, artist_y), artist_label, font=f_artist)
            mid_ay = (real_ay1 + real_ay2) // 2

            for dx, dy in [(-3, 3), (3, 3), (0, 4), (0, -2)]:
                draw.text((artist_x + dx, artist_y + dy), artist_label, font=f_artist, fill=(0, 0, 0, 235))
            draw.text((artist_x, artist_y), artist_label, font=f_artist, fill=(*accent_rgb, 255))

            star_offset = 32
            draw_star(draw, real_ax1 - star_offset, mid_ay, 11, 4, (*accent_rgb, 255))
            draw_star(draw, real_ax2 + star_offset, mid_ay, 11, 4, (*accent_rgb, 255))

            line_len = 80
            draw.line([(real_ax1 - star_offset - line_len - 16, mid_ay + 2), (real_ax1 - star_offset - 16, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax1 - star_offset - line_len - 16, mid_ay), (real_ax1 - star_offset - 16, mid_ay)], fill=(*accent_rgb, 225), width=3)
            draw.line([(real_ax2 + star_offset + 16, mid_ay + 2), (real_ax2 + star_offset + 16 + line_len, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax2 + star_offset + 16, mid_ay), (real_ax2 + star_offset + 16 + line_len, mid_ay)], fill=(*accent_rgb, 225), width=3)

            curr_y = real_ay2 + 20
            for line in title_lines:
                tx1, ty1, tx2, ty2 = draw.textbbox((0, 0), line, font=f_title)
                lw, lh = tx2 - tx1, ty2 - ty1
                lx = (target_w - lw) // 2 - tx1
                ly = curr_y - ty1

                for offset in range(12, 0, -2):
                    draw.text((lx, ly + offset), line, font=f_title, fill=(4, 8, 14, 220))
                for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)]:
                    draw.text((lx + dx, ly + dy), line, font=f_title, fill=(8, 12, 18, 245))
                draw.text((lx, ly), line, font=f_title, fill=(255, 255, 255, 255))
                curr_y += lh + 16

            cta_text = "TEMA COMPLETO EN EL CANAL"
            cx1, cy1, cx2, cy2 = draw.textbbox((0, 0), cta_text, font=f_cta)
            cw, ch = cx2 - cx1, cy2 - cy1
            cpad_x, cpad_y = 26, 12
            cta_w = cw + cpad_x * 2
            cta_h = ch + cpad_y * 2
            cta_x = (target_w - cta_w) // 2
            cta_y = curr_y + 10
            draw.rounded_rectangle(
                [cta_x, cta_y, cta_x + cta_w, cta_y + cta_h],
                radius=cta_h // 2,
                fill=(12, 16, 24, 210),
                outline=(*accent_rgb, 220),
                width=2
            )
            draw.text((cta_x + cpad_x - cx1, cta_y + cpad_y - cy1), cta_text, font=f_cta, fill=(*accent_rgb, 255))

            composed.convert("RGB").save(out_path, "JPEG", quality=96, subsampling=0)

        # ── 5. RENDER CARD 1:1 CD COVER (1400x1400) ──
        def render_card_1_1(src_file: Path, out_path: Path):
            raw_img = Image.open(src_file).convert("RGB")
            src_w, src_h = raw_img.size
            min_dim = min(src_w, src_h)
            left = (src_w - min_dim) // 2
            top = (src_h - min_dim) // 2
            cropped = raw_img.crop((left, top, left + min_dim, top + min_dim))

            target_w, target_h = 1400, 1400
            canvas = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
            canvas = ImageEnhance.Color(canvas).enhance(1.22)
            canvas = ImageEnhance.Contrast(canvas).enhance(1.10)
            canvas = ImageEnhance.Brightness(canvas).enhance(1.05)

            overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            ov_draw = ImageDraw.Draw(overlay)

            grad_start_y = int(target_h * 0.52)
            for y in range(grad_start_y, target_h):
                prog = (y - grad_start_y) / max(1, (target_h - grad_start_y))
                alpha = int(min(235, (prog ** 1.35) * 230))
                ov_draw.line([(0, y), (target_w, y)], fill=(8, 12, 18, alpha))

            for y in range(0, int(target_h * 0.16)):
                prog = 1.0 - (y / max(1, int(target_h * 0.16)))
                alpha = int((prog ** 1.6) * 110)
                ov_draw.line([(0, y), (target_w, y)], fill=(8, 12, 18, alpha))

            composed = Image.alpha_composite(canvas.convert("RGBA"), overlay)
            draw = ImageDraw.Draw(composed)

            f_badge = ImageFont.truetype(str(font_bold_path), 24)
            f_artist = ImageFont.truetype(str(font_bold_path), 44)
            f_title = ImageFont.truetype(str(font_bold_path), 76)
            f_sub = ImageFont.truetype(str(font_bold_path), 24)

            badge_text = f"{artist_name.upper()}   •   SINGLE OFICIAL"
            bx1, by1, bx2, by2 = draw.textbbox((0, 0), badge_text, font=f_badge)
            bw, bh = bx2 - bx1, by2 - by1
            pad_x, pad_y = 26, 14
            total_pill_w = bw + pad_x * 2
            total_pill_h = bh + pad_y * 2
            pill_x = (target_w - total_pill_w) // 2
            pill_y = 48
            draw.rounded_rectangle(
                [pill_x, pill_y, pill_x + total_pill_w, pill_y + total_pill_h],
                radius=total_pill_h // 2,
                fill=(10, 14, 22, 190),
                outline=(*accent_rgb, 230),
                width=2
            )
            draw.text((pill_x + pad_x - bx1, pill_y + pad_y - by1), badge_text, font=f_badge, fill=(255, 255, 255, 250))

            artist_label = artist_name.upper()
            ax1, ay1, ax2, ay2 = draw.textbbox((0, 0), artist_label, font=f_artist)
            aw, ah = ax2 - ax1, ay2 - ay1
            artist_x = (target_w - aw) // 2 - ax1
            artist_y = int(target_h * 0.65) - ay1
            real_ax1, real_ay1, real_ax2, real_ay2 = draw.textbbox((artist_x, artist_y), artist_label, font=f_artist)
            mid_ay = (real_ay1 + real_ay2) // 2

            for dx, dy in [(-3, 3), (3, 3), (0, 4), (0, -2)]:
                draw.text((artist_x + dx, artist_y + dy), artist_label, font=f_artist, fill=(0, 0, 0, 235))
            draw.text((artist_x, artist_y), artist_label, font=f_artist, fill=(*accent_rgb, 255))

            star_offset = 34
            draw_star(draw, real_ax1 - star_offset, mid_ay, 11, 4, (*accent_rgb, 255))
            draw_star(draw, real_ax2 + star_offset, mid_ay, 11, 4, (*accent_rgb, 255))

            line_len = 90
            draw.line([(real_ax1 - star_offset - line_len - 16, mid_ay + 2), (real_ax1 - star_offset - 16, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax1 - star_offset - line_len - 16, mid_ay), (real_ax1 - star_offset - 16, mid_ay)], fill=(*accent_rgb, 225), width=3)
            draw.line([(real_ax2 + star_offset + 16, mid_ay + 2), (real_ax2 + star_offset + 16 + line_len, mid_ay + 2)], fill=(0, 0, 0, 180), width=3)
            draw.line([(real_ax2 + star_offset + 16, mid_ay), (real_ax2 + star_offset + 16 + line_len, mid_ay)], fill=(*accent_rgb, 225), width=3)

            title_label = track_title.upper()
            tx1, ty1, tx2, ty2 = draw.textbbox((0, 0), title_label, font=f_title)
            tw, th = tx2 - tx1, ty2 - ty1
            title_x = (target_w - tw) // 2 - tx1
            title_y = real_ay2 + 22 - ty1

            for offset in range(12, 0, -2):
                draw.text((title_x, title_y + offset), title_label, font=f_title, fill=(4, 8, 14, 220))
            for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)]:
                draw.text((title_x + dx, title_y + dy), title_label, font=f_title, fill=(8, 12, 18, 245))
            draw.text((title_x, title_y), title_label, font=f_title, fill=(255, 255, 255, 255))

            real_tx1, real_ty1, real_tx2, real_ty2 = draw.textbbox((title_x, title_y), title_label, font=f_title)

            sub_label = "AUDIO ORIGINAL   •   EDICIÓN MASTER"
            sx1, sy1, sx2, sy2 = draw.textbbox((0, 0), sub_label, font=f_sub)
            sw = sx2 - sx1
            sub_x = (target_w - sw) // 2 - sx1
            sub_y = real_ty2 + 26 - sy1
            draw.text((sub_x, sub_y + 3), sub_label, font=f_sub, fill=(0, 0, 0, 235))
            draw.text((sub_x, sub_y), sub_label, font=f_sub, fill=(*accent_rgb, 245))

            composed.convert("RGB").save(out_path, "JPEG", quality=96, subsampling=0)

        # ── 6. EJECUTAR RENDERS ──
        thumb_path = folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"
        render_card_16_9(bg_16_9, thumb_path)

        shorts_thumb_path = folder / "4_MINIATURA_SHORTS_9_16.jpg"
        render_card_9_16(bg_9_16, shorts_thumb_path)

        album_cover_path = folder / f"PORTADA_ALBUM_CD_{brand_slug}.jpg"
        render_card_1_1(bg_16_9, album_cover_path)

        # Copiar banners de canal para Malecón si faltan
        if brand_slug == "MALECON":
            for asset_name in ["BANNER_YOUTUBE_MALECON.jpg", "LOGO_PERFIL_MALECON.jpg"]:
                target_asset = folder / asset_name
                if not target_asset.exists() and self.base_dir.exists():
                    for sib in self.base_dir.glob("MALECON_*"):
                        cand = sib / asset_name
                        if cand.exists():
                            try:
                                shutil.copy2(cand, target_asset)
                            except Exception:
                                pass
                            break

        print(f"   🖼️ Miniatura YouTube 16:9 generada: {thumb_path.name}")
        print(f"   📱 Miniatura Shorts 9:16 generada: {shorts_thumb_path.name}")
        print(f"   💿 Portada CD Oficial generada: {album_cover_path.name}")
        return thumb_path

    def produce_from_folder(self, folder_path: str, mode: str = "both") -> Dict[str, Any]:
        """
        Punto de entrada principal: Toma la carpeta de una canción, analiza su letra verso a verso,
        descarga planos únicos en HD y genera el videoclip 16:9, el short 9:16, la miniatura de
        YouTube de alto CTR y las fichas listas para publicar.
        """
        folder = Path(folder_path).resolve()
        if not folder.is_dir():
            raise FileNotFoundError(f"Carpeta no encontrada: {folder}")

        print(f"\n{'═' * 65}")
        print(f"🎸 [MÓDULO 7: MUSIC VIDEO DIRECTOR v3.5 PRO] Iniciando Producción...")
        print(f"📁 Carpeta: {folder.name}")
        print(f"{'═' * 65}\n")

        audio_file = self._find_audio_file(folder)
        if not audio_file:
            raise FileNotFoundError(f"No se encontró archivo de audio WAV/MP3 en: {folder}")

        lyrics_file = self._find_lyrics_file(folder)
        lyrics_text = lyrics_file.read_text(encoding="utf-8", errors="replace") if lyrics_file else ""

        meta_file = folder / "metadata_release.json"
        artist_name = "Malecón" if "MALECON" in folder.name.upper() else "Kaiju Park"
        clean_name = re.sub(r'^(MALECON_|KAIJU_|Lanzamiento_\d+_)+', '', folder.name).replace('_', ' ').strip()
        track_title = clean_name
        if meta_file.exists():
            try:
                meta_json = json.loads(meta_file.read_text(encoding="utf-8"))
                rel = meta_json.get("release_info", {})
                if "MALECON" in folder.name.upper():
                    artist_name = "Malecón"
                elif rel.get("artist"):
                    artist_name = rel.get("artist")
                if rel.get("track_title"):
                    track_title = rel.get("track_title")
            except Exception:
                pass

        # 1. Análisis Lírico y Temático
        print("🧠 [1/5] Analizando letra, métrica y narrativa visual verso a verso...")
        theme_info = self.analyze_lyrics_theme(lyrics_text, folder.name, folder_path=folder, track_title=track_title)
        self._current_title = track_title  # Para el Director Visual IA v5.0
        self._ai_cache_path = folder / "guion_visual_v5.json"
        print(f"   ✨ Estilo Visual Detectado: {theme_info['theme_name']} ({theme_info['theme_key']})")

        # 2. Duración de audio y alineación con precisión acústica palabra por palabra
        probe_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio_file)]
        probe_res = subprocess.run(probe_cmd, capture_output=True, text=True)
        total_duration = float(json.loads(probe_res.stdout)["format"]["duration"])
        print(f"   ⏱️ Duración de Pista: {total_duration:.2f}s ({int(total_duration // 60)}m {total_duration % 60:.1f}s)")

        aligned_cache_file = folder / "aligned_words.json"
        cache_valid = False
        aligned_lines: List[Dict[str, Any]] = []
        if aligned_cache_file.exists() and aligned_cache_file.stat().st_mtime >= audio_file.stat().st_mtime:
            try:
                cached_data = json.loads(aligned_cache_file.read_text(encoding="utf-8"))
                if (
                    isinstance(cached_data, list)
                    and cached_data
                    and cached_data[0].get("aligner_version") == "5.0"
                    and "words" in cached_data[0]
                ):
                    aligned_lines = cached_data
                    cache_valid = True
                    print(f"   ✓ [Aligner v5.0] {len(aligned_lines)} versos exactos cargados desde aligned_words.json")
            except Exception:
                cache_valid = False

        if not cache_valid:
            aligned_lines = self.align_lyrics(audio_file, lyrics_text)
            try:
                with open(aligned_cache_file, "w", encoding="utf-8") as f:
                    json.dump(aligned_lines, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

        # 3. Construcción de Escenas Verso a Verso y Descarga de B-Roll Único
        scenes = self.build_scene_timeline(aligned_lines, total_duration, theme_info)
        avg_cut = total_duration / max(1, len(scenes))
        print(f"\n🎬 [2/5] Cosechando {len(scenes)} planos HD únicos sincronizados con cada verso (Corte promedio: {avg_cut:.1f}s)...")
        song_cache = self.scratch_dir / folder.name
        clips = self.fetch_timeline_broll(scenes, theme_info, song_cache, folder.name)

        grade = theme_info["grade"]
        pts_factor = theme_info.get("speed_factor", 0.77)
        subtitle_tag = theme_info.get("subtitle_tag", "VIDEOCLIP OFICIAL   •   TROPI-POP ACÚSTICO")
        wave_hex = theme_info.get("wave_hex", "0xFFE082")
        flash_hex = theme_info.get("flash_hex", "0xFFF0B5")

        # 4. Renderizado 16:9
        dst_16_9 = folder / "video_youtube_16_9.mp4"
        if mode in ["both", "16_9"]:
            print(f"\n🎥 [3/5] Renderizando Video Oficial 16:9 Full HD ({len(scenes)} cortes + Karaoke Exacto + Coro + Onda + Outro)...")
            ass_16_9 = self.scratch_dir / "subtitles_16_9.ass"
            self.build_ass_subtitles(
                aligned_lines, track_title, artist_name, theme_info["accent_color_ass"],
                False, ass_16_9, subtitle_tag=subtitle_tag, total_duration=total_duration
            )
            try:
                shutil.copy2(ass_16_9, folder / "subtitles_lyrics_16_9.ass")
            except Exception:
                pass

            inputs_16_9 = []
            filter_parts_16_9 = []
            for i, (sc, c) in enumerate(zip(scenes, clips)):
                seg_dur = max(0.5, sc["duration"])
                clip_arg = c.name if c.parent == song_cache else str(c)
                inputs_16_9.extend(["-stream_loop", "-1", "-i", clip_arg])

                is_ch = sc.get("is_chorus", False)
                is_drop = sc.get("is_chorus_drop", False)
                cur_pts = round(pts_factor * 0.93, 3) if is_ch else pts_factor
                scale_crop = (
                    "scale=2036:1145:force_original_aspect_ratio=increase,crop=1920:1080"
                    if is_ch else
                    "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
                )
                chorus_fx = ",eq=contrast=1.04:brightness=0.015:saturation=1.08" if is_ch else ""
                drop_flash = f",fade=t=in:st=0:d=0.26:color={flash_hex}" if is_drop else ""

                filter_parts_16_9.append(
                    f"[{i}:v]setpts={cur_pts}*PTS,{scale_crop},"
                    f"fps=30,trim=0:{seg_dur:.2f},setpts=PTS-STARTPTS{chorus_fx}{drop_flash},setsar=1[v{i}];"
                )

            inputs_16_9.extend(["-i", str(audio_file.resolve())])
            audio_idx = len(clips)

            concat_str = "".join(f"[v{i}]" for i in range(len(clips)))
            ass_escaped = ass_16_9.resolve().as_posix().replace(":", r"\:")
            fade_out_st = max(0.0, total_duration - 1.15)
            filter_parts_16_9.append(
                f"{concat_str}concat=n={len(clips)}:v=1:a=0,{grade}[vbase];"
                f"[{audio_idx}:a]aformat=channel_layouts=mono,volume=1.8,"
                f"showwaves=s=380x44:mode=cline:draw=full:rate=30:colors={wave_hex}@0.88[swave];"
                f"[vbase][swave]overlay=55:H-76:format=rgb:shortest=1,format=yuv420p[vwave];"
                f"[vwave]ass='{ass_escaped}',"
                f"fade=t=out:st={fade_out_st:.2f}:d=1.10:color=black[vfinal]"
            )

            tmp_16_9 = self.scratch_dir / f"tmp_16_9_{folder.name}.mp4"
            cmd_16_9 = [
                "ffmpeg", "-y",
                *inputs_16_9,
                "-filter_complex", "".join(filter_parts_16_9),
                "-map", "[vfinal]",
                "-map", f"{audio_idx}:a",
                "-c:v", "libx264",
                "-profile:v", "baseline",
                "-level", "4.0",
                "-bf", "0",
                "-preset", "fast",
                "-crf", "18",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "44100",
                "-ac", "2",
                "-t", f"{total_duration:.2f}",
                str(tmp_16_9.resolve())
            ]

            res_16_9 = subprocess.run(cmd_16_9, cwd=str(song_cache), capture_output=True, text=True, errors="replace")
            if res_16_9.returncode != 0 or not tmp_16_9.exists() or tmp_16_9.stat().st_size < 1_000_000:
                if tmp_16_9.exists():
                    try:
                        tmp_16_9.unlink()
                    except Exception:
                        pass
                raise RuntimeError(f"Error renderizando video 16:9: {res_16_9.stderr[-600:]}")
            shutil.move(str(tmp_16_9), str(dst_16_9))
            print(f"   ✓ Video Oficial 16:9 listo: {dst_16_9.name} ({dst_16_9.stat().st_size // 1024 // 1024} MB)")

        # 5. Renderizado 9:16 Short (con tiempos por palabra desplazados al fragmento del coro)
        dst_9_16 = folder / "video_shorts_9_16.mp4"
        if mode in ["both", "9_16"]:
            print(f"\n📱 [4/5] Renderizando Short Promocional 9:16 (30.0s con Karaoke Exacto + Flash de Coro + Onda)...")
            short_dur = 30.0
            chorus_start = None
            title_words = [w.lower() for w in track_title.split() if len(w) > 3]
            chorus_triggers = title_words + ["vitamina", "dame dame", "corazon", "corazón", "cafecito", "velas", "papelon", "papelón", "calma", "moshpit", "paraguas", "vecina", "patalea", "postal", "lunes", "sueldo", "mango", "canto mal"]
            for l in aligned_lines:
                txt_low = l["text"].lower()
                if any(k in txt_low for k in chorus_triggers) or l["text"].strip().startswith(("¡", "¿")):
                    if l["start"] >= 18.0:
                        chorus_start = max(0.0, l["start"] - 1.5)
                        break
            if chorus_start is not None and chorus_start + short_dur <= total_duration:
                short_start = chorus_start
            else:
                short_start = min(36.0, max(0.0, (total_duration - short_dur) * 0.35))
            short_end = short_start + short_dur
            print(f"   🎯 Fragmento Short seleccionado: {short_start:.1f}s -> {short_end:.1f}s")

            short_lines = [l for l in aligned_lines if l["end"] >= short_start and l["start"] <= short_end]
            shifted_lines = []
            for l in short_lines:
                shifted_words = []
                if isinstance(l.get("words"), list):
                    for w_obj in l["words"]:
                        shifted_words.append({
                            "word": w_obj["word"],
                            "start": round(max(0.0, float(w_obj["start"]) - short_start), 2),
                            "end": round(min(short_dur, float(w_obj["end"]) - short_start), 2),
                        })
                shifted_lines.append({
                    "start": round(max(0.0, l["start"] - short_start), 2),
                    "end": round(min(short_dur, l["end"] - short_start), 2),
                    "text": l["text"],
                    "words": shifted_words
                })

            ass_9_16 = self.scratch_dir / "subtitles_9_16.ass"
            self.build_ass_subtitles(
                shifted_lines, track_title, artist_name, theme_info["accent_color_ass"],
                True, ass_9_16, subtitle_tag=subtitle_tag, total_duration=short_dur
            )
            try:
                shutil.copy2(ass_9_16, folder / "subtitles_lyrics_9_16.ass")
            except Exception:
                pass

            short_scene_pairs = [
                (sc, c) for sc, c in zip(scenes, clips)
                if (min(short_end, sc["end"]) - max(short_start, sc["start"])) >= 0.45
            ]
            if not short_scene_pairs:
                short_scene_pairs = list(zip(scenes[:10], clips[:10]))

            short_inputs = []
            filter_parts_9_16 = []
            accum_t = 0.0
            n_short_clips = len(short_scene_pairs)
            for i, (sc, c) in enumerate(short_scene_pairs):
                ov_start = max(short_start, sc["start"])
                ov_end = min(short_end, sc["end"])
                s_dur = round(min(3.8, max(0.8, ov_end - ov_start)), 2)
                if i == n_short_clips - 1:
                    s_dur = round(max(0.8, short_dur - accum_t), 2)
                accum_t += s_dur

                is_ch = sc.get("is_chorus", False)
                is_drop = sc.get("is_chorus_drop", False) or (i == 0)
                cur_pts = round(pts_factor * 0.93, 3) if is_ch else pts_factor
                scale_crop_s = (
                    "scale=1145:2036:force_original_aspect_ratio=increase,crop=1080:1920"
                    if is_ch else
                    "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
                )
                chorus_fx = ",eq=contrast=1.04:brightness=0.015:saturation=1.08" if is_ch else ""
                drop_flash = f",fade=t=in:st=0:d=0.25:color={flash_hex}" if is_drop else ""

                clip_arg_s = c.name if c.parent == song_cache else str(c)
                short_inputs.extend(["-stream_loop", "-1", "-i", clip_arg_s])
                filter_parts_9_16.append(
                    f"[{i}:v]setpts={cur_pts}*PTS,{scale_crop_s},"
                    f"fps=30,trim=0:{s_dur:.2f},setpts=PTS-STARTPTS{chorus_fx}{drop_flash},setsar=1[sv{i}];"
                )

            short_inputs.extend(["-ss", f"{short_start:.2f}", "-t", f"{short_dur:.2f}", "-i", str(audio_file.resolve())])
            s_audio_idx = n_short_clips

            concat_s = "".join(f"[sv{i}]" for i in range(n_short_clips))
            ass_9_16_escaped = ass_9_16.resolve().as_posix().replace(":", r"\:")
            filter_parts_9_16.append(
                f"{concat_s}concat=n={n_short_clips}:v=1:a=0,{grade}[svbase];"
                f"[{s_audio_idx}:a]aformat=channel_layouts=mono,volume=1.8,"
                f"showwaves=s=460x50:mode=cline:draw=full:rate=30:colors={wave_hex}@0.88[swave916];"
                f"[svbase][swave916]overlay=(W-w)/2:H-250:format=rgb:shortest=1,format=yuv420p[svwave];"
                f"[svwave]ass='{ass_9_16_escaped}'[svfinal]"
            )

            tmp_9_16 = self.scratch_dir / f"tmp_9_16_{folder.name}.mp4"
            cmd_9_16 = [
                "ffmpeg", "-y",
                *short_inputs,
                "-filter_complex", "".join(filter_parts_9_16),
                "-map", "[svfinal]",
                "-map", f"{s_audio_idx}:a",
                "-c:v", "libx264",
                "-profile:v", "baseline",
                "-level", "4.0",
                "-bf", "0",
                "-preset", "fast",
                "-crf", "18",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "44100",
                "-ac", "2",
                "-t", f"{short_dur:.2f}",
                str(tmp_9_16.resolve())
            ]

            res_9_16 = subprocess.run(cmd_9_16, cwd=str(song_cache), capture_output=True, text=True, errors="replace")
            if res_9_16.returncode != 0 or not tmp_9_16.exists() or tmp_9_16.stat().st_size < 500_000:
                if tmp_9_16.exists():
                    try:
                        tmp_9_16.unlink()
                    except Exception:
                        pass
                raise RuntimeError(f"Error renderizando short 9:16: {res_9_16.stderr[-600:]}")
            shutil.move(str(tmp_9_16), str(dst_9_16))
            print(f"   ✓ Short Promocional 9:16 listo: {dst_9_16.name} ({dst_9_16.stat().st_size // 1024 // 1024} MB)")

        # 6. Diseño de Miniatura de Alto CTR, Portada de Álbum y Fichas de Publicación
        existing_thumb = folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"
        existing_shorts_thumb = folder / "4_MINIATURA_SHORTS_9_16.jpg"
        existing_cd = folder / ("PORTADA_ALBUM_CD_MALECON.jpg" if "MALECON" in folder.name.upper() else "PORTADA_ALBUM_CD_KAIJU_PARK.jpg")

        if not existing_thumb.exists() or not existing_shorts_thumb.exists() or not (folder / "thumb_bg_16_9.jpg").exists():
            print("\n🎨 [5/5] Diseñando miniaturas únicas 16:9 y 9:16 por IA y actualizando fichas...")
            try:
                self.build_luxury_thumbnails(folder, artist_name, track_title, theme_info, clips)
            except Exception as th_err:
                logger.warning("No se pudo regenerar miniaturas automáticamente: %s", th_err)
        else:
            print("\n📄 [5/5] Conservando Portadas y Miniaturas Oficiales 16:9 y 9:16 y actualizando fichas...")

        meta_data = {}
        if meta_file.exists():
            try:
                meta_data = json.loads(meta_file.read_text(encoding="utf-8"))
            except Exception:
                pass

        meta_data.setdefault("release_info", {})
        meta_data["release_info"].update({
            "artist": artist_name,
            "track_title": track_title,
            "genre": theme_info["theme_name"],
            "duration_seconds": total_duration
        })
        meta_data.setdefault("assets", {})
        meta_data["assets"]["video_youtube_16_9"] = str(dst_16_9) if dst_16_9.exists() else None
        meta_data["assets"]["video_shorts_9_16"] = str(dst_9_16) if dst_9_16.exists() else None
        meta_data["assets"]["youtube_thumbnail"] = str(folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg")
        meta_data["assets"]["shorts_thumbnail"] = str(folder / "4_MINIATURA_SHORTS_9_16.jpg")
        meta_data["assets"]["album_cover"] = str(existing_cd)

        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta_data, f, ensure_ascii=False, indent=2)

        clean_artist_tag = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ]", "", artist_name)
        clean_title_tag = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ]", "", track_title.title())

        # Actualizar también 6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt para no dejar nombres viejos
        copy_paste_path = folder / "6_COPIAR_Y_PEGAR_TITULO_Y_DESCRIPCION.txt"
        copy_paste_text = (
            f"TÍTULO: {artist_name} - {track_title} (Videoclip Oficial)\n\n"
            f"DESCRIPCIÓN:\n"
            f"Nuevo lanzamiento oficial de {artist_name.upper()}: «{track_title}».\n"
            f"Estilo: {theme_info['theme_name']}.\n"
            f"Suscríbete y activa la campanita 🔔 para disfrutar de todos nuestros estrenos.\n\n"
            f"#{clean_artist_tag} #{clean_title_tag} #VideoclipOficial #MusicaLatina #GoodVibes #EstrenoMusical\n\n"
            f"MINIATURA 16:9 RECOMENDADA: Usar '3_MINIATURA_YOUTUBE_ALTO_CTR.jpg'\n"
            f"MINIATURA 9:16 SHORTS: Usar '4_MINIATURA_SHORTS_9_16.jpg'\n"
        )
        with open(copy_paste_path, "w", encoding="utf-8") as f:
            f.write(copy_paste_text)

        ficha_path = folder / "FICHA_PUBLICACION_YOUTUBE_REDES.txt"
        ficha_text = f"""═════════════════════════════════════════════════════════════════
🎵 FICHA MAESTRA DE PUBLICACIÓN — {artist_name.upper()}
💿 LANZAMIENTO: «{track_title.upper()}»
═════════════════════════════════════════════════════════════════

📺 1. PARA YOUTUBE (Video Oficial 16:9 Full HD):
─────────────────────────────────────────────────────────────────
TÍTULO:
{artist_name} - {track_title} (Videoclip Oficial)

DESCRIPCIÓN:
Videoclip oficial de «{track_title}» de {artist_name}.
Estilo: {theme_info['theme_name']}.

🎵 Escucha «{track_title}» en todas las plataformas digitales de {artist_name}.
Suscríbete y activa la campanita 🔔 para no perderte ningún estreno.

#{clean_title_tag} #{clean_artist_tag} #MusicaNueva #VideoclipOficial #MusicaLatina #GoodVibes

MINIATURA OFICIAL (16:9):
Usar '3_MINIATURA_YOUTUBE_ALTO_CTR.jpg' de esta carpeta.

─────────────────────────────────────────────────────────────────
📱 2. PARA TIKTOK / INSTAGRAM REELS / YOUTUBE SHORTS (9:16):
─────────────────────────────────────────────────────────────────
COPY / CAPTION:
«{track_title}» — Nuevo estreno de @{clean_artist_tag.lower()} 🎶✨
¡Escúchala completa en nuestro canal de YouTube! 👇

HASHTAGS:
#{clean_artist_tag} #{clean_title_tag} #MusicaNueva #ViralMusic #TrendingAudio #EstrenoMusical

MINIATURA VERTICAL OFICIAL (9:16 SHORTS):
Usar '4_MINIATURA_SHORTS_9_16.jpg' de esta carpeta.
═════════════════════════════════════════════════════════════════
"""
        with open(ficha_path, "w", encoding="utf-8") as f:
            f.write(ficha_text)

        print(f"\n🎉 ¡PRODUCCIÓN MUSICAL v3.5 PRO FINALIZADA CON ÉXITO!")
        print(f"📁 Destino: {folder}")
        return {
            "folder": str(folder),
            "video_16_9": str(dst_16_9) if dst_16_9.exists() else None,
            "video_9_16": str(dst_9_16) if dst_9_16.exists() else None,
            "thumbnail": str(folder / "3_MINIATURA_YOUTUBE_ALTO_CTR.jpg"),
            "shorts_thumbnail": str(folder / "4_MINIATURA_SHORTS_9_16.jpg"),
            "theme": theme_info["theme_name"],
            "duration": total_duration
        }
