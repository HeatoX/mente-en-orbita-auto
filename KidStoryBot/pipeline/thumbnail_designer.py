"""
Módulo de Diseño y Optimización de Miniaturas de Alto CTR (Click-Through Rate).

Genera portadas llamativas para YouTube y Shorts utilizando Pillow:
- Títulos en tipografía gruesa estilo caricatura con efecto 3D y reborde grueso.
- Filtro de viñeta y resplandor para maximizar la legibilidad.
- Efecto de pegatina (sticker) para destacar en el feed de recomendaciones.
"""

import os
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

class ThumbnailDesigner:
    """Generador de miniaturas profesionales optimizadas para clics infantiles en YouTube."""

    def __init__(self):
        # Localizar fuentes disponibles en Windows
        self.font_path = self._find_best_font()

    def _find_best_font(self) -> Optional[str]:
        """Busca fuentes gruesas y de alto impacto primero en assets/fonts/ y luego en el sistema."""
        # 1. Priorizar fuentes descargadas en assets/fonts/
        fonts_dir = getattr(config, "FONTS_DIR", None)
        if fonts_dir and Path(fonts_dir).is_dir():
            for ext in ("*.ttf", "*.otf"):
                for font_file in Path(fonts_dir).glob(ext):
                    if font_file.is_file():
                        return str(font_file.resolve())

        # 2. Fuentes de Windows de alto CTR para portadas documentales
        candidate_fonts = [
            r"C:\Windows\Fonts\impact.ttf",    # Impact (Ultra bold - estándar documental de YouTube)
            r"C:\Windows\Fonts\arialbd.ttf",   # Arial Bold
            r"C:\Windows\Fonts\trebucbd.ttf",  # Trebuchet Bold
            r"C:\Windows\Fonts\segoeuib.ttf",  # Segoe UI Bold
            r"C:\Windows\Fonts\comicbd.ttf",   # Fallback
        ]
        for p in candidate_fonts:
            if os.path.isfile(p):
                return p

        # 3. Fallback para entornos Linux / contenedor
        linux_fonts = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        for lp in linux_fonts:
            if os.path.isfile(lp):
                return lp

        return None

    def _get_font(self, size: int) -> ImageFont.ImageFont:
        if self.font_path:
            try:
                return ImageFont.truetype(self.font_path, size)
            except Exception:
                pass
        return ImageFont.load_default()

    def create_high_ctr_thumbnail(
        self,
        base_image_path: str,
        title: str,
        output_path: str,
        is_short: bool = False,
    ) -> str:
        """
        Crea una miniatura de alto impacto visual con texto 3D y sticker.
        """
        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if not os.path.isfile(base_image_path):
            raise FileNotFoundError(f"Imagen base no encontrada: {base_image_path}")

        # Dimensiones de destino
        target_w = config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH
        target_h = config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT

        with Image.open(base_image_path) as img:
            img = img.convert("RGBA")
            # Redimensionar y recortar al centro
            img = self._crop_and_resize(img, target_w, target_h)

            # Capa de viñeta / resplandor suave superior e inferior para contraste
            overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            draw_ov = ImageDraw.Draw(overlay)

            # Gradiente de contraste en la zona del título
            if is_short:
                # En shorts el título suele ir arriba o en tercio medio-alto
                header_box_h = int(target_h * 0.28)
                for y in range(header_box_h):
                    alpha = int(140 * (1.0 - (y / header_box_h) ** 1.5))
                    draw_ov.line([(0, y), (target_w, y)], fill=(0, 0, 0, alpha))
            else:
                # En 16:9 el título va abajo o arriba con sombra
                footer_box_h = int(target_h * 0.35)
                start_y = target_h - footer_box_h
                for y in range(start_y, target_h):
                    alpha = int(150 * ((y - start_y) / footer_box_h) ** 1.5)
                    draw_ov.line([(0, y), (target_w, y)], fill=(0, 0, 0, alpha))

            img = Image.alpha_composite(img, overlay)

            # Renderizar texto 3D llamativo
            self._render_3d_title(img, title, is_short, target_w, target_h)

            # Convertir a RGB y guardar
            final_img = img.convert("RGB")
            final_img.save(out_file, "PNG")
            print(f"[OK] Miniatura de Alto CTR generada (Variante A): {out_file.name}")
            return str(out_file)

    def create_variant_b_thumbnail(
        self,
        base_image_path: str,
        title: str,
        output_path: str,
        is_short: bool = False,
    ) -> str:
        """
        Crea la Variante B de la miniatura para pruebas A/B en YouTube Studio (Test & Compare).
        Estilo: Contraste dramático con resplandor cian/rojo y gancho de misterio ('¿...?').
        """
        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if not os.path.isfile(base_image_path):
            raise FileNotFoundError(f"Imagen base no encontrada: {base_image_path}")

        target_w = config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH
        target_h = config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT

        with Image.open(base_image_path) as img:
            img = img.convert("RGBA")
            img = self._crop_and_resize(img, target_w, target_h)

            # Viñeta más oscura e inquietante para la variante B
            overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            draw_ov = ImageDraw.Draw(overlay)

            # Gradiente de misterio
            if is_short:
                header_box_h = int(target_h * 0.32)
                for y in range(header_box_h):
                    alpha = int(180 * (1.0 - (y / header_box_h) ** 1.3))
                    draw_ov.line([(0, y), (target_w, y)], fill=(5, 10, 20, alpha))
            else:
                footer_box_h = int(target_h * 0.40)
                start_y = target_h - footer_box_h
                for y in range(start_y, target_h):
                    alpha = int(190 * ((y - start_y) / footer_box_h) ** 1.3)
                    draw_ov.line([(0, y), (target_w, y)], fill=(5, 10, 20, alpha))

            img = Image.alpha_composite(img, overlay)

            # Formatear título como pregunta provocativa para la Variante B
            words = title.strip().split()
            hook_words = words[:5]
            hook_text = " ".join(hook_words)
            if not hook_text.startswith("¿"):
                hook_title = f"¿{hook_text.upper()}?"
            else:
                hook_title = hook_text.upper()

            self._render_3d_title(img, hook_title, is_short, target_w, target_h)

            final_img = img.convert("RGB")
            final_img.save(out_file, "PNG")
            print(f"[OK] Miniatura A/B generada (Variante B - Test & Compare): {out_file.name}")
            return str(out_file)

    def _crop_and_resize(self, img: Image.Image, tw: int, th: int) -> Image.Image:
        iw, ih = img.size
        scale = max(tw / iw, th / ih)
        nw, nh = int(iw * scale), int(ih * scale)
        img_resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - tw) // 2
        top = (nh - th) // 2
        return img_resized.crop((left, top, left + tw, top + th))

    def _render_3d_title(
        self,
        canvas: Image.Image,
        title: str,
        is_short: bool,
        w: int,
        h: int,
    ) -> None:
        draw = ImageDraw.Draw(canvas)

        # Preparar texto corto y contundente (máx 5-6 palabras clave)
        words = title.strip().split()
        if len(words) > 6:
            words = words[:6]
        short_title = " ".join(words).upper()

        # Dividir en 2 líneas si es largo
        lines = []
        if len(words) > 3:
            mid = len(words) // 2
            lines.append(" ".join(words[:mid]).upper())
            lines.append(" ".join(words[mid:]).upper())
        else:
            lines.append(short_title)

        # Ajuste adaptativo inteligente de tamaño de fuente (Auto-Fit anti-desborde)
        base_size = int(h * 0.082) if not is_short else int(w * 0.095)
        max_allowed_w = int(w * 0.88)
        font_size = base_size
        while font_size > 26:
            test_font = self._get_font(font_size)
            fits = True
            for l in lines:
                bb = test_font.getbbox(l)
                if (bb[2] - bb[0]) > max_allowed_w:
                    fits = False
                    break
            if fits:
                break
            font_size -= 4

        font = self._get_font(font_size)

        # Medir dimensiones finales
        line_heights = []
        line_widths = []
        for line in lines:
            bbox = font.getbbox(line)
            line_widths.append(bbox[2] - bbox[0])
            line_heights.append(bbox[3] - bbox[1])

        total_text_h = sum(line_heights) + (len(lines) - 1) * 14

        # Posición Y calculada
        if is_short:
            start_y = int(h * 0.09)  # Tercio superior en Shorts
        else:
            start_y = int(h * 0.70)  # Tercio inferior en 16:9

        # Renderizar cada línea con tipografía cinematográfica de alto CTR
        # Línea 1: Blanco puro radiante | Línea 2: Amarillo oro neón o rojo fuego
        current_y = start_y
        for idx, line in enumerate(lines):
            lw = line_widths[idx]
            lh = line_heights[idx]
            cx = (w - lw) // 2
            cy = current_y

            # 1. Sombra 3D profunda multicapa
            for s in range(1, 8):
                draw.text((cx + s, cy + s), line, font=font, fill=(0, 0, 0, 220))

            # 2. Color de resalte: Línea 1 en blanco nítido, Línea 2 en oro radiante
            text_color = (255, 255, 255) if idx == 0 and len(lines) > 1 else (255, 225, 40)

            # 3. Reborde oscuro (Outline) para legibilidad total contra cualquier fondo
            stroke_width = max(4, int(font_size * 0.12))
            draw.text(
                (cx, cy),
                line,
                font=font,
                fill=text_color,
                stroke_width=stroke_width,
                stroke_fill=(12, 16, 24),
            )

            current_y += lh + 14

        # 4. Badge / Distintivo documental en la esquina superior
        self._render_mystery_badge(canvas, is_short, w, h)

    def _render_mystery_badge(self, canvas: Image.Image, is_short: bool, w: int, h: int) -> None:
        """Renderiza un badge de autoridad documental ('DOCUMENTAL' / 'ENIGMA') en la esquina."""
        draw = ImageDraw.Draw(canvas)
        badge_text = "[ ENIGMA REAL ]" if not is_short else "[ CASO REAL ]"
        badge_font = self._get_font(int(h * 0.035 if not is_short else w * 0.045))

        bb = badge_font.getbbox(badge_text)
        bw = bb[2] - bb[0]
        bh = bb[3] - bb[1]

        pad_x, pad_y = 16, 8
        bx1 = int(w * 0.05)
        by1 = int(h * 0.05) if not is_short else int(h * 0.03)
        bx2 = bx1 + bw + (pad_x * 2)
        by2 = by1 + bh + (pad_y * 2)

        # Fondo oscuro semitransparente con borde sutil
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=10, fill=(10, 15, 25), outline=(220, 38, 38), width=2)
        draw.text((bx1 + pad_x, by1 + pad_y - 2), badge_text, font=badge_font, fill=(255, 255, 255))

    def create_outro_image(self, output_path: str, is_short: bool = False) -> str:
        """
        Genera una tarjeta visual de cierre (Outro) llamativa para invitar a la suscripción.
        """
        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        w = config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH
        h = config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT

        # Fondo con degradado azul marino cinematográfico de alto contraste
        img = Image.new("RGB", (w, h), (15, 23, 42))
        draw = ImageDraw.Draw(img)

        # Gradiente suave azul medianoche profundo
        for y in range(h):
            r = int(12 + (25 - 12) * (y / h))
            g = int(18 + (38 - 18) * (y / h))
            b = int(35 + (65 - 35) * (y / h))
            draw.line([(0, y), (w, y)], fill=(r, g, b))

        # Partículas de luz sutiles
        import random
        rnd = random.Random(42)
        for _ in range(50):
            sx = rnd.randint(30, w - 30)
            sy = rnd.randint(30, h - 30)
            sr = rnd.randint(2, 5)
            alpha_col = rnd.choice([(255, 215, 0), (255, 255, 255), (147, 197, 253)])
            draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=alpha_col)

        # Textos según idioma
        is_en = getattr(config, "LANGUAGE", "es") == "en"
        t_pre = "¿QUIERES DESCUBRIR MÁS SECRETOS?" if not is_en else "WANT TO UNCOVER MORE SECRETS?"
        t_main = "¡SUSCRÍBETE!" if not is_en else "SUBSCRIBE!"
        t_sub = "¡Activa la campanita para no perderte ningún misterio!" if not is_en else "Ring the bell to uncover every mystery!"

        f_pre = self._get_font(int(h * 0.048 if not is_short else w * 0.058))
        f_main = self._get_font(int(h * 0.090 if not is_short else w * 0.11))
        f_sub = self._get_font(int(h * 0.038 if not is_short else w * 0.046))

        center_y = int(h * 0.48) if is_short else int(h * 0.46)

        # Texto 1: Pregunta superior con reborde oscuro para legibilidad total
        bb1 = f_pre.getbbox(t_pre)
        w1 = bb1[2] - bb1[0]
        tx1 = (w - w1) // 2
        ty1 = center_y - int(h * 0.15)
        draw.text((tx1, ty1), t_pre, font=f_pre, fill=(255, 255, 255), stroke_width=3, stroke_fill=(5, 10, 20))

        # Botón / Cartel de Suscripción rojo YouTube vibrante
        bb2 = f_main.getbbox(t_main)
        w2 = bb2[2] - bb2[0]
        h2 = bb2[3] - bb2[1]
        pad_x, pad_y = 45, 22
        bx1 = (w - w2) // 2 - pad_x
        by1 = center_y - pad_y
        bx2 = (w + w2) // 2 + pad_x
        by2 = center_y + h2 + pad_y

        # Sombra del botón
        draw.rounded_rectangle([bx1 + 6, by1 + 6, bx2 + 6, by2 + 6], radius=28, fill=(5, 8, 15))
        # Botón rojo YouTube con borde blanco nítido
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=28, fill=(255, 0, 0), outline=(255, 255, 255), width=5)
        draw.text(((w - w2) // 2, center_y), t_main, font=f_main, fill=(255, 255, 255), stroke_width=2, stroke_fill=(180, 0, 0))

        # Texto 3: Subtítulo inferior en amarillo oro brillante
        bb3 = f_sub.getbbox(t_sub)
        w3 = bb3[2] - bb3[0]
        tx3 = (w - w3) // 2
        ty3 = by2 + int(h * 0.06)
        draw.text((tx3, ty3), t_sub, font=f_sub, fill=(255, 225, 50), stroke_width=2, stroke_fill=(10, 15, 25))

        img.save(out_file, "PNG", quality=95)
        return str(out_file)

    def create_titan_motivation_thumbnail(
        self,
        base_image_path: str,
        headline_1: str,
        headline_2: str,
        footer_text: str,
        output_path: str,
        badge_text: str = "MENTALIDAD MILITAR",
        badge_color: Tuple[int, int, int] = (200, 20, 20),
        headline_1_color: Tuple[int, int, int] = (255, 255, 255),
        headline_2_color: Tuple[int, int, int] = (255, 215, 0),
        is_short: bool = True,
    ) -> str:
        """
        Crea una miniatura de alto impacto estilo Titán / Disciplina Militar (Bebas Neue, sombras 3D, badges).
        Diseñada específicamente para Shorts de alta retención y máximo CTR.
        """
        out_file = Path(output_path).resolve()
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if not os.path.isfile(base_image_path):
            raise FileNotFoundError(f"Imagen base no encontrada: {base_image_path}")

        target_w = config.SHORTS_WIDTH if is_short else config.VIDEO_WIDTH
        target_h = config.SHORTS_HEIGHT if is_short else config.VIDEO_HEIGHT

        fonts_dir = getattr(config, "FONTS_DIR", Path(__file__).resolve().parent.parent / "assets" / "fonts")
        font_bebas_path = Path(fonts_dir) / "BebasNeue.ttf"
        font_montserrat_path = Path(fonts_dir) / "Montserrat-Bold.ttf"

        with Image.open(base_image_path) as img:
            img = img.convert("RGBA")
            img = self._crop_and_resize(img, target_w, target_h)

            # 1. Realce de contraste cinematográfico
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.25)

            # 2. Gradientes de viñeta superior e inferior
            gradient = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            draw_grad = ImageDraw.Draw(gradient)
            for y in range(int(target_h * 0.32)):
                alpha = int(200 * (1.0 - (y / (target_h * 0.32)) ** 1.4))
                draw_grad.line([(0, y), (target_w, y)], fill=(0, 0, 0, alpha))
            bot_start = int(target_h * 0.65)
            for y in range(bot_start, target_h):
                progress = (y - bot_start) / (target_h - bot_start)
                alpha = int(210 * (progress ** 1.3))
                draw_grad.line([(0, y), (target_w, y)], fill=(0, 0, 0, alpha))

            img = Image.alpha_composite(img, gradient)
            draw = ImageDraw.Draw(img)

            # 3. Tipografías
            try:
                font_badge = ImageFont.truetype(str(font_montserrat_path), int(target_w * 0.033))
                font_main = ImageFont.truetype(str(font_bebas_path), int(target_w * 0.13))
                font_sub = ImageFont.truetype(str(font_bebas_path), int(target_w * 0.11))
                font_bottom = ImageFont.truetype(str(font_montserrat_path), int(target_w * 0.038))
            except Exception:
                font_badge = self._get_font(int(target_w * 0.033))
                font_main = self._get_font(int(target_w * 0.13))
                font_sub = self._get_font(int(target_w * 0.11))
                font_bottom = self._get_font(int(target_w * 0.038))

            # 4. Badge superior
            if badge_text:
                bbox_b = font_badge.getbbox(badge_text)
                bw = bbox_b[2] - bbox_b[0]
                bh = bbox_b[3] - bbox_b[1]
                pad_x, pad_y = 28, 14
                by = int(target_h * 0.075)
                box = [target_w // 2 - bw // 2 - pad_x, by, target_w // 2 + bw // 2 + pad_x, by + bh + pad_y * 2]
                draw.rounded_rectangle(box, radius=12, fill=badge_color, outline=(255, 255, 255, 180), width=3)
                draw.text((target_w // 2 - bw // 2, by + pad_y - bbox_b[1]), badge_text, font=font_badge, fill=(255, 255, 255))

            def _draw_stroke_text(txt, font, pos, fill, stroke_w=12, shadow_off=(6, 8)):
                x, y = pos
                sx, sy = shadow_off
                for dx in range(-stroke_w + sx, stroke_w + sx + 1):
                    for dy in range(-stroke_w + sy, stroke_w + sy + 1):
                        draw.text((x + dx, y + dy), txt, font=font, fill=(0, 0, 0, 220))
                for dx in range(-stroke_w, stroke_w + 1):
                    for dy in range(-stroke_w, stroke_w + 1):
                        if dx * dx + dy * dy <= stroke_w * stroke_w:
                            draw.text((x + dx, y + dy), txt, font=font, fill=(10, 10, 10))
                draw.text((x, y), txt, font=font, fill=fill)

            # 5. Titular Línea 1
            bb1 = font_main.getbbox(headline_1)
            w1 = bb1[2] - bb1[0]
            _draw_stroke_text(headline_1, font_main, ((target_w - w1) // 2, int(target_h * 0.12)), fill=headline_1_color, stroke_w=12)

            # 6. Titular Línea 2
            bb2 = font_sub.getbbox(headline_2)
            w2 = bb2[2] - bb2[0]
            _draw_stroke_text(headline_2, font_sub, ((target_w - w2) // 2, int(target_h * 0.195)), fill=headline_2_color, stroke_w=10)

            # 7. Frase inferior de anclaje
            if footer_text:
                bb3 = font_bottom.getbbox(footer_text)
                w3 = bb3[2] - bb3[0]
                _draw_stroke_text(footer_text, font_bottom, ((target_w - w3) // 2, int(target_h * 0.895)), fill=(240, 240, 240), stroke_w=6)

            final_img = img.convert("RGB")
            final_img.save(out_file, "PNG", quality=95)
            print(f"[OK] Miniatura Titán de Alto CTR generada: {out_file.name}")
            return str(out_file)
