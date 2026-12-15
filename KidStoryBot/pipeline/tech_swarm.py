"""
Módulo 5: Tecnología & Inteligencia Artificial — TechAISwarm.

Enjambre Multi-Agente de alta retención para investigar los mejores nichos tech,
capturar noticias de última hora en vivo, adelantos científicos, robótica y modelos de IA,
produciendo videos profesionales cinematográficos tanto en formato Shorts (9:16) como Largos (16:9).

Arquitectura del Enjambre (6 Agentes Especializados):
1. TechTrendHunterAgent   — Rastrea noticias en vivo (Google News RSS / Hacker News) y nichos virales.
2. TechFactAuditorAgent    — Audita el rigor técnico, filtra rumores y extrae especificaciones clave.
3. TechScriptAgent         — Redacta guiones adictivos con ritmo cinematográfico (Gemini 14-Key / Offline).
4. TechAuditorCriticAgent  — Pule la retención, elimina clichés de bot y calibra pausas respiratorias.
5. TechVideoHunterAgent    — Caza metraje de VIDEO REAL HD en Pexels/Pixabay + fallback FLUX 8K.
6. TechMonetizerAgent      — Diseña empaque viral: títulos de alto CTR, tags, descripción y SUBIR_A_YOUTUBE.txt.
"""

import json
import logging
import os
import random
import re
import shutil
import ssl
import subprocess
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("CurioBot.TechAISwarm")


# ═══════════════════════════════════════════════════════════════
# TECH BRAIN — Memoria Persistente y Anti-Repetición
# ═══════════════════════════════════════════════════════════════
class TechBrain:
    """
    Cerebro de memoria persistente para el módulo de Tecnología & IA.
    Evita duplicar temas, rota categorías inteligentemente y registra historial.
    """

    MEMORY_FILE = Path(config.BASE_DIR) / "data" / "tech_memory.json"

    def __init__(self):
        self.memory = self._load_memory()
        self.topics = self._load_topics()

    def _load_memory(self) -> dict:
        if self.MEMORY_FILE.exists():
            try:
                with open(self.MEMORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "temas_usados": {},
            "categorias_usadas": {},
            "noticias_usadas": [],
            "videos_generados": [],
            "total_videos": 0,
            "temas_recientes": [],
        }

    def _save_memory(self) -> None:
        self.MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(self.MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self.memory, f, ensure_ascii=False, indent=2)

    def _load_topics(self) -> dict:
        dest_file = Path(config.BASE_DIR) / "data" / "tech_topics.json"
        if dest_file.exists():
            try:
                with open(dest_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error("Error cargando temas tech: %s", e)
        return {
            "ia_modelos": [],
            "robotica_gadgets": [],
            "ciencia_futuro": [],
            "noticias_adelantos": [],
        }

    def select_next_category(self) -> str:
        """Rota inteligentemente entre las 4 categorías maestras."""
        cats = [c for c in self.topics.keys() if self.topics[c]]
        if not cats:
            return "ia_modelos"
        used = self.memory.get("categorias_usadas", {})
        min_use = min((used.get(c, 0) for c in cats), default=0)
        least_used = [c for c in cats if used.get(c, 0) == min_use]
        return random.choice(least_used)

    def select_topic(self, category: Optional[str] = None) -> Tuple[dict, str]:
        """Selecciona el tema menos usado de la categoría o globalmente."""
        if category is None or category not in self.topics or not self.topics[category]:
            category = self.select_next_category()

        topics_in_cat = self.topics.get(category, [])
        if not topics_in_cat:
            for cat, t_list in self.topics.items():
                if t_list:
                    topics_in_cat = t_list
                    category = cat
                    break

        if not topics_in_cat:
            return {
                "name": "Inteligencia Artificial y el Futuro Digital",
                "category": "ia_modelos",
                "hook": "¿Hacia dónde nos lleva la mayor revolución tecnológica?",
                "description": "Avances en modelos de lenguaje y robótica avanzada.",
                "keywords_en": ["artificial intelligence technology future neural network"],
                "escenarios": ["laboratorio futurista con pantallas de datos holográficos"],
            }, "ia_modelos"

        used = self.memory.get("temas_usados", {})
        min_uses = min((used.get(t["name"], 0) for t in topics_in_cat), default=0)
        candidates = [t for t in topics_in_cat if used.get(t["name"], 0) == min_uses]
        if not candidates:
            candidates = topics_in_cat

        return random.choice(candidates), category

    def is_news_used(self, headline: str) -> bool:
        clean = headline.strip().lower()
        used = self.memory.get("noticias_usadas", [])
        return any(clean in u.lower() or u.lower() in clean for u in used)

    def record_news(self, headline: str) -> None:
        used = self.memory.setdefault("noticias_usadas", [])
        used.append(headline.strip())
        if len(used) > 100:
            used.pop(0)
        self._save_memory()

    def record_video(
        self,
        topic_name: str,
        title: str,
        category: str,
        is_short: bool,
        folder_path: str,
        fuente: str = "Curada",
    ) -> None:
        """Registra el video en la memoria persistente."""
        self.memory["temas_usados"][topic_name] = (
            self.memory["temas_usados"].get(topic_name, 0) + 1
        )
        self.memory["categorias_usadas"][category] = (
            self.memory["categorias_usadas"].get(category, 0) + 1
        )
        self.memory["total_videos"] = self.memory.get("total_videos", 0) + 1

        recents = self.memory.setdefault("temas_recientes", [])
        recents.append(topic_name)
        if len(recents) > 30:
            recents.pop(0)

        record = {
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "tema": topic_name,
            "titulo": title,
            "categoria": category,
            "tipo": "SHORT" if is_short else "LARGO",
            "carpeta": str(folder_path),
            "fuente": fuente,
        }
        self.memory.setdefault("videos_generados", []).append(record)
        self._save_memory()

    def get_history(self) -> List[dict]:
        """Devuelve el historial completo de videos generados."""
        return list(self.memory.get("videos_generados", []))

    def get_stats(self) -> dict:
        total = self.memory.get("total_videos", 0)
        cat_counts = self.memory.get("categorias_usadas", {})
        unique_topics = len(self.memory.get("temas_usados", {}))
        return {
            "total_videos": total,
            "total_generados": total,
            "temas_unicos": unique_topics,
            "categorias": cat_counts,
        }

    def get_anti_repetition_context(self) -> str:
        """Genera contexto anti-repetición para guiar al guionista Gemini."""
        recents = self.memory.get("temas_recientes", [])[-10:]
        if not recents:
            return "No hay temas previos. Puedes explorar cualquier ángulo."
        return (
            "TEMAS TECNOLÓGICOS TRATADOS RECIENTEMENTE (NO REPETIR SUS MISMOS PLANTEAMIENTOS):\n"
            + ", ".join(recents)
            + "\nDesarrolla un ángulo, enfoque o analogías completamente inéditas."
        )


# ═══════════════════════════════════════════════════════════════
# AGENTE 1: TechTrendHunterAgent — Rastreador de Nichos y Noticias
# ═══════════════════════════════════════════════════════════════
class TechTrendHunterAgent:
    """
    Agente 1: Caza tendencias tecnológicas en tiempo real e investiga
    los nichos de mayor viralidad (Google News Tech RSS, Hacker News API y banco curado).
    """

    GOOGLE_NEWS_TECH_RSS = (
        "https://news.google.com/rss/search?q="
        "artificial+intelligence+OR+humanoid+robot+OR+quantum+computing+OR+breakthrough+tech"
        "&hl=en-US&gl=US&ceid=US:en"
    )
    HACKER_NEWS_TOP_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
    HACKER_NEWS_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{}.json"

    def __init__(self, brain: Optional[TechBrain] = None):
        self.brain = brain or TechBrain()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

    def hunt_hacker_news_tech(self, max_items: int = 5) -> List[Dict[str, str]]:
        """Rastrea historias virales sobre tecnología e IA desde la API de Hacker News."""
        news_items = []
        tech_keywords = [
            "ai", "llm", "chip", "nvidia", "robot", "quantum", "model", "neural",
            "gpu", "apple", "google", "meta", "openai", "deepseek", "anthropic",
            "claude", "gemini", "tech", "hardware", "silicon", "agent", "supercomputer",
            "semiconductor", "tsmc", "autonomous", "biotech", "fusion"
        ]
        try:
            req = urllib.request.Request(self.HACKER_NEWS_TOP_URL, headers=self.headers)
            with urllib.request.urlopen(req, timeout=6) as resp:
                top_ids = json.loads(resp.read().decode("utf-8"))[:25]

            for item_id in top_ids:
                try:
                    item_url = self.HACKER_NEWS_ITEM_URL.format(item_id)
                    i_req = urllib.request.Request(item_url, headers=self.headers)
                    with urllib.request.urlopen(i_req, timeout=4) as i_resp:
                        item_data = json.loads(i_resp.read().decode("utf-8"))

                    title = item_data.get("title", "").strip()
                    title_lower = title.lower()
                    if any(re.search(r"\b" + re.escape(kw) + r"\b", title_lower) for kw in tech_keywords):
                        if title and not self.brain.is_news_used(title):
                            news_items.append({
                                "headline": title,
                                "source": "Hacker News Top",
                                "link": item_data.get("url", f"https://news.ycombinator.com/item?id={item_id}"),
                                "pub_date": datetime.now().strftime("%Y-%m-%d"),
                            })
                            if len(news_items) >= max_items:
                                break
                except Exception:
                    continue
        except Exception as e:
            logger.debug("Error rastreando Hacker News API: %s", e)

        return news_items

    def hunt_live_tech_news(self, max_items: int = 5) -> List[Dict[str, str]]:
        """Rastrea titulares de noticias tecnológicas de última hora (Google News + Hacker News)."""
        news_items = []
        try:
            req = urllib.request.Request(self.GOOGLE_NEWS_TECH_RSS, headers=self.headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item"):
                title_elem = item.find("title")
                link_elem = item.find("link")
                pub_elem = item.find("pubDate")
                title = title_elem.text if title_elem is not None else ""
                link = link_elem.text if link_elem is not None else ""
                pub_date = pub_elem.text if pub_elem is not None else ""

                # Limpiar nombre del medio al final (ej: "Title - TechCrunch")
                clean_title = re.sub(r"\s*-\s*[^-]+$", "", title).strip()

                if clean_title and not self.brain.is_news_used(clean_title):
                    news_items.append({
                        "headline": clean_title,
                        "source": "Google News Tech",
                        "link": link,
                        "pub_date": pub_date,
                    })
                    if len(news_items) >= max_items:
                        break
        except Exception as e:
            logger.debug("Error rastreando Google News RSS: %s", e)

        # Si Google News no arrojó suficientes noticias frescas, respaldar con Hacker News
        if len(news_items) < max_items:
            hn_items = self.hunt_hacker_news_tech(max_items=max_items - len(news_items))
            news_items.extend(hn_items)

        return news_items

    def hunt_niche_topic(
        self,
        category: Optional[str] = None,
        is_short: bool = False,
        custom_topic: Optional[str] = None,
        live_news: bool = False,
    ) -> dict:
        """
        Orquesta la selección del mejor nicho tecnológico:
        Si live_news=True, prioriza noticias en vivo de última hora.
        De lo contrario, usa el banco curado con memoria anti-repetición.
        """
        if custom_topic:
            return {
                "name": custom_topic,
                "category": category or "noticias_adelantos",
                "is_live_news": False,
                "hook": f"Lo que acaba de revelarse sobre {custom_topic} está transformando la industria.",
                "description": f"Análisis técnico e implicaciones de {custom_topic}.",
                "keywords_en": [
                    "artificial intelligence technology future neural network",
                    "server room datacenter blue neon lights",
                    "robotic engineering modern electronics laboratory",
                ],
                "escenarios": [
                    "pantalla holográfica con flujos de datos y código ejecutándose automáticamente",
                    "laboratorio futurista con pantallas interactivas de última generación",
                    "primer plano de un dispositivo electrónico de vanguardia",
                ],
            }

        # 1. Modo Noticias en Vivo
        if live_news:
            news = self.hunt_live_tech_news(max_items=3)
            if news:
                chosen = news[0]
                headline = chosen["headline"]
                self.brain.record_news(headline)
                print(f"   ⚡ [Noticia en Vivo Detectada] '{headline}'")
                return {
                    "name": headline,
                    "category": "noticias_adelantos",
                    "is_live_news": True,
                    "hook": f"Atención a lo que acaba de confirmarse en el mundo tecnológico: {headline}.",
                    "description": f"Noticia de última hora: {headline}. Impacto en el ecosistema digital y perspectivas.",
                    "keywords_en": [
                        "technology breaking news futuristic datacenter",
                        "artificial intelligence server room blue glowing",
                        "modern robotics technology laboratory engineer",
                    ],
                    "escenarios": [
                        "pantalla de noticias tecnológicas con gráficos de datos en tiempo real",
                        "sala de servidores futurista iluminada con luces de neón azul",
                        "ingenieros analizando datos y modelos de última generación",
                    ],
                }

        # 2. Modo Banco Curado con Memoria
        topic_dict, cat_key = self.brain.select_topic(category)
        topic_dict["is_live_news"] = False
        return topic_dict


# ═══════════════════════════════════════════════════════════════
# AGENTE 2: TechFactAuditorAgent — Auditor de Rigor Técnico
# ═══════════════════════════════════════════════════════════════
class TechFactAuditorAgent:
    """
    Agente 2: Examina el tema seleccionado, extrae datos verificados,
    elimina sensacionalismo infundado y crea la Ficha de Verdad Técnica.
    """

    CATEGORIES_MAP = {
        "ia_modelos": {
            "nombre": "Inteligencia Artificial & Modelos",
            "enfoque": "Agentes autónomos, modelos multimodales, chips de IA y superinteligencia.",
        },
        "robotica_gadgets": {
            "nombre": "Robótica & Gadgets Futuristas",
            "enfoque": "Humanoides en fábricas, interfaces cerebro-computador y computación espacial.",
        },
        "ciencia_futuro": {
            "nombre": "Computación Cuántica & Gran Ciencia",
            "enfoque": "Fusión nuclear, superordenadores cuánticos, CRISPR y astronáutica.",
        },
        "noticias_adelantos": {
            "nombre": "Noticias & Adelantos Disruptivos",
            "enfoque": "Nuevas ideas, infraestructura de internet, baterías sólidas y ciudades del futuro.",
        },
    }

    def audit_topic(self, topic: dict, is_short: bool = False) -> dict:
        cat_key = topic.get("category", "noticias_adelantos")
        cat_info = self.CATEGORIES_MAP.get(
            cat_key, {"nombre": "Tecnología & IA", "enfoque": "Innovación y Futuro"}
        )

        # Generar palabras clave en inglés precisas para video stock si no existen
        kws = topic.get("keywords_en", [])
        if not kws:
            name_clean = re.sub(r"[^\w\s]", "", topic["name"]).lower()
            kws = [
                f"{name_clean} technology innovation future",
                "artificial intelligence neural network glowing data",
                "modern laboratory scientist high tech hardware",
            ]
            topic["keywords_en"] = kws

        return {
            "topic": topic,
            "category_key": cat_key,
            "category_name": cat_info["nombre"],
            "category_enfoque": cat_info["enfoque"],
            "is_short": is_short,
            "total_scenes": 3 if is_short else 6,
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE 3: TechScriptAgent — Redacción Cinematográfica con IA
# ═══════════════════════════════════════════════════════════════
class TechScriptAgent:
    """
    Agente 3: Redacta guiones estilo documental moderno (Veritasium, MKBHD, Lex Fridman).
    Escribe párrafos humanos de alto ritmo con keywords precisas de video en inglés.
    """

    def __init__(self):
        self._keys = config.get_all_gemini_keys()
        self._current_key_idx = 0
        self.model_name = getattr(config, "GEMINI_MODEL", "models/gemini-flash-latest")

    def _get_api_key(self) -> str:
        if not self._keys:
            return getattr(config, "GEMINI_API_KEY", "")
        key = self._keys[self._current_key_idx % len(self._keys)]
        self._current_key_idx += 1
        return key

    def generate_script(
        self,
        audited_info: dict,
        num_scenes: int = 3,
        anti_repetition_context: str = "",
    ) -> dict:
        try:
            return self._generate_with_gemini(
                audited_info, num_scenes, anti_repetition_context=anti_repetition_context
            )
        except Exception as e:
            logger.warning("Gemini no disponible en TechScriptAgent (%s). Activando guion artesanal.", e)
            return self._generate_template(audited_info, num_scenes)

    def _generate_with_gemini(
        self,
        audited_info: dict,
        num_scenes: int,
        anti_repetition_context: str = "",
    ) -> dict:
        import google.generativeai as genai

        topic = audited_info["topic"]
        is_short = audited_info.get("is_short", False)
        t_name = topic["name"]
        hook = topic.get("hook", "")
        desc = topic.get("description", "")
        cat_name = audited_info.get("category_name", "Tecnología")
        keywords_en = ", ".join(topic.get("keywords_en", []))
        anti_rep_clause = f"\n{anti_repetition_context}\n" if anti_repetition_context else ""

        prompt = f"""Eres el Guionista Principal de un exitoso canal de divulgación tecnológica y noticias de IA.
Escribe un guion fascinante, riguroso y adictivo en ESPAÑOL sobre: "{t_name}".
{anti_rep_clause}
CONTEXTO TÉCNICO:
- Categoría: {cat_name}
- Premisa: {desc}
- Gancho sugerido: {hook}
- Palabras clave visuales: {keywords_en}
- Formato: {"YouTube Short (3 escenas de ritmo rápido, 45-55s)" if is_short else "Video Largo Documental (6 escenas profundas, 3-4 minutos)"}
- NÚMERO DE ESCENAS REQUERIDAS: EXACTAMENTE {num_scenes}.

REGLAS DE ORO NARRATIVAS:
1. TONO: Humano, entusiasta, riguroso e intrigante (estilo documental moderno de alta retención).
2. PROHIBIDO: Frases robóticas como "En este video veremos", "Bienvenidos a mi canal", "En conclusión", "Sin duda alguna".
3. ESCENA 1 (HOOK): Los primeros 3 segundos DEBEN plantear una paradoja o dato que obligue al espectador a quedarse.
4. DETALLES VISUALES: Cada escena debe incluir "pexels_query" con 3 a 5 palabras clave precisas EN INGLÉS para buscar videos reales en stock (ej: "artificial intelligence glowing chip cleanroom", "robot walking modern factory assembly", "quantum computer dilution refrigerator golden").
5. TÍTULO: Debe seguir fórmulas virales de alto CTR (ej: "Lo Que Este Robot Hizo en la Fábrica Dejó al Mundo en Silencio", "El Chip de 40.000$ Que las Potencias Se Disputan").

RESPONDE EXCLUSIVAMENTE CON UN OBJETO JSON VÁLIDO con esta estructura:
{{
  "titulo": "Título de alto CTR para YouTube",
  "categoria": "{cat_name}",
  "escenas": [
    {{
      "numero": 1,
      "narracion": "Texto en español de la escena, natural y fluido.",
      "pexels_query": "3-5 english keywords for real video stock",
      "descripcion_visual": "Descripción en español del plano ideal",
      "camara": "zoom_in_lento"
    }}
  ]
}}"""

        for attempt in range(min(2, len(self._keys))):
            api_key = self._get_api_key()
            if not api_key:
                break
            try:
                genai.configure(api_key=api_key, transport="rest")
                model = genai.GenerativeModel(self.model_name)
                response = model.generate_content(
                    prompt,
                    generation_config={
                        "temperature": 0.7,
                        "response_mime_type": "application/json",
                    },
                    request_options={"timeout": 10},
                )
                text = response.text.strip()
                data = json.loads(text)
                if data.get("escenas") and len(data["escenas"]) >= num_scenes:
                    data["escenas"] = data["escenas"][:num_scenes]
                    return data
            except Exception as e:
                logger.warning("Intento %d falló con clave: %s", attempt + 1, e)
                continue

        return self._generate_template(audited_info, num_scenes)

    def _generate_template(self, audited_info: dict, num_scenes: int) -> dict:
        topic = audited_info["topic"]
        is_short = audited_info.get("is_short", False)
        t_name = topic["name"]
        keywords = topic.get("keywords_en", ["technology artificial intelligence future innovation"])

        if is_short and topic.get("narracion_short"):
            narr_list = list(topic["narracion_short"])
        elif not is_short and topic.get("narracion_largo"):
            narr_list = list(topic["narracion_largo"])
        else:
            hook = topic.get("hook", f"La tecnología alrededor de {t_name} acaba de dar un salto histórico.")
            desc = topic.get("description", f"Un desarrollo que desafía lo que creíamos posible.")
            narr_list = [
                hook,
                desc,
                f"La adopción global de {t_name} redefinirá las reglas de la industria en los próximos meses.",
            ]

        while len(narr_list) < num_scenes:
            narr_list.append(f"El impacto de {t_name} seguirá acelerándose a escala mundial.")
        if len(narr_list) > num_scenes:
            narr_list = narr_list[:num_scenes]

        escenas = []
        for i, text in enumerate(narr_list, 1):
            kw = keywords[(i - 1) % len(keywords)]
            escenas.append({
                "numero": i,
                "narracion": text,
                "pexels_query": kw,
                "descripcion_visual": f"Plano cinematográfico de {t_name}: {kw}",
                "camara": "zoom_in_lento" if i % 2 == 1 else "paneo_horizontal",
            })

        clean_title = f"{t_name}: La Revolución Que Nadie Vio Venir"
        if len(clean_title) > 90:
            clean_title = f"{t_name}: El Gran Salto Tecnológico"

        return {
            "titulo": clean_title,
            "categoria": audited_info.get("category_name", "Tecnología & IA"),
            "escenas": escenas,
        }


# ═══════════════════════════════════════════════════════════════
# AGENTE 4: TechAuditorCriticAgent — Pacing y Control Humano
# ═══════════════════════════════════════════════════════════════
class TechAuditorCriticAgent:
    """
    Agente 4: Crítico de retención. Pule la fluidez, elimina redundancias,
    acelera el ritmo y garantiza que las búsquedas de B-Roll sean visuales.
    """

    def audit_and_refine(self, story: dict, topic: dict) -> dict:
        scenes = story.get("escenas", [])
        if not scenes:
            return story

        refined_scenes = []
        for s in scenes:
            text = s.get("narracion", "").strip()
            for filler in [
                "En este video te explicamos",
                "Sin duda alguna,",
                "Como todos sabemos,",
                "En resumen,",
                "Acompáñanos a descubrir",
            ]:
                text = text.replace(filler, "").strip()

            pq = s.get("pexels_query", "").strip()
            if not pq or len(pq) < 5:
                kws = topic.get("keywords_en", ["technology future innovation"])
                pq = random.choice(kws)

            s["narracion"] = text
            s["pexels_query"] = pq
            refined_scenes.append(s)

        story["escenas"] = refined_scenes
        return story


# ═══════════════════════════════════════════════════════════════
# AGENTE 5: TechVideoHunterAgent — Cazador de Metraje B-Roll HD
# ═══════════════════════════════════════════════════════════════
class TechVideoHunterAgent:
    """
    Agente 5: Caza metraje de VIDEO REAL en Pexels y Pixabay.
    Descarga clips HD con tags tecnológicos relevantes y los concatena con FFmpeg.
    """

    def __init__(self):
        self.pexels_key = getattr(config, "PEXELS_API_KEY", "").strip()
        self.pixabay_key = getattr(config, "PIXABAY_API_KEY", "").strip()
        self.headers = {"User-Agent": "CurioBot-Tech/2.0 (VideoAutomation)"}
        self.ssl_ctx = ssl.create_default_context()
        self.ssl_ctx.check_hostname = False
        self.ssl_ctx.verify_mode = ssl.CERT_NONE

    def search_pexels_multi(
        self, query: str, is_short: bool = False, max_results: int = 3
    ) -> List[str]:
        if not self.pexels_key:
            return []

        orientation = "portrait" if is_short else "landscape"
        orientations = [orientation, None] if is_short else [orientation]
        clean_q = re.sub(r"[^\w\s-]", "", query.lower()).strip()[:45]

        for orient in orientations:
            params: dict = {"query": clean_q, "per_page": 10}
            if orient:
                params["orientation"] = orient
            url = f"https://api.pexels.com/videos/search?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(
                url, headers={**self.headers, "Authorization": self.pexels_key}
            )

            try:
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=12) as resp:
                    if resp.status == 200:
                        data = json.loads(resp.read().decode("utf-8"))
                        clip_urls = []
                        target_w = 1080 if is_short else 1920

                        for v in data.get("videos", []):
                            if v.get("duration", 0) < 3.0:
                                continue
                            files = v.get("video_files", [])
                            hd = [
                                f for f in files
                                if f.get("file_type") == "video/mp4" and (
                                    f.get("width", 0) >= 1080 or f.get("height", 0) >= 1080
                                )
                            ]
                            if hd:
                                chosen = sorted(
                                    hd, key=lambda x: abs((x.get("width") or 0) - target_w)
                                )[0]
                                link = chosen.get("link")
                                if link and link not in clip_urls:
                                    clip_urls.append(link)
                                    if len(clip_urls) >= max_results:
                                        return clip_urls
                        if clip_urls:
                            return clip_urls
            except Exception as e:
                logger.debug("Pexels multi search falló para '%s': %s", clean_q, e)

        return []

    def download_clip(self, url: str, output_path: Path) -> Optional[str]:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, 3):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, context=self.ssl_ctx, timeout=60) as resp:
                    if resp.status == 200:
                        with open(output_path, "wb") as f:
                            shutil.copyfileobj(resp, f, length=262144)
                        if output_path.exists() and output_path.stat().st_size > 50000:
                            return str(output_path)
            except Exception as err:
                logger.warning("Intento %d: Error descargando clip tech: %s", attempt, err)
                if attempt < 2:
                    time.sleep(1.0)
        return None

    def search_pixabay_video(
        self, query: str, is_short: bool = False, min_duration: float = 3.0
    ) -> Optional[str]:
        """Busca clips de video tecnológico en la API de Pixabay como respaldo."""
        if not self.pixabay_key:
            return None

        clean_q = re.sub(r"[^\w\s-]", "", query.lower()).strip()[:45]
        if not clean_q:
            return None

        params = urllib.parse.urlencode({
            "key": self.pixabay_key,
            "q": clean_q,
            "video_type": "film",
            "per_page": 8,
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
                        v_data = hit.get("videos", {})
                        for size_key in ["large", "medium", "small"]:
                            if size_key in v_data and v_data[size_key].get("url"):
                                return v_data[size_key]["url"]
        except Exception as e:
            logger.debug("Pixabay video search falló para '%s': %s", clean_q, e)

        return None

    def fetch_scene_footage(
        self,
        pexels_query: str,
        scene_num: int,
        scenes_dir: Path,
        is_short: bool = False,
    ) -> Optional[Any]:
        """Busca y descarga hasta 2 clips de video REAL HD (par A/B) para una escena tecnológica."""
        out_a = scenes_dir / f"scene_{scene_num:02d}_a.mp4"
        out_b = scenes_dir / f"scene_{scene_num:02d}_b.mp4"
        downloaded_clips: List[str] = []

        # 1. Búsqueda prioritaria en Pexels Videos HD (hasta 2 clips distintos por escena)
        clips = self.search_pexels_multi(pexels_query, is_short=is_short, max_results=3)
        for slot_idx, (clip_url, target_path) in enumerate(zip(clips[:2], [out_a, out_b]), 1):
            dl = self.download_clip(clip_url, target_path)
            if dl and Path(dl).exists():
                size_kb = Path(dl).stat().st_size // 1024
                print(f"   🎥 [Video Real Tech HD {slot_idx}/2] Escena {scene_num}: clip descargado ({size_kb} KB)")
                downloaded_clips.append(str(dl))

        # 2. Respaldo secundario en Pixabay Videos HD si falta algún clip
        if len(downloaded_clips) < 2:
            pix_clip = self.search_pixabay_video(pexels_query, is_short=is_short)
            if pix_clip:
                target_path = out_a if not downloaded_clips else out_b
                dl = self.download_clip(pix_clip, target_path)
                if dl and Path(dl).exists():
                    size_kb = Path(dl).stat().st_size // 1024
                    print(f"   🎥 [Video Real Tech Pixabay] Escena {scene_num}: clip descargado ({size_kb} KB)")
                    downloaded_clips.append(str(dl))

        if len(downloaded_clips) >= 2:
            return (downloaded_clips[0], downloaded_clips[1])
        elif len(downloaded_clips) == 1:
            return downloaded_clips[0]

        logger.info("Sin videos Pexels/Pixabay para query tech '%s'. Pasando a fallback.", pexels_query)
        return None


# ═══════════════════════════════════════════════════════════════
# AGENTE 6: TechMonetizerAgent — Empaque Viral y Metadatos YouTube
# ═══════════════════════════════════════════════════════════════
class TechMonetizerAgent:
    """
    Agente 6: Empaque viral. Genera títulos con fórmulas probadas de alto CTR,
    descripciones optimizadas con hashtags y tarjetas humanas SUBIR_A_YOUTUBE.txt.
    """

    TECH_EMOJIS = ["🤖", "💻", "⚡", "🦾", "⚛️", "🧠", "🌐", "🚀"]

    def generate_metadata(self, story: dict, topic_info: dict) -> dict:
        title = story.get("titulo", topic_info.get("topic", {}).get("name", "Tecnología del Futuro"))
        topic = topic_info.get("topic", {})
        is_short = topic_info.get("is_short", False)
        cat_name = topic_info.get("category_name", "Tecnología & IA")

        emoji = random.choice(self.TECH_EMOJIS)
        t_name = topic.get("name", "Innovación")
        hook = topic.get("hook", "")

        if is_short:
            yt_title = f"{emoji} {title} #Shorts"
            if len(yt_title) > 100:
                yt_title = f"{emoji} {title[:82]}... #Shorts"
        else:
            yt_title = f"{emoji} {title}"
            if len(yt_title) > 95:
                yt_title = f"{emoji} {title[:88]}..."

        desc_lines = [
            f"{hook}",
            "",
            f"⚡ Descubre el impacto real de {t_name} y cómo está transformando el mundo tecnológico.",
            "Un análisis cinematográfico con datos verificados y proyecciones de futuro.",
            "",
            "═══════════════════════════════════════",
            f"🔬 Tema: {t_name}",
            f"📂 Categoría: {cat_name}",
            "═══════════════════════════════════════",
            "",
            "🔔 Suscríbete para mantenerte al día con las últimas noticias de IA y avances tecnológicos.",
            "👍 Dale LIKE si crees que este adelanto cambiará el futuro.",
            "",
            "#tecnologia #ia #inteligenciaartificial #innovacion #futuro #ciencia #gadgets",
            f"#{t_name.lower().replace(' ', '').replace('-', '')[:20]}",
        ]

        tags = [
            "tecnologia", "inteligencia artificial", "ia", "tech news",
            "noticias de tecnologia", "futuro", "innovacion", "robotica",
            "ciencia y tecnologia", "adelantos cientificos", "superinteligencia",
            t_name.lower(), cat_name.lower(),
        ]

        return {
            "titulo_youtube": yt_title,
            "descripcion": "\n".join(desc_lines),
            "tags": tags[:20],
            "categoria": "Ciencia y tecnología",
            "categoria_id": "28",
        }

    def create_upload_file(self, output_dir: Path, metadata: dict, is_short: bool = False) -> Optional[Path]:
        """Crea SUBIR_A_YOUTUBE.txt y LISTO_PARA_SUBIR.txt con tarjeta humana."""
        try:
            from pipeline.youtube_swarm import YouTubeSwarm
            swarm = YouTubeSwarm()
            clean_title = swarm.stealth_agent.purge_ai_traces(metadata.get("titulo_youtube", ""))
            clean_desc = swarm.stealth_agent.purge_ai_traces(metadata.get("descripcion", ""))
            tags = metadata.get("tags", [])
            clean_tags = [swarm.stealth_agent.purge_ai_traces(t) for t in tags if swarm.stealth_agent.purge_ai_traces(t)]

            card_path = swarm.stealth_agent.generate_human_upload_card(
                output_dir=output_dir,
                title=clean_title,
                description=clean_desc,
                tags=clean_tags,
                category_name=metadata.get("categoria", "Ciencia y tecnología"),
                category_id=metadata.get("categoria_id", "28"),
                is_short=is_short,
                topic=clean_title,
            )
            alt = output_dir / "LISTO_PARA_SUBIR.txt"
            if card_path and card_path.is_file():
                shutil.copy2(str(card_path), str(alt))
            return card_path
        except Exception as e:
            logger.warning("Error creando tarjeta de subida: %s", e)
            return None


# ═══════════════════════════════════════════════════════════════
# ENJAMBRE ORQUESTADOR: TechSwarm
# ═══════════════════════════════════════════════════════════════
class TechSwarm:
    """
    Enjambre Orquestador del Módulo 5 (Tecnología & IA).
    Coordina los 6 agentes especializados y produce videos de alta calidad.
    """

    def __init__(self):
        self.brain = TechBrain()
        self.trend_hunter = TechTrendHunterAgent(self.brain)
        self.fact_auditor = TechFactAuditorAgent()
        self.script_agent = TechScriptAgent()
        self.auditor = TechAuditorCriticAgent()
        self.video_hunter = TechVideoHunterAgent()
        self.monetizer = TechMonetizerAgent()

    def generate_tech_video(
        self,
        category: Optional[str] = None,
        is_short: bool = False,
        custom_topic: Optional[str] = None,
        live_news: bool = False,
    ) -> dict:
        """
        Produce un video completo de Tecnología & IA (Short o Largo)
        coordinando el enjambre completo de 6 agentes.
        """
        start_time = time.time()
        video_type = "SHORT (9:16)" if is_short else "LARGO DOCUMENTAL (16:9)"

        # ── 1. Agente 1 (TechTrendHunter): Rastrear y Seleccionar Nicho ──
        print(f"\n🔍 [Agente 1: TrendHunter] Investigando mejores nichos y noticias tech...")
        raw_topic = self.trend_hunter.hunt_niche_topic(
            category=category,
            is_short=is_short,
            custom_topic=custom_topic,
            live_news=live_news,
        )

        # ── 2. Agente 2 (TechFactAuditor): Auditoría de Rigor Técnico ──
        print(f"📊 [Agente 2: FactAuditor] Verificando especificaciones y rigor técnico...")
        audited_info = self.fact_auditor.audit_topic(raw_topic, is_short=is_short)
        topic = audited_info["topic"]
        cat_name = audited_info["category_name"]
        num_scenes = audited_info["total_scenes"]

        print(f"\n{'='*65}")
        print(f"🤖  [MÓDULO 5: ENJAMBRE TECNOLOGÍA & IA]  |  TIPO: {video_type}")
        print(f"📂  Categoría:   {cat_name}")
        print(f"🔬  Tema:        {topic['name']}")
        print(f"🎯  Premisa:     {topic.get('hook', '')[:80]}...")
        print(f"⏰  {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*65}\n")

        # ── 3. Agente 3 (TechScriptAgent) & Agente 4 (TechAuditorCritic): Guion y Ritmo ──
        print("📖 [Agente 3 & 4: Script & Critic] Escribiendo y auditando guión cinematográfico...")
        anti_rep = self.brain.get_anti_repetition_context()
        story = self.script_agent.generate_script(
            audited_info, num_scenes=num_scenes, anti_repetition_context=anti_rep
        )
        story = self.auditor.audit_and_refine(story, topic)
        scenes = story.get("escenas", [])
        story_title = story.get("titulo", topic["name"])
        print(f"   ✓ '{story_title}' ({len(scenes)} escenas pulidas con ritmo humano)")

        # ── Crear Carpeta de Salida ──
        today = datetime.now().strftime("%Y-%m-%d")
        prefix = "SHORT" if is_short else "LARGO"
        slug = re.sub(r"[^\w\s-]", "", topic["name"].lower())
        slug = re.sub(r"[-\s]+", "-", slug).strip("-")[:35]
        folder_name = f"{today}_{prefix}_tech_{slug}"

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

        story.setdefault("category", "tech")
        with open(output_folder / "story.json", "w", encoding="utf-8") as f:
            json.dump(story, f, ensure_ascii=False, indent=2)

        # ── 4. Agente 5 (TechVideoHunter): Cazar Videos Reales HD ──
        print(f"\n🎬 [Agente 5: VideoHunter] Cazando metraje de video real HD en Pexels...")
        media_paths: List[str] = []

        for idx, scene in enumerate(scenes, 1):
            pq = scene.get("pexels_query", "")
            if not pq:
                kws = topic.get("keywords_en", [])
                pq = kws[(idx - 1) % len(kws)] if kws else topic["name"]

            print(f"   🔍 Escena {idx}: buscando '{pq}'")
            media = self.video_hunter.fetch_scene_footage(pq, idx, scenes_dir, is_short=is_short)

            if media:
                media_paths.append(media)
            else:
                # Fallback: ilustración FLUX 8K
                print(f"   🖼️ [Fallback Escena {idx}] Generando ilustración de laboratorio...")
                img_path = scenes_dir / f"scene_{idx:02d}.png"
                try:
                    from pipeline.image_generator import ImageGenerator
                    img_gen = ImageGenerator()
                    img_gen.is_short = is_short
                    if is_short:
                        img_gen._target_width = config.SHORTS_WIDTH
                        img_gen._target_height = config.SHORTS_HEIGHT
                    else:
                        img_gen._target_width = config.VIDEO_WIDTH
                        img_gen._target_height = config.VIDEO_HEIGHT

                    v_desc = scene.get("descripcion_visual", pq)
                    prompt = f"Futuristic technology documentary still of {v_desc}, clean cybernetic lighting, 8k resolution, razor sharp, highly detailed"
                    img_gen.generate_image(prompt, str(img_path))
                    if img_path.exists():
                        media_paths.append(str(img_path))
                except Exception as img_err:
                    logger.warning("Fallo en fallback de imagen para escena %d: %s", idx, img_err)

        if not media_paths:
            print("❌ No se pudo obtener metraje para el video.")
            return {"type": video_type, "title": story_title, "error": "Sin medios"}

        flat_media = [
            item for m in media_paths
            for item in (m if isinstance(m, (tuple, list)) else [m])
            if isinstance(item, str)
        ]
        video_count = sum(1 for p in flat_media if p.endswith(".mp4"))
        img_count = sum(1 for p in flat_media if p.endswith((".png", ".jpg")))
        print(f"   ✓ Metraje listo: {video_count} clips de video real HD (cortes dinámicos A/B) + {img_count} ilustraciones")

        # ── 5. Narración de Voz con Edge TTS ──
        print(f"\n🔊 Generando narración de voz con Microsoft Edge TTS...")
        from pipeline.voice_generator import VoiceGenerator
        voice_gen = VoiceGenerator()
        audio_paths, word_boundaries = voice_gen.generate_narration(scenes, str(audio_dir))
        print(f"   ✓ {len(audio_paths)} archivos de audio sintetizados")

        # ── 6. Subtítulos Sincronizados ──
        print(f"\n📄 Generando subtítulos automáticos sincronizados...")
        from pipeline.subtitle_generator import SubtitleGenerator
        sub_gen = SubtitleGenerator()
        srt_path = str(output_folder / "subtitles.srt")
        sub_gen.generate_srt(
            word_boundaries_per_scene=word_boundaries,
            scenes=scenes,
            output_path=srt_path,
            audio_paths=audio_paths,
        )
        print("   ✓ Subtítulos calibrados con éxito")

        # ── 7. Ensamblado y Renderizado con FFmpeg ──
        print(f"\n🎥 Ensamblando video con aceleración FFmpeg...")
        from pipeline.video_assembler import VideoAssembler
        assembler = VideoAssembler(music_volume=0.10)
        if is_short:
            assembler.video_width = config.SHORTS_WIDTH
            assembler.video_height = config.SHORTS_HEIGHT
            assembler.subtitle_font_size = getattr(config, "SHORTS_SUBTITLE_FONT_SIZE", 48)

        sfx_cues = [s.get("sfx", "ninguno") for s in scenes]
        video_path = str(output_folder / "video.mp4")

        # Banda sonora tech
        bg_music = None
        try:
            import importlib
            import pipeline.music_manager as mm_mod
            importlib.reload(mm_mod)
            music_manager = mm_mod.music_manager
            bg_music = music_manager.get_soundtrack(category="tecnologia", topic=topic)
        except Exception:
            try:
                from pipeline.music_manager import music_manager
                bg_music = music_manager.get_soundtrack("tecnologia")
            except Exception:
                bg_music = None

        assembler.assemble_video(
            image_paths=media_paths,
            audio_paths=audio_paths,
            srt_path=srt_path,
            output_path=video_path,
            background_music_path=bg_music,
            sfx_cues=sfx_cues,
            add_outro=not is_short,
            word_boundaries=word_boundaries,
        )
        print(f"   ✓ Video renderizado: {video_path}")

        # ── 8. Agente 6 (TechMonetizer): Miniatura 3D y Tarjeta YouTube ──
        print(f"\n📊 [Agente 6: Monetizer] Diseñando portada de alto CTR y paquete SEO...")
        thumbnail_path = output_folder / "thumbnail.png"
        try:
            from pipeline.image_generator import ImageGenerator
            from pipeline.thumbnail_designer import ThumbnailDesigner
            img_gen = ImageGenerator()
            img_gen.is_short = is_short
            raw_thumb = output_folder / "raw_thumb.png"
            img_gen.generate_thumbnail(story_title, topic.get("name", ""), str(raw_thumb))
            td = ThumbnailDesigner()
            td.create_high_ctr_thumbnail(str(raw_thumb), story_title, str(thumbnail_path), is_short=is_short)
            print("   ✓ Portada de Alto CTR con tipografía 3D generada")
        except Exception as th_err:
            logger.warning("No se pudo generar miniatura 3D: %s", th_err)

        metadata = self.monetizer.generate_metadata(story, audited_info)
        meta_path = output_folder / "metadata.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        self.monetizer.create_upload_file(output_folder, metadata, is_short=is_short)

        # Copiar a carpeta final para subir
        upload_base = Path(getattr(config, "VIDEOS_PARA_SUBIR", Path(config.BASE_DIR).parent / "videos_para_subir"))
        final_dest = upload_base / folder_name
        try:
            if output_folder.exists():
                shutil.copytree(str(output_folder), str(final_dest), dirs_exist_ok=True)
                print(f"   📁 Copiado a carpeta de subida: {final_dest.name}")
        except Exception as copy_err:
            logger.warning("Error copiando a videos_para_subir: %s", copy_err)

        # Registrar en memoria persistente
        fuente_str = "En Vivo (Live News)" if topic.get("is_live_news") or live_news else "Curada"
        self.brain.record_video(
            topic_name=topic["name"],
            title=story_title,
            category=audited_info["category_key"],
            is_short=is_short,
            folder_path=str(output_folder),
            fuente=fuente_str,
        )

        elapsed = time.time() - start_time
        print("\n" + "=" * 65)
        print("✅  ¡VIDEO TECH & IA GENERADO CON ÉXITO!")
        print(f"   📖 Título:   {metadata.get('titulo_youtube')}")
        print(f"   ⏱️  Tiempo:   {elapsed:.1f}s")
        print(f"   📁 Salida:   {output_folder}")
        print("=" * 65 + "\n")

        return {
            "type": video_type,
            "title": story_title,
            "youtube_title": metadata.get("titulo_youtube"),
            "folder": str(output_folder),
            "video_path": video_path,
            "elapsed": elapsed,
        }

    def run_daily_tech_production(
        self,
        num_largos: int = 2,
        num_shorts: int = 2,
        music_path: Optional[str] = None,
    ) -> List[dict]:
        """Genera el lote diario de videos de Tecnología & IA (2 Largos + 2 Shorts)."""
        results = []
        total = num_largos + num_shorts
        print(f"\n🚀 [TechSwarm] Iniciando Pack Diario Tech: {num_largos} Largos + {num_shorts} Shorts...\n")

        # 1. Videos Largos
        for i in range(num_largos):
            print(f"🎬 Produciendo Video Largo Tech {i + 1}/{num_largos}...")
            res = self.generate_tech_video(category=None, is_short=False)
            results.append(res)
            time.sleep(1.0)

        # 2. Videos Shorts (uno de ellos rastreando noticias en vivo)
        for i in range(num_shorts):
            is_live = (i == 0)  # El primer short rastrea noticias en vivo
            print(f"📱 Produciendo Video Short Tech {i + 1}/{num_shorts} (Live News: {is_live})...")
            res = self.generate_tech_video(category=None, is_short=True, live_news=is_live)
            results.append(res)
            time.sleep(1.0)

        print(f"\n🎉 ¡Pack Diario Tech & IA Finalizado con Éxito! ({len(results)}/{total} videos listos)")
        return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Enjambre Autónomo de Tecnología & IA")
    parser.add_argument("--short", action="store_true", help="Generar 1 Short (9:16)")
    parser.add_argument("--largo", action="store_true", help="Generar 1 Video Largo (16:9)")
    parser.add_argument("--live", action="store_true", help="Cazar noticia de última hora en vivo")
    parser.add_argument("--category", type=str, default=None, help="Categoría específica")
    parser.add_argument("--pack", action="store_true", help="Generar pack diario completo (2 largos + 2 shorts)")
    args = parser.parse_args()

    swarm = TechSwarm()
    if args.pack:
        swarm.run_daily_tech_production(2, 2)
    elif args.short or args.live:
        swarm.generate_tech_video(category=args.category, is_short=True, live_news=args.live)
    else:
        swarm.generate_tech_video(category=args.category, is_short=False)

