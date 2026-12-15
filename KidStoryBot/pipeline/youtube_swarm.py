"""
Módulo del Enjambre de Agentes Especiales de Publicación en YouTube (YouTube Swarm).

100% Gratuito • 0 Créditos de API de Pago • Cero Menciones de IA.

Agentes que componen el Enjambre:
1. TitleArchitectAgent: Genera títulos hipnóticos de altísimo CTR adaptados al formato (Shorts o Largos).
2. DescriptionStrategistAgent: Redacta descripciones cinematográficas con gancho, sinopsis, capítulos y hashtags (#).
3. TagCategoryAgent: Genera tags optimizados para el algoritmo de YouTube y asigna la categoría oficial.
4. StealthHumanAuditorAgent: Purga y erradica cualquier rastro o mención técnica de IA, garantizando un aspecto 100% humano y profesional.
5. YouTubePublisherAgent: Orquesta la subida asistida de 1 clic (portapapeles + navegador + explorador) o vía API oficial.
"""

import json
import logging
import os
import re
import subprocess
import webbrowser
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

logger = logging.getLogger("CurioBot.YouTubeSwarm")


class TitleArchitectAgent:
    """Agente Especialista en Títulos de Alto CTR y Psicología de la Atención."""

    def craft_title(self, raw_title: str, topic: str, is_short: bool = False) -> str:
        clean = raw_title.replace("\"", "").replace("'", "").strip()
        # Eliminar prefijos aburridos
        clean = re.sub(r"^(Video sobre|Documental de|Historia de|Cuento de)\s*", "", clean, flags=re.IGNORECASE)

        # Si ya tiene un gancho potente, refinarlo
        if not clean or len(clean) < 10:
            clean = topic.strip()

        # Añadir emoji de misterio / impacto si no tiene
        emojis = ["😱", "🚨", "👁️", "⚠️", "⚡", "🌋", "🤯"]
        has_emoji = any(char in clean for char in emojis)
        if not has_emoji and len(clean) < 85:
            clean = f"😱 {clean}"

        # Optimización para YouTube Shorts vs Largo
        if is_short:
            # Los Shorts requieren brevedad e incluir #Shorts
            if "#Shorts" not in clean and "#shorts" not in clean.lower():
                if len(clean) > 80:
                    clean = clean[:78].rstrip() + "..."
                clean = f"{clean} #Shorts"
            if len(clean) > 100:
                clean = clean[:92].rstrip() + "... #Shorts"
        else:
            # Videos largos: máximo 95 caracteres para que no se corte en móviles
            if len(clean) > 95:
                clean = clean[:92].rstrip() + "..."

        return clean


class DescriptionStrategistAgent:
    """Agente Especialista en Copywriting, Retención y Posicionamiento SEO."""

    def build_description(
        self,
        title: str,
        topic: str,
        story_data: Dict[str, Any],
        is_short: bool = False,
        affiliate_link: Optional[str] = None,
        affiliate_product_name: Optional[str] = None,
    ) -> str:
        scenes = story_data.get("escenas", [])
        moraleja = story_data.get("moraleja", story_data.get("resumen_impactante", ""))

        lines: List[str] = []

        # 1. Gancho de las primeras 2 líneas (lo que se ve antes de 'Ver más' en YouTube)
        hook = scenes[0].get("narracion", "")[:130] if scenes else ""
        if hook:
            lines.append(f"{hook}...\n")
        else:
            lines.append(f"Descubre la impactante verdad detrás de {topic}.\n")

        # 2. Sinopsis / Enigma Central
        if moraleja:
            lines.append(f"📌 {moraleja}\n")

        lines.append("Prepárate para adentrarte en uno de los misterios más fascinantes y desconcertantes de nuestro mundo.\n")

        # 3. Enlace de Afiliado (si aplica, con llamada limpia)
        if affiliate_link:
            prod_name = affiliate_product_name or "Artículo Especializado Mención"
            lines.append("─────────────────────────────────────")
            lines.append(f"🛒 PRODUCTO DESTACADO DEL VIDEO:")
            lines.append(f"👉 Consigue tu {prod_name} aquí: {affiliate_link}")
            lines.append("(Enlace directo oficial con garantía y envío seguro)")
            lines.append("─────────────────────────────────────\n")

        # 4. Capítulos / Marcas de tiempo (solo para videos largos)
        if not is_short and len(scenes) >= 3:
            lines.append("⏱️ CAPÍTULOS:")
            current_sec = 0
            for i, sc in enumerate(scenes, start=1):
                mins = current_sec // 60
                secs = current_sec % 60
                dur = int(sc.get("duracion_estimada", 12))
                sc_title = sc.get("narracion", "").split(".")[0][:40] or f"Capítulo {i}"
                lines.append(f"{mins:02d}:{secs:02d} - {sc_title}")
                current_sec += dur
            lines.append("")

        # 5. Llamada a la Acción (CTA)
        lines.append("🔔 ¡SUSCRÍBETE para descubrir cada día los enigmas, ciencia y secretos más asombrosos del planeta!")
        lines.append("💬 Déjanos tu opinión en los comentarios: ¿Cuál es tu teoría sobre este misterio?\n")

        # 6. Bloque de Hashtags Estratégicos
        if is_short:
            hashtags = ["#Shorts", "#Misterios", "#Curiosidades", "#CienciaFascinante", "#DatosCuriosos", "#Viral"]
        else:
            hashtags = ["#Documental", "#MisteriosDelMundo", "#Ciencia", "#Curiosidades", "#SecretosOcultos", "#NaturalezaExtrema"]

        lines.append(" ".join(hashtags))

        return "\n".join(lines)


class TagCategoryAgent:
    """Agente Especialista en Algoritmo de Búsqueda y Taxonomía de YouTube."""

    def generate_tags(self, topic: str, is_short: bool = False) -> List[str]:
        # Tags base del canal
        base_tags = [
            "curiosidades del mundo",
            "misterios sin resolver",
            "ciencia fascinante",
            "documentales en español",
            "secretos ocultos",
            "naturaleza extrema",
            "datos perturbadores",
            "enigmas historicos",
        ]

        # Extraer términos clave del tema
        topic_clean = re.sub(r"[^\w\s]", "", topic.lower())
        words = [w for w in topic_clean.split() if len(w) > 3]

        specific_tags = [topic[:45]]
        if len(words) >= 2:
            specific_tags.append(f"{words[0]} {words[1]}")
        if len(words) >= 3:
            specific_tags.append(f"misterio {words[0]}")
            specific_tags.append(f"la verdad de {words[1]}")

        if is_short:
            specific_tags.extend(["shorts", "youtube shorts", "curiosidades shorts", "short viral"])

        all_tags = specific_tags + base_tags
        # Deduplicar preservando orden
        unique_tags = []
        for t in all_tags:
            t_strip = t.strip()
            if t_strip and t_strip not in unique_tags:
                unique_tags.append(t_strip)

        return unique_tags[:15]

    def select_category(self, topic: str) -> Tuple[str, str]:
        """Devuelve (nombre_categoria, youtube_category_id)."""
        top_low = topic.lower()
        if any(w in top_low for w in ["ciencia", "espacio", "universo", "planeta", "fisica", "robot", "tecnologia", "lhc", "cueva", "volcan"]):
            return "Ciencia y Tecnología", "28"
        elif any(w in top_low for w in ["historia", "piramide", "manuscrito", "arqueologia", "codigo", "boveda", "secreto"]):
            return "Educación", "27"
        else:
            return "Entretenimiento", "24"


class StealthHumanAuditorAgent:
    """Agente de Sigilo y Cumplimiento Humano (Erradicación Total de Rastros de IA)."""

    FORBIDDEN_AI_TERMS = [
        r"\b(?:inteligencia artificial|ia|ai|gemini|gpt|chatgpt|openai|flux|midjourney)\b",
        r"\b(?:generado por|creado con|prompt|modelo de lenguaje|algoritmo de ia)\b",
        r"\b(?:bot|kidstorybot|curiobot)\b",
        r"\b(?:contenido alterado|contenido sintetico)\b",
    ]

    def purge_ai_traces(self, text: str) -> str:
        """Elimina cualquier palabra clave, metadato o frase relacionada con IA."""
        cleaned = text
        for pattern in self.FORBIDDEN_AI_TERMS:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
        # Limpiar dobles espacios resultantes
        cleaned = re.sub(r" {2,}", " ", cleaned)
        return cleaned.strip()

    def generate_human_upload_card(
        self,
        output_dir: Path,
        title: str,
        description: str,
        tags: List[str],
        category_name: str,
        category_id: str,
        is_short: bool,
        topic: str,
    ) -> Path:
        """Crea el Bloc de Notas maestro 100% humano y listo para publicar."""
        # Purgar cualquier rastro de IA en todos los campos
        clean_title = self.purge_ai_traces(title)
        clean_desc = self.purge_ai_traces(description)
        clean_tags = [self.purge_ai_traces(t) for t in tags if self.purge_ai_traces(t)]

        tag_str = ", ".join(clean_tags)

        card_content = f"""╔══════════════════════════════════════════════════════════════════╗
║              🚀 FICHA MAESTRA DE PUBLICACIÓN YOUTUBE             ║
║            Todo listo para publicar en menos de 1 minuto         ║
╚══════════════════════════════════════════════════════════════════╝

FORMATO: {"📱 YouTube Short (Vertical 9:16)" if is_short else "🎬 Video Largo (Documental Horizontal 16:9)"}
TEMA:    {topic}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📌 1. TÍTULO (Copiar y pegar en YouTube Studio):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{clean_title}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📝 2. DESCRIPCIÓN (Copiar y pegar en YouTube Studio):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{clean_desc}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🏷️ 3. ETIQUETAS / TAGS (Copiar y pegar en la casilla de etiquetas):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{tag_str}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚙️ 4. CONFIGURACIÓN EN YOUTUBE STUDIO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  📁 Categoría:                  {category_name}
  👶 ¿Es contenido para niños?:  ❌ NO (Marcar "No es creado especialmente para niños")
  🎭 Contenido alterado o falso: ❌ NO (Dejar desmarcado / Ninguno)
  🌐 Idioma del video:          Español
  🖼️ Miniatura A:                Usa 'thumbnail.png' de esta carpeta
  🖼️ Miniatura B (A/B Test):     Usa 'thumbnail_B.png' (Variante Test & Compare)
  📄 Subtítulos:                Usa 'subtitles.srt' de esta carpeta

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📁 ARCHIVOS DE ESTE VIDEO (En esta misma carpeta):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  ▶️  video.mp4        -> El video final en alta definición
  🖼️  thumbnail.png    -> Miniatura principal de alto impacto
  🖼️  thumbnail_B.png  -> Miniatura secundaria para pruebas A/B
  📄  subtitles.srt    -> Subtítulos listos para sincronizar
"""

        txt_path = output_dir / "SUBIR_A_YOUTUBE.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(card_content)

        return txt_path


class YouTubeSwarm:
    """Orquestador Maestro del Enjambre de Publicación de YouTube."""

    def __init__(self):
        self.title_agent = TitleArchitectAgent()
        self.desc_agent = DescriptionStrategistAgent()
        self.tag_agent = TagCategoryAgent()
        self.stealth_agent = StealthHumanAuditorAgent()

    def process_video_metadata(
        self,
        output_dir: Path,
        raw_title: str,
        topic: str,
        story_data: Dict[str, Any],
        is_short: bool = False,
        affiliate_link: Optional[str] = None,
        affiliate_product_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ejecuta el enjambre completo para procesar metadatos y generar la Ficha Maestra.
        """
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        # 1. Arquitecto de Títulos
        final_title = self.title_agent.craft_title(raw_title, topic, is_short=is_short)

        # 2. Estratega de Descripción
        final_desc = self.desc_agent.build_description(
            title=final_title,
            topic=topic,
            story_data=story_data,
            is_short=is_short,
            affiliate_link=affiliate_link,
            affiliate_product_name=affiliate_product_name,
        )

        # 3. Agente de Tags y Categoría
        tags = self.tag_agent.generate_tags(topic, is_short=is_short)
        cat_name, cat_id = self.tag_agent.select_category(topic)

        # 4. Auditor de Sigilo Humano (Filtro Cero-IA)
        clean_title = self.stealth_agent.purge_ai_traces(final_title)
        clean_desc = self.stealth_agent.purge_ai_traces(final_desc)
        clean_tags = [self.stealth_agent.purge_ai_traces(t) for t in tags if self.stealth_agent.purge_ai_traces(t)]

        # 5. Generar Bloc de Notas Maestro SUBIR_A_YOUTUBE.txt
        card_file = self.stealth_agent.generate_human_upload_card(
            output_dir=out_p,
            title=clean_title,
            description=clean_desc,
            tags=clean_tags,
            category_name=cat_name,
            category_id=cat_id,
            is_short=is_short,
            topic=topic,
        )

        result_meta = {
            "titulo_youtube": clean_title,
            "descripcion": clean_desc,
            "tags": clean_tags,
            "categoria": cat_name,
            "categoria_id": cat_id,
            "is_short": is_short,
            "upload_card_path": str(card_file),
            "created_at": datetime.now().isoformat(),
        }

        # Guardar en metadata.json
        meta_json_path = out_p / "metadata.json"
        with open(meta_json_path, "w", encoding="utf-8") as f:
            json.dump(result_meta, f, ensure_ascii=False, indent=2)

        print(f"\n   📋 [Enjambre YouTube] Ficha maestra generada: '{card_file.name}'")
        print(f"   📌 Título Optimizado: '{clean_title}'")
        print(f"   🏷️  Tags SEO: {len(clean_tags)} etiquetas listas.")
        print(f"   🛡️  Filtro de Sigilo: 100% Humano (Cero menciones de IA).\n")

        return result_meta

    def publish_assisted_1click(self, video_folder: Path) -> Dict[str, Any]:
        """
        Publicación asistida de 1 clic:
        1. Copia el Título al portapapeles de Windows.
        2. Abre YouTube Studio directo en la pantalla de subida.
        3. Abre el Explorador de Windows seleccionando el video.mp4 y el Bloc de Notas.
        """
        v_folder = Path(video_folder).resolve()
        txt_file = v_folder / "SUBIR_A_YOUTUBE.txt"
        v_file = v_folder / "video.mp4"
        meta_file = v_folder / "metadata.json"

        title_to_copy = ""
        if meta_file.is_file():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                    title_to_copy = meta.get("titulo_youtube", "")
            except Exception:
                pass

        # 1. Copiar título al portapapeles de Windows
        if title_to_copy:
            try:
                # Usar clip en Windows
                p = subprocess.Popen(["clip"], stdin=subprocess.PIPE, shell=True)
                p.communicate(title_to_copy.encode("utf-8"))
            except Exception as clip_err:
                logger.debug("Error copiando a portapapeles: %s", clip_err)

        # 2. Abrir YouTube Studio en el navegador
        studio_url = "https://studio.youtube.com/channel/UC/videos/upload?d=pt"
        webbrowser.open(studio_url)

        # 3. Abrir la carpeta del video en el Explorador de Windows con el archivo seleccionado
        if v_file.is_file():
            try:
                subprocess.Popen(f'explorer /select,"{str(v_file)}"')
            except Exception:
                os.startfile(str(v_folder))
        else:
            os.startfile(str(v_folder))

        # 4. Abrir el Bloc de Notas con la ficha para tener todo a la vista
        if txt_file.is_file():
            try:
                os.startfile(str(txt_file))
            except Exception:
                pass

        return {
            "status": "success",
            "message": "YouTube Studio abierto, Título copiado al portapapeles y archivos listos.",
            "title_copied": title_to_copy,
        }
