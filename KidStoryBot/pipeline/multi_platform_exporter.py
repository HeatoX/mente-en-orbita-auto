"""
Exportador Multi-Plataforma Automático (Portado de Monopolio Cero — 100% Gratis).

Genera automáticamente para cada Short producido:
- FICHA_TIKTOK.txt (Caption viral corta <=150 chars + hashtags de alto alcance #fyp #parati)
- FICHA_INSTAGRAM_REELS.txt (Caption de retención larga + bloque de 25-30 hashtags para primer comentario)
Adaptado dinámicamente al nicho del módulo (Motivación/Estoicismo, Viajes, Ciencia/Misterio, Tech/IA, Monopolios/Imperios, Quiz, eBay).
"""

import re
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, Union


CATEGORY_PROFILES: Dict[str, Dict[str, str]] = {
    "motivacion": {
        "channel": "MENTE ESTOICA & ÉXITO",
        "tiktok_cta": "🔥 Sígueme para forjar una mente inquebrantable",
        "tiktok_tags": (
            "#estoicismo #motivacion #disciplina #mentalidad #exito #fyp #parati "
            "#viral #marcoaurelio #seneca #desarrollopersonal #filosofia #liderazgo #superacion"
        ),
        "ig_hook": "La mayoría ignora esta ley hasta que es demasiado tarde. Léelo dos veces.",
        "ig_tags": (
            "#estoicismo #motivacion #disciplina #mentalidadganadora #exito #filosofiaestoica "
            "#marcoaurelio #seneca #epicteto #desarrollopersonal #crecimientopersonal #habitos "
            "#liderazgo #fuerzamental #superacionpersonal #reels #reelsviral #explorar #viral "
            "#sabiduria #reflexion #frasesmotivadoras #psicologia #enfoque #metas"
        ),
    },
    "viajes": {
        "channel": "DESTINOS SECRETOS 4K",
        "tiktok_cta": "✈️ Sígueme para descubrir los rincones más irreales del planeta",
        "tiktok_tags": (
            "#viajes #turismo #destinos #lugaresincreibles #travel #fyp #parati "
            "#viral #vacaciones #mundo #naturaleza #aventura #bucketlist #wanderlust"
        ),
        "ig_hook": "¿Con quién irías a este lugar por lo menos una vez en la vida? Etiquétalo abajo.",
        "ig_tags": (
            "#viajes #turismo #destinos #viajar #lugaresmagicos #travelreels #wanderlust "
            "#aventuras #vacaciones #naturaleza #arquitectura #maravillasdelmundo #bucketlist "
            "#explorarelplaneta #reels #reelsviral #explorar #viral #paisajes "
            "#consejosdeviaje #viajeros #destinosturisticos #fotografiadeviajes #paraíso"
        ),
    },
    "monopolios": {
        "channel": "MONOPOLIO CERO",
        "tiktok_cta": "🕵️ Sígueme para más investigaciones y secretos corporativos",
        "tiktok_tags": (
            "#monopolio #negocios #finanzas #dinero #empresas #fyp #parati "
            "#viral #documental #investigacion #secretos #capitalismo "
            "#economia #poder #corporaciones #historiaempresarial"
        ),
        "ig_hook": "¿Sabías esto? La mayoría de personas no tiene idea de cómo funciona este imperio por dentro.",
        "ig_tags": (
            "#negocios #finanzas #dinero #documental #investigacion #monopolio "
            "#capitalismo #economia #empresas #poder #secretos #historiaempresarial "
            "#emprendimiento #inversion #riqueza #corporaciones "
            "#reels #reelsviral #explorar #viral #educativo "
            "#sabiasque #datoscuriosos #increible #podercorporativo #estrategia"
        ),
    },
    "tech": {
        "channel": "CÓDIGO FUTURO & IA",
        "tiktok_cta": "🤖 Sígueme para dominar la Inteligencia Artificial y el futuro",
        "tiktok_tags": (
            "#ia #inteligenciaartificial #tecnologia #futuro #tech #fyp #parati "
            "#viral #innovacion #robots #ciencia #chatgpt #programacion #noticiasia"
        ),
        "ig_hook": "El futuro ya nos alcanzó y esto cambiará todas las reglas del juego en los próximos meses.",
        "ig_tags": (
            "#inteligenciaartificial #tecnologia #ia #futuro #innovacion #techreels "
            "#ciencia #robotica #automatizacion #chatgpt #openai #computacion "
            "#tendencias #ingenieria #reels #reelsviral #explorar #viral #educativo "
            "#sabiasque #avancestecnologicos # RevolucionDigital #bigdata #ciberseguridad"
        ),
    },
    "ciencia": {
        "channel": "CURIOBOT DOCUMENTALES",
        "tiktok_cta": "🧬 Sígueme para más misterios científicos e históricos reales",
        "tiktok_tags": (
            "#ciencia #misterio #historia #curiosidades #sabiasque #fyp #parati "
            "#viral #documental #universo #espacio #descubrimiento #datoscuriosos #enigmas"
        ),
        "ig_hook": "El 99% de las personas jamás escuchó hablar de este fenómeno real documentado por la ciencia.",
        "ig_tags": (
            "#ciencia #misterios #historia #curiosidades #sabiasque #datoscuriosos "
            "#documental #universo #astronomia #naturaleza #arqueologia #enigmas "
            "#descubrimientos #educacion #reels #reelsviral #explorar #viral "
            "#increible #culturageneral #fisica #biologia #planeta #asombroso"
        ),
    },
    "quiz": {
        "channel": "DESAFÍO MENTAL QUIZ",
        "tiktok_cta": "🧠 ¿Cuántas acertaste? Pon tu resultado en los comentarios",
        "tiktok_tags": (
            "#quiz #trivia #preguntas #culturageneral #reto #fyp #parati "
            "#viral #test #adivina #inteligencia #juegosmentales #sabiasque"
        ),
        "ig_hook": "Comenta cuántas lograste acertar antes de que se acabara el reloj ⏱️👇",
        "ig_tags": (
            "#quiz #trivia #culturageneral #preguntasyrespuestas #retomental #adivinanzas "
            "#inteligencia #educativo #aprende #curiosidades #sabiasque #datoscuriosos "
            "#reels #reelsviral #explorar #viral #entretenimiento #juegomental"
        ),
    },
    "ebay": {
        "channel": "TOP GADGETS & OFERTAS",
        "tiktok_cta": "🛒 Enlace directo en el comentario fijado y perfil",
        "tiktok_tags": (
            "#gadgets #ofertas #tecnologia #productosvirales #compras #fyp #parati "
            "#viral #ebay #unboxing #reseña #calidadprecio #recomendados"
        ),
        "ig_hook": "Uno de los productos con mejor relación calidad-precio del año. Link en bio y comentarios.",
        "ig_tags": (
            "#gadgets #tecnologia #comprasinteligentes #ofertas #productosvirales #unboxing "
            "#review #recomendaciones #ebay #setup #accesorios #innovacion "
            "#reels #reelsviral #explorar #viral #comprasonline"
        ),
    },
}


def _clean_title(title: str) -> str:
    """Limpia emojis astrales y hashtags residuales del título para una caption limpia."""
    cleaned = re.sub(
        r'[\U00010000-\U0010ffff\u2190-\u2bff\u2600-\u27bf\ufe00-\ufe0f]',
        '',
        str(title or "")
    )
    cleaned = re.sub(r'#\S+', '', cleaned)
    return re.sub(r'\s+', ' ', cleaned).strip()


def export_all_platforms(
    output_dir: Union[str, Path],
    title: str,
    category: str = "ciencia",
    extra_description: str = "",
    copy_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, str]:
    """
    Genera FICHA_TIKTOK.txt y FICHA_INSTAGRAM_REELS.txt en output_dir
    (y opcionalmente las copia a copy_dir en videos_para_subir/).
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    cat_key = str(category or "ciencia").lower().strip()
    if cat_key not in CATEGORY_PROFILES:
        for k in CATEGORY_PROFILES:
            if k in cat_key:
                cat_key = k
                break
        else:
            cat_key = "ciencia"

    prof = CATEGORY_PROFILES[cat_key]
    title_clean = _clean_title(title) or "Documental Exclusivo"

    topic_words = [
        w.lower() for w in re.findall(r'[A-Za-zÁÉÍÓÚáéíóúÑñ]{4,}', title_clean)
        if w.lower() not in {"como", "para", "este", "esta", "estos", "estas", "todo", "toda", "pero", "porque", "cuando", "donde", "quien"}
    ]
    topic_tags = " ".join(f"#{w}" for w in topic_words[:5])

    # 1. FICHA TIKTOK
    tiktok_caption = f"{title_clean} {prof['tiktok_cta']}"
    tiktok_content = f"""================================================================================
FICHA DE PUBLICACIÓN — TIKTOK ({prof['channel']})
TEMA: {title_clean}
================================================================================

[1] CAPTION (Pegar en la descripción de TikTok — máx 150 chars):
{tiktok_caption[:150]}

--------------------------------------------------------------------------------
[2] HASHTAGS (Pegar justo después de la caption):
{topic_tags} {prof['tiktok_tags']}

--------------------------------------------------------------------------------
[3] CONFIGURACIÓN RECOMENDADA:
- Sonido: Original (ya incluye narración masterizada + música + SFX)
- Permitir Duet / Stitch: Sí
- Portada: Seleccionar el primer fotograma (Miniatura de Alto CTR integrada)
- Horario óptimo: 18:00 - 21:30 hora local
================================================================================
"""
    tiktok_file = out_path / "FICHA_TIKTOK.txt"
    tiktok_file.write_text(tiktok_content, encoding="utf-8")

    # 2. FICHA INSTAGRAM REELS
    extra_line = f"\n{extra_description.strip()}\n" if extra_description and len(extra_description.strip()) < 280 else ""
    ig_caption = (
        f"🔴 {title_clean}\n\n"
        f"{prof['ig_hook']}{extra_line}\n"
        f"💡 Guarda este Reel para no olvidarlo 🔖\n"
        f"👉 Síguenos para contenido diario de élite\n"
        f"💬 ¿Qué opinas? Déjalo en los comentarios 👇"
    )
    ig_content = f"""================================================================================
FICHA DE PUBLICACIÓN — INSTAGRAM REELS ({prof['channel']})
TEMA: {title_clean}
================================================================================

[1] CAPTION (Pegar en la descripción del Reel):
{ig_caption}

--------------------------------------------------------------------------------
[2] HASHTAGS — PRIMER COMENTARIO (Publicar inmediatamente en comentarios):
{topic_tags} {prof['ig_tags']}

--------------------------------------------------------------------------------
[3] CONFIGURACIÓN RECOMENDADA:
- Audio: Audio original
- Compartir también en el Feed principal: SÍ
- Portada: Usar miniatura generada (thumbnail.png) o primer fotograma
- Horario óptimo: 12:00 - 14:00 o 19:00 - 21:30
================================================================================
"""
    ig_file = out_path / "FICHA_INSTAGRAM_REELS.txt"
    ig_file.write_text(ig_content, encoding="utf-8")

    if copy_dir:
        c_dir = Path(copy_dir)
        if c_dir.exists() and c_dir.resolve() != out_path.resolve():
            try:
                shutil.copy2(str(tiktok_file), str(c_dir / "FICHA_TIKTOK.txt"))
                shutil.copy2(str(ig_file), str(c_dir / "FICHA_INSTAGRAM_REELS.txt"))
            except Exception:
                pass

    return {
        "tiktok": str(tiktok_file),
        "instagram": str(ig_file),
    }
