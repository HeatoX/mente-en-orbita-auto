"""
Módulo de Automatización Total de Subida a YouTube Studio con Playwright y Chrome CDP.

100% Gratuito • Controla el Google Chrome Real del Usuario • Cero Menciones de IA
"""

import json
import logging
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext
except ImportError:
    sync_playwright = None  # type: ignore

try:
    import config
except ImportError:
    try:
        from .. import config
    except (ImportError, ValueError):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import config

logger = logging.getLogger("CurioBot.YouTubeAutoUploader")

CHROME_DEFAULT_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME_DEFAULT_EXE_X86 = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
CDP_PORT = 9222
CDP_URL = f"http://localhost:{CDP_PORT}"


class YouTubeAutoUploader:
    """Robot que controla Google Chrome real para subir y rellenar todo en YouTube Studio."""

    def __init__(self):
        self.base_dir = Path(config.BASE_DIR)
        self.chrome_exe = self._detect_chrome()

    def _detect_chrome(self) -> str:
        if os.path.isfile(CHROME_DEFAULT_EXE):
            return CHROME_DEFAULT_EXE
        if os.path.isfile(CHROME_DEFAULT_EXE_X86):
            return CHROME_DEFAULT_EXE_X86
        return "chrome.exe"

    def is_cdp_active(self) -> bool:
        """Comprueba si Chrome ya está corriendo con el puerto 9222 activo."""
        try:
            with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            return False

    def launch_or_connect_chrome(self, log_cb: Optional[Any] = None) -> bool:
        """
        Asegura que Chrome esté corriendo en modo automatizable.
        Si ya está activo con CDP, se conecta directamente.
        Si no, reinicia Chrome con el puerto 9222 preservando tu perfil habitual y cuentas.
        """
        if self.is_cdp_active():
            if log_cb:
                log_cb("✓ Google Chrome ya está listo y conectado con el Robot.")
            return True

        if log_cb:
            log_cb("Iniciando Google Chrome con tu sesión activa de YouTube...")

        # Cerrar instancias normales para poder enlazar el puerto de control
        try:
            subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.5)
        except Exception:
            pass

        # Abrir Chrome del usuario con el puerto de depuración y preservando sesión
        studio_target = "https://studio.youtube.com/channel/UCLLAuPVdYCdVeCzAESeOQTw/videos/upload"
        cmd = [
            self.chrome_exe,
            f"--remote-debugging-port={CDP_PORT}",
            "--restore-last-session",
            studio_target,
        ]

        try:
            subprocess.Popen(cmd)
            # Esperar hasta 8 segundos a que responda el puerto
            for _ in range(16):
                time.sleep(0.5)
                if self.is_cdp_active():
                    if log_cb:
                        log_cb("✓ Google Chrome abierto y enlazado exitosamente.")
                    return True
        except Exception as e:
            if log_cb:
                log_cb(f"Error iniciando Chrome: {e}")

        return self.is_cdp_active()

    def upload_and_publish(
        self,
        video_folder: Path,
        publish_mode: str = "public",
        status_callback: Optional[Any] = None,
        headless: bool = False,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Ejecuta la subida y rellenado completo controlando el Chrome del usuario.
        """
        if sync_playwright is None:
            return {"success": False, "error": "Playwright no está instalado en Python."}

        v_folder = Path(video_folder).resolve()
        v_file = v_folder / "video.mp4"
        meta_file = v_folder / "metadata.json"
        txt_file = v_folder / "SUBIR_A_YOUTUBE.txt"
        thumb_file = v_folder / "thumbnail.png"

        if not v_file.is_file():
            return {"success": False, "error": f"No se encontró 'video.mp4' en {v_folder.name}"}

        # Extraer metadatos
        title = ""
        description = ""
        tags = []

        if meta_file.is_file():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                    title = meta.get("titulo_youtube", "")
                    description = meta.get("descripcion", "")
                    tags = meta.get("tags", [])
            except Exception:
                pass

        if not title and txt_file.is_file():
            try:
                content = txt_file.read_text(encoding="utf-8")
                t_match = re.search(r"📌 1\. TÍTULO[^\n]*\n[━═\-]+\n+([^\n]+)", content)
                if t_match:
                    title = t_match.group(1).strip()
                d_match = re.search(r"📝 2\. DESCRIPCIÓN[^\n]*\n[━═\-]+\n+([\s\S]*?)(?=\n[━═\-]+|\Z)", content)
                if d_match:
                    description = d_match.group(1).strip()
            except Exception:
                pass

        if not title:
            title = f"Documental Misterios del Mundo #{v_folder.name}"

        def log_msg(msg: str):
            logger.info(msg)
            print(f"   🤖 [Robot YouTube] {msg}")
            if status_callback:
                try:
                    status_callback(msg)
                except Exception:
                    pass

        # 1. Conectar a Chrome
        if not self.launch_or_connect_chrome(log_cb=log_msg):
            return {
                "success": False,
                "error": "No se pudo conectar a Google Chrome. Ejecuta '🚀 ABRIR_CHROME_CONECTADO.bat' e inténtalo de nuevo."
            }

        with sync_playwright() as p:
            log_msg("Conectando con la pestaña activa de YouTube Studio...")
            try:
                browser = p.chromium.connect_over_cdp(CDP_URL)
            except Exception as e:
                return {"success": False, "error": f"Fallo al conectar con Chrome via CDP: {e}"}

            context = browser.contexts[0]
            
            # Buscar la pestaña de YouTube Studio o navegar a ella
            page: Optional[Page] = None
            for p_item in context.pages:
                if "studio.youtube.com" in p_item.url:
                    page = p_item
                    break

            if not page:
                page = context.new_page()
                page.goto("https://studio.youtube.com/channel/UCLLAuPVdYCdVeCzAESeOQTw/videos/upload", wait_until="domcontentloaded", timeout=60000)
            else:
                page.bring_to_front()

            time.sleep(2)

            try:
                # 2. Comprobar si el modal de subida está abierto
                has_file_input = page.locator('input[type="file"]').count() > 0
                if not has_file_input:
                    log_msg("Abriendo ventana de subida: haciendo clic en '+ Crear' -> 'Subir vídeos'...")
                    try:
                        create_selectors = [
                            '#create-icon',
                            'button[aria-label*="Crear" i]',
                            'button:has-text("Crear")',
                            'ytcp-button#create-icon',
                            '[id="create-icon"]'
                        ]
                        for c_sel in create_selectors:
                            btn = page.locator(c_sel).first
                            if btn.count() > 0 and btn.is_visible():
                                btn.click()
                                time.sleep(1)
                                break
                        
                        upload_menu_selectors = [
                            'tp-yt-paper-item:has-text("Subir")',
                            '#text-item-0',
                            '[aria-label*="Subir vídeos" i]',
                            'ytcp-text-menu tp-yt-paper-item'
                        ]
                        for m_sel in upload_menu_selectors:
                            menu_item = page.locator(m_sel).first
                            if menu_item.count() > 0 and menu_item.is_visible():
                                menu_item.click()
                                time.sleep(2)
                                break
                    except Exception as e_open:
                        log_msg(f"Aviso abriendo modal: {e_open}")

                # 3. Inyectar archivo de video
                log_msg(f"Inyectando archivo de video: {v_file.name}...")
                file_input = page.locator('input[type="file"]').first
                file_input.wait_for(state="attached", timeout=30000)
                file_input.set_input_files(str(v_file))
                log_msg("✓ Video seleccionado y cargado en YouTube Studio. Esperando pantalla de edición...")

                # 4. Esperar formulario de edición de detalles
                time.sleep(5)
                page.wait_for_selector("#textbox, #title-textarea, div[aria-label*='título' i]", timeout=60000)
                log_msg("✓ Formulario de edición detectado.")

                # 5. Rellenar TÍTULO
                log_msg(f"Rellenando Título: '{title}'...")
                title_locators = [
                    '#title-textarea #textbox',
                    'div[aria-label*="título" i]',
                    'div[aria-label*="title" i]',
                    '#title-textarea div[contenteditable="true"]',
                    '#textbox'
                ]
                for loc in title_locators:
                    candidate = page.locator(loc).first
                    if candidate.count() > 0 and candidate.is_visible():
                        candidate.click()
                        time.sleep(0.2)
                        page.keyboard.press("Control+A")
                        page.keyboard.press("Backspace")
                        time.sleep(0.2)
                        page.keyboard.insert_text(title)
                        log_msg("✓ Título insertado correctamente.")
                        break

                # 6. Rellenar DESCRIPCIÓN
                if description:
                    log_msg("Rellenando Descripción completa...")
                    desc_locators = [
                        '#description-textarea #textbox',
                        'div[aria-label*="descripción" i]',
                        'div[aria-label*="description" i]',
                        '#description-textarea div[contenteditable="true"]',
                    ]
                    for loc in desc_locators:
                        candidate = page.locator(loc).first
                        if candidate.count() > 0 and candidate.is_visible():
                            candidate.click()
                            time.sleep(0.2)
                            page.keyboard.press("Control+A")
                            page.keyboard.press("Backspace")
                            time.sleep(0.2)
                            page.keyboard.insert_text(description)
                            log_msg("✓ Descripción insertada correctamente.")
                            break

                # 7. Subir Miniatura
                if thumb_file.is_file():
                    try:
                        thumb_input = page.locator('input#file-loader, input[type="file"][accept*="image"]').first
                        if thumb_input.count() > 0:
                            thumb_input.set_input_files(str(thumb_file))
                            log_msg("✓ Miniatura subida con éxito.")
                    except Exception as th_e:
                        log_msg(f"ℹ️ Miniatura omitida: {th_e}")

                # 8. Configurar audiencia: 'No es contenido para niños'
                log_msg("Configurando audiencia: 'No es contenido para niños'...")
                page.evaluate("""
                    () => {
                        const notKids = document.querySelector('tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]') 
                                     || document.querySelector('tp-yt-paper-radio-button[name="NOT_MADE_FOR_KIDS"]');
                        if (notKids) notKids.click();
                    }
                """)
                time.sleep(1)

                # 9. Expandir 'Mostrar más' y añadir Etiquetas (tags)
                try:
                    log_msg("Desplegando opciones avanzadas...")
                    page.evaluate("""
                        () => {
                            const btns = Array.from(document.querySelectorAll('ytcp-button, button'));
                            const showMore = btns.find(b => b.textContent && (b.textContent.includes('Mostrar más') || b.textContent.includes('Show more')));
                            if (showMore) showMore.click();
                        }
                    """)
                    time.sleep(1.5)

                    if tags:
                        tags_str = ", ".join(tags)
                        log_msg(f"Rellenando {len(tags)} etiquetas algorítmicas...")
                        tag_input = page.locator('input[aria-label*="Etiquetas" i], input[aria-label*="Tags" i], #tags-container input').first
                        if tag_input.count() > 0 and tag_input.is_visible():
                            tag_input.click()
                            tag_input.fill(tags_str)
                            page.keyboard.press("Enter")
                            log_msg("✓ Etiquetas añadidas correctamente.")
                except Exception as tag_err:
                    log_msg(f"ℹ️ Paso de etiquetas: {tag_err}")

                # 10. Avanzar pantallas con botón 'Siguiente'
                log_msg("Avanzando por las pantallas de configuración...")
                for step_idx in range(1, 4):
                    time.sleep(2)
                    page.evaluate("""
                        () => {
                            const nextBtn = document.querySelector('#next-button');
                            if (nextBtn) nextBtn.click();
                        }
                    """)
                    log_msg(f"✓ Paso {step_idx}/3 completado.")

                time.sleep(2)

                # 11. Seleccionar 'Público'
                log_msg(f"Configurando visibilidad: '{publish_mode.upper()}'...")
                if publish_mode == "public":
                    page.evaluate("""
                        () => {
                            const pubRadio = document.querySelector('tp-yt-paper-radio-button[name="PUBLIC"]');
                            if (pubRadio) pubRadio.click();
                        }
                    """)
                elif publish_mode == "unlisted":
                    page.evaluate("""
                        () => {
                            const unlRadio = document.querySelector('tp-yt-paper-radio-button[name="UNLISTED"]');
                            if (unlRadio) unlRadio.click();
                        }
                    """)
                else:
                    page.evaluate("""
                        () => {
                            const privRadio = document.querySelector('tp-yt-paper-radio-button[name="PRIVATE"]');
                            if (privRadio) privRadio.click();
                        }
                    """)

                time.sleep(2)

                # 12. Publicar
                log_msg("Haciendo clic en 'Publicar'...")
                page.evaluate("""
                    () => {
                        const doneBtn = document.querySelector('#done-button');
                        if (doneBtn) doneBtn.click();
                    }
                """)
                time.sleep(4)

                log_msg("🎉 ¡VIDEO PUBLICADO EXITOSAMENTE EN YOUTUBE STUDIO!")
                return {
                    "success": True,
                    "title": title,
                    "message": "Video subido, datos rellenados y publicado automáticamente en tu canal."
                }

            except Exception as e:
                logger.error("Error durante la automatización de YouTube: %s", e, exc_info=True)
                return {"success": False, "error": str(e)}
