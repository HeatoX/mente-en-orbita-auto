"""
Módulo de Tarjetas Cinematográficas de Élite (Portado de Monopolio Cero — 100% Gratis).

Genera:
1. Tarjeta de Apertura Glassmorphism Noir & Gold (1080x1920 RGBA) en Zona Segura Superior (Y=315..530)
   para los primeros 3.4 segundos del Short, sin chocar con subtítulos ni con la UI de YouTube Shorts.
2. Tarjeta Interactiva de Cierre CTA (1080x1920 RGBA) para los últimos 3.2 segundos del Short.
3. Tarjetas de Datos 3D (Stat Slam / Expediente Prensa) sobre fondos fotográficos reales.
"""

import os
import re
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, Union
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

W = 1080
H = 1920

ASSETS_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
WIN_FONTS_DIR = Path(r"C:\Windows\Fonts")


def _get_font(font_name: str, size: int) -> ImageFont.FreeTypeFont:
    """Resuelve fuentes desde assets/fonts/ (BebasNeue, Montserrat, Cinzel) o Windows Fonts."""
    candidates = [
        ASSETS_FONTS_DIR / font_name,
        WIN_FONTS_DIR / font_name,
        ASSETS_FONTS_DIR / "BebasNeue.ttf",
        ASSETS_FONTS_DIR / "Montserrat-Bold.ttf",
        WIN_FONTS_DIR / "segoeuib.ttf",
        WIN_FONTS_DIR / "arialbd.ttf",
        WIN_FONTS_DIR / "impact.ttf",
    ]
    for cand in candidates:
        if cand.exists():
            try:
                return ImageFont.truetype(str(cand), size)
            except Exception:
                continue
    return ImageFont.load_default()


def _clean_text_for_font(text: str) -> str:
    """Elimina emojis BMP y suplementarios que dibujan cuadros vacíos ☒ en BebasNeue/Montserrat."""
    cleaned = re.sub(
        r'[\u2190-\u2bff\u2600-\u27bf\ufe00-\ufe0f\u200d\U00010000-\U0010ffff]',
        '',
        str(text or "")
    )
    cleaned = re.sub(r'[☢️🔥⚡🚨💥👁️💰⚠️☕⌚✈️⚽🏛️⚔️🌍🕵️🤖🧪]', '', cleaned)
    cleaned = re.sub(r'#\S+', '', cleaned)  # remover hashtags como #Shorts del título visual
    return re.sub(r'\s+', ' ', cleaned).strip()


def render_vertical_opening_title_overlay(
    title: str,
    out_png: Union[str, Path],
    kicker: str = "DOCUMENTAL EXCLUSIVO",
    accent_rgb: Tuple[int, int, int] = (253, 224, 71),
) -> Path:
    """
    Genera una tarjeta de título cinematográfica RGBA (1080x1920) para la apertura del Short (0.0s - 3.4s).
    Ubicada en la Zona Segura Superior (Y = 305..520), libre de la interfaz de YouTube Shorts
    y de los subtítulos inferiores, con estética Glassmorphism Noir & Gold.
    """
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    clean_t = _clean_text_for_font(title).upper()
    if not clean_t:
        clean_t = "HISTORIA OCULTA"
    # Limitar longitud extrema para mantener impacto visual en máximo 3 líneas
    words_all = clean_t.split()
    if len(words_all) > 11:
        clean_t = " ".join(words_all[:11])

    kicker_clean = _clean_text_for_font(kicker).upper() or "EDICIÓN ESPECIAL"

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dummy = ImageDraw.Draw(overlay)

    font_kicker = _get_font("Montserrat-Bold.ttf", 22)
    font_title = _get_font("BebasNeue.ttf", 70)

    max_w = 880
    words = clean_t.split()
    lines = []
    curr = []
    for w in words:
        test = " ".join(curr + [w])
        bbox = dummy.textbbox((0, 0), test, font=font_title)
        if (bbox[2] - bbox[0]) <= max_w or not curr:
            curr.append(w)
        else:
            lines.append(" ".join(curr))
            curr = [w]
    if curr:
        lines.append(" ".join(curr))

    if len(lines) > 3:
        font_title = _get_font("BebasNeue.ttf", 56)
        lines = []
        curr = []
        for w in words:
            test = " ".join(curr + [w])
            bbox = dummy.textbbox((0, 0), test, font=font_title)
            if (bbox[2] - bbox[0]) <= max_w or not curr:
                curr.append(w)
            else:
                lines.append(" ".join(curr))
                curr = [w]
        if curr:
            lines.append(" ".join(curr))
        lines = lines[:3]

    k_bbox = dummy.textbbox((0, 0), kicker_clean, font=font_kicker)
    kw = k_bbox[2] - k_bbox[0]
    kh = k_bbox[3] - k_bbox[1]

    line_bboxes = [dummy.textbbox((0, 0), l, font=font_title) for l in lines]
    line_hs = [bb[3] - bb[1] for bb in line_bboxes]

    line_spacing = 10
    pad_x = 42
    pad_y = 24

    pill_w = kw + 44
    pill_h = kh + 18
    pill_x0 = (W - pill_w) // 2
    pill_y0 = 295
    pill_x1 = pill_x0 + pill_w
    pill_y1 = pill_y0 + pill_h

    max_line_w = max((bb[2] - bb[0] for bb in line_bboxes), default=400)
    card_w = min(W - 80, max_line_w + pad_x * 2)
    card_h = pad_y * 2 + sum(line_hs) + line_spacing * max(0, len(lines) - 1)

    card_x0 = (W - card_w) // 2
    card_y0 = pill_y1 + 10
    card_x1 = card_x0 + card_w
    card_y1 = card_y0 + card_h

    # Sombra suave multicapa
    s_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(s_layer)
    s_draw.rounded_rectangle([pill_x0, pill_y0 + 6, pill_x1, pill_y1 + 6], radius=pill_h // 2, fill=(0, 0, 0, 160))
    s_draw.rounded_rectangle([card_x0 + 4, card_y0 + 8, card_x1 + 4, card_y1 + 8], radius=18, fill=(0, 0, 0, 195))
    s_layer = s_layer.filter(ImageFilter.GaussianBlur(14))
    overlay = Image.alpha_composite(overlay, s_layer)

    # Fondo de píldora y tarjeta glassmorphic noir
    c_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(c_layer)
    c_draw.rounded_rectangle(
        [pill_x0, pill_y0, pill_x1, pill_y1],
        radius=pill_h // 2,
        fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 248)
    )
    c_draw.text(
        (pill_x0 + 22, pill_y0 + 7 - k_bbox[1]),
        kicker_clean,
        font=font_kicker,
        fill=(10, 14, 22, 255)
    )

    c_draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=18,
        fill=(8, 12, 18, 232),
        outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 140),
        width=2
    )
    overlay = Image.alpha_composite(overlay, c_layer)

    draw = ImageDraw.Draw(overlay)
    cy = card_y0 + pad_y
    for idx, l in enumerate(lines):
        bb = line_bboxes[idx]
        lw = bb[2] - bb[0]
        lx = (W - lw) // 2
        draw_y = cy - bb[1]
        for ox, oy in [(-3, -3), (3, 3), (0, 4), (4, 0)]:
            draw.text((lx + ox, draw_y + oy), l, font=font_title, fill=(0, 0, 0, 240))
        col = (255, 255, 255, 255) if idx < len(lines) - 1 else (accent_rgb[0], accent_rgb[1], accent_rgb[2], 255)
        draw.text((lx, draw_y), l, font=font_title, fill=col)
        cy += line_hs[idx] + line_spacing

    overlay.save(str(out_png), "PNG")
    return out_png


def render_vertical_stat_card_image(
    spec: Dict[str, Any],
    out_png: Union[str, Path],
    bg_source: Optional[Union[str, Path, Image.Image]] = None,
) -> Path:
    """
    Genera una imagen 1080x1920 con placa 3D de impacto numérico o titular (estilo Monopolio Cero)
    sobre un fondo fotográfico oscurecido y desenfocado. Ideal para escenas de datos clave.
    """
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    # Preparar fondo 1080x1920
    bg_img = None
    if bg_source:
        try:
            if isinstance(bg_source, Image.Image):
                bg_img = bg_source.convert("RGB")
            elif Path(bg_source).exists():
                bg_img = Image.open(str(bg_source)).convert("RGB")
        except Exception:
            bg_img = None

    if bg_img is not None:
        bg_img = ImageOps.fit(bg_img, (W, H), method=Image.Resampling.LANCZOS)
        bg_img = bg_img.filter(ImageFilter.GaussianBlur(8))
        bg_img = ImageEnhance.Brightness(bg_img).enhance(0.42)
    else:
        bg_img = Image.new("RGB", (W, H), (10, 14, 22))

    canvas = bg_img.convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    val_text = _clean_text_for_font(spec.get("value", "92%")).upper()
    label_text = _clean_text_for_font(spec.get("label", "CONTROL DEL MERCADO GLOBAL")).upper()
    sub_text = _clean_text_for_font(spec.get("sub", "INFORME DE INVESTIGACIÓN")).upper()
    badge_text = _clean_text_for_font(spec.get("badge", "DATO CLAVE")).upper()

    f_bdg = _get_font("Montserrat-Bold.ttf", 28)
    v_size = 195 if len(val_text) <= 6 else (155 if len(val_text) <= 12 else 120)
    f_val = _get_font("BebasNeue.ttf", v_size)
    f_lbl = _get_font("Montserrat-Bold.ttf", 46)
    f_sub = _get_font("Montserrat-SemiBold.ttf", 34)

    # Wrap label
    def _wrap(txt: str, fnt: ImageFont.FreeTypeFont, max_w: int):
        words = txt.split()
        res, cur = [], ""
        for w in words:
            cand = (cur + " " + w).strip()
            bb = draw.textbbox((0, 0), cand, font=fnt)
            if (bb[2] - bb[0]) <= max_w or not cur:
                cur = cand
            else:
                res.append(cur)
                cur = w
        if cur:
            res.append(cur)
        return res

    lbl_lines = _wrap(label_text, f_lbl, 820)[:3]
    sub_lines = _wrap(sub_text, f_sub, 820)[:2] if sub_text else []

    vb = draw.textbbox((0, 0), val_text, font=f_val)
    val_h = vb[3] - vb[1]
    lbl_h = len(lbl_lines) * 60
    sub_h = len(sub_lines) * 46 if sub_lines else 0

    card_w = 940
    card_h = 44 + 54 + 24 + val_h + 48 + lbl_h + (20 + sub_h if sub_lines else 0) + 44
    card_x0 = (W - card_w) // 2
    card_x1 = card_x0 + card_w
    card_cy = H // 2 - 80
    card_y0 = card_cy - card_h // 2
    card_y1 = card_y0 + card_h

    # Sombra
    shd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shd)
    sd.rounded_rectangle([card_x0 - 8, card_y0 - 4, card_x1 + 8, card_y1 + 16], radius=28, fill=(0, 0, 0, 200))
    shd = shd.filter(ImageFilter.GaussianBlur(22))
    canvas = Image.alpha_composite(canvas, shd)
    draw = ImageDraw.Draw(canvas, "RGBA")

    draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=24, fill=(11, 13, 20, 242), outline=(212, 160, 23, 225), width=3)
    draw.rounded_rectangle([card_x0 + 40, card_y0 + 2, card_x1 - 40, card_y0 + 6], radius=2, fill=(255, 215, 0, 245))

    cur_y = card_y0 + 36
    b_str = f"[ {badge_text} ]"
    bb = draw.textbbox((0, 0), b_str, font=f_bdg)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    pill_w, pill_h = bw + 44, bh + 18
    px0 = W // 2 - pill_w // 2
    draw.rounded_rectangle([px0, cur_y, px0 + pill_w, cur_y + pill_h], radius=10, fill=(24, 26, 36, 255), outline=(255, 204, 0, 230), width=2)
    draw.text((W // 2 - bw // 2, cur_y + 8 - bb[1]), b_str, font=f_bdg, fill=(255, 215, 0, 255))
    cur_y += pill_h + 26

    vw = vb[2] - vb[0]
    val_draw_y = cur_y - vb[1]
    for ox, oy in [(-5, -5), (5, 5), (-5, 5), (5, -5), (0, 7), (7, 0)]:
        draw.text((W // 2 - vw // 2 + ox, val_draw_y + oy), val_text, font=f_val, fill=(0, 0, 0, 255))
    draw.text((W // 2 - vw // 2, val_draw_y), val_text, font=f_val, fill=(255, 222, 45, 255))
    cur_y += val_h + 26

    rule_w = 480
    draw.line([(W // 2 - rule_w // 2, cur_y), (W // 2 + rule_w // 2, cur_y)], fill=(212, 160, 23, 230), width=3)
    draw.polygon([(W // 2 - 7, cur_y), (W // 2, cur_y - 7), (W // 2 + 7, cur_y), (W // 2, cur_y + 7)], fill=(255, 222, 45, 255))
    cur_y += 26

    for line in lbl_lines:
        lb = draw.textbbox((0, 0), line, font=f_lbl)
        lw = lb[2] - lb[0]
        ly = cur_y - lb[1]
        for ox, oy in [(-3, -3), (3, 3), (0, 4), (4, 0)]:
            draw.text((W // 2 - lw // 2 + ox, ly + oy), line, font=f_lbl, fill=(0, 0, 0, 255))
        draw.text((W // 2 - lw // 2, ly), line, font=f_lbl, fill=(255, 255, 255, 255))
        cur_y += 60

    if sub_lines:
        cur_y += 8
        for line in sub_lines:
            sb = draw.textbbox((0, 0), line, font=f_sub)
            sw = sb[2] - sb[0]
            sy = cur_y - sb[1]
            for ox, oy in [(-2, -2), (2, 2), (0, 3)]:
                draw.text((W // 2 - sw // 2 + ox, sy + oy), line, font=f_sub, fill=(0, 0, 0, 255))
            draw.text((W // 2 - sw // 2, sy), line, font=f_sub, fill=(255, 215, 0, 255))
            cur_y += 46

    canvas.convert("RGB").save(str(out_png), "PNG")
    return out_png


def render_vertical_closing_cta_overlay(
    out_png: Union[str, Path],
    category: str = "ciencia",
) -> Path:
    """
    Genera el widget interactivo de cierre (últimos 3.4s del Short) en RGBA 1080x1920
    (portado de Monopolio Cero y adaptado dinámicamente a Ciencia, Viajes, Motivación y Tech):
    - Píldora Roja de Suscripción con punto luminoso: [ ● SUSCRÍBETE AHORA ]
    - Tarjeta Glassmorphism Noir & Gold en Zona Segura (Y = 335..775) para no chocar con subtítulos.
    """
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    cat_low = str(category or "ciencia").lower()
    if any(k in cat_low for k in ("viaje", "travel", "hotel", "turismo")):
        sub_pill_txt = "SUSCRÍBETE PARA MÁS DESTINOS 4K"
        kicker_txt = "PRÓXIMO DESTINO · TÚ DECIDES"
        line1_txt = "¿QUÉ OTRO LUGAR"
        line2_txt = "QUIERES QUE EXPLOREMOS?"
        bottom_cta_txt = "COMENTA TU DESTINO SOÑADO ABAJO"
    elif any(k in cat_low for k in ("motiv", "estoic", "disciplina", "poder", "elite", "resil")):
        sub_pill_txt = "SUSCRÍBETE Y FORJA TU MENTE"
        kicker_txt = "DISCIPLINA DIARIA · TÚ DECIDES"
        line1_txt = "¿QUÉ LEY O FILÓSOFO"
        line2_txt = "QUIERES EN EL PRÓXIMO VIDEO?"
        bottom_cta_txt = "DÉJALO EN LOS COMENTARIOS ABAJO"
    elif any(k in cat_low for k in ("tech", "ia", "robot", "futuro", "quantum")):
        sub_pill_txt = "SUSCRÍBETE AL FUTURO & IA"
        kicker_txt = "PRÓXIMO ANÁLISIS · TÚ DECIDES"
        line1_txt = "¿QUÉ TECNOLOGÍA O IA"
        line2_txt = "QUIERES QUE DESTAPEMOS?"
        bottom_cta_txt = "DÉJALO EN LOS COMENTARIOS ABAJO"
    else:
        sub_pill_txt = "SUSCRÍBETE PARA MÁS MISTERIOS"
        kicker_txt = "PRÓXIMA INVESTIGACIÓN · TÚ DECIDES"
        line1_txt = "¿QUÉ OTRO ENIGMA"
        line2_txt = "QUIERES QUE INVESTIGUEMOS?"
        bottom_cta_txt = "DÉJALO EN LOS COMENTARIOS ABAJO"

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dummy = ImageDraw.Draw(overlay)

    f_sub = _get_font("Montserrat-Bold.ttf", 28)
    f_kick = _get_font("Montserrat-Bold.ttf", 23)
    f_head = _get_font("BebasNeue.ttf", 76)
    f_bot = _get_font("Montserrat-Bold.ttf", 26)

    card_w = 940
    card_h = 360
    card_x0 = (W - card_w) // 2
    card_x1 = card_x0 + card_w
    card_y0 = 400
    card_y1 = card_y0 + card_h

    sb = dummy.textbbox((0, 0), sub_pill_txt, font=f_sub)
    sw = sb[2] - sb[0]
    pill_w = sw + 100
    pill_h = 60
    pill_x0 = (W - pill_w) // 2
    pill_y0 = card_y0 - pill_h - 14
    pill_x1 = pill_x0 + pill_w
    pill_y1 = pill_y0 + pill_h

    shd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shd)
    sd.rounded_rectangle([pill_x0 - 4, pill_y0 + 4, pill_x1 + 4, pill_y1 + 10], radius=30, fill=(0, 0, 0, 210))
    sd.rounded_rectangle([card_x0 - 6, card_y0 + 6, card_x1 + 6, card_y1 + 14], radius=26, fill=(0, 0, 0, 225))
    shd = shd.filter(ImageFilter.GaussianBlur(18))
    overlay = Image.alpha_composite(overlay, shd)

    draw = ImageDraw.Draw(overlay, "RGBA")

    # 1. Píldora Roja de Suscripción con punto luminoso
    draw.rounded_rectangle([pill_x0, pill_y0, pill_x1, pill_y1], radius=30, fill=(215, 22, 28, 250), outline=(255, 255, 255, 245), width=3)
    dot_cx = pill_x0 + 36
    dot_cy = pill_y0 + pill_h // 2
    draw.ellipse([dot_cx - 11, dot_cy - 11, dot_cx + 11, dot_cy + 11], fill=(255, 255, 255, 110))
    draw.ellipse([dot_cx - 6, dot_cy - 6, dot_cx + 6, dot_cy + 6], fill=(255, 255, 255, 255))
    draw.text((pill_x0 + 60, pill_y0 + 13 - sb[1]), sub_pill_txt, font=f_sub, fill=(255, 255, 255, 255))

    # 2. Tarjeta Principal Obsidian & Gold
    draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=24, fill=(10, 13, 20, 242), outline=(255, 215, 0, 235), width=3)
    draw.rounded_rectangle([card_x0 + 50, card_y0 + 2, card_x1 - 50, card_y0 + 6], radius=2, fill=(255, 215, 0, 250))

    kb = draw.textbbox((0, 0), kicker_txt, font=f_kick)
    kw = kb[2] - kb[0]
    draw.text(((W - kw) // 2, card_y0 + 24 - kb[1]), kicker_txt, font=f_kick, fill=(255, 215, 0, 255))

    l1b = draw.textbbox((0, 0), line1_txt, font=f_head)
    l1w = l1b[2] - l1b[0]
    y1 = card_y0 + 66 - l1b[1]
    for ox, oy in [(-4, -4), (4, 4), (0, 6), (6, 0)]:
        draw.text(((W - l1w) // 2 + ox, y1 + oy), line1_txt, font=f_head, fill=(0, 0, 0, 255))
    draw.text(((W - l1w) // 2, y1), line1_txt, font=f_head, fill=(255, 255, 255, 255))

    l2b = draw.textbbox((0, 0), line2_txt, font=f_head)
    l2w = l2b[2] - l2b[0]
    y2 = y1 + 80
    for ox, oy in [(-4, -4), (4, 4), (0, 6), (6, 0)]:
        draw.text(((W - l2w) // 2 + ox, y2 + oy), line2_txt, font=f_head, fill=(0, 0, 0, 255))
    draw.text(((W - l2w) // 2, y2), line2_txt, font=f_head, fill=(255, 225, 45, 255))

    bar_w = card_w - 80
    bar_h = 62
    bar_x0 = (W - bar_w) // 2
    bar_y0 = card_y1 - bar_h - 24
    draw.rounded_rectangle([bar_x0, bar_y0, bar_x0 + bar_w, bar_y0 + bar_h], radius=16, fill=(24, 28, 40, 255), outline=(255, 215, 0, 190), width=2)
    bb_bot = draw.textbbox((0, 0), bottom_cta_txt, font=f_bot)
    bw_bot = bb_bot[2] - bb_bot[0]
    draw.text(((W - bw_bot) // 2, bar_y0 + 16 - bb_bot[1]), bottom_cta_txt, font=f_bot, fill=(255, 230, 85, 255))

    overlay.save(str(out_png), "PNG")
    return out_png

