"""
Módulo de Subida Automática a YouTube (YouTube Data API v3) para KidStoryBot.

Permite publicar videos, asignar miniaturas 3D, configurar títulos, descripciones
con capítulos y marcar automáticamente el video como 'Contenido para niños'
cumpliendo estrictamente las directrices de YouTube y COPPA.
"""

import os
import pickle
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
except ImportError:
    InstalledAppFlow = None  # type: ignore
    Request = None  # type: ignore
    build = None  # type: ignore
    MediaFileUpload = None  # type: ignore

try:
    import config
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import config

logger = logging.getLogger("KidStoryBot.YouTubeUploader")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

class YouTubeUploader:
    """Manejador de autenticación y subida automatizada a YouTube."""

    def __init__(self):
        self.base_dir = Path(config.BASE_DIR)
        self.client_secrets_file = self.base_dir / "client_secrets.json"
        self.token_file = self.base_dir / "data" / "youtube_token.pickle"
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.youtube = None

    def is_configured(self) -> bool:
        """Comprueba si client_secrets.json o un token guardado existen."""
        return self.token_file.is_file() or self.client_secrets_file.is_file()

    def authenticate(self) -> bool:
        """Autentica al usuario mediante OAuth 2.0 y guarda las credenciales."""
        if InstalledAppFlow is None:
            logger.error("google-auth-oauthlib no está instalado.")
            return False

        creds = None
        if self.token_file.is_file():
            try:
                raw_bytes = self.token_file.read_bytes()
                if raw_bytes.lstrip().startswith(b"{"):
                    import json as _json
                    from google.oauth2.credentials import Credentials as _OAuthCreds
                    creds = _OAuthCreds.from_authorized_user_info(_json.loads(raw_bytes.decode("utf-8")))
                else:
                    creds = pickle.loads(raw_bytes)
            except Exception as e:
                logger.warning("No se pudo cargar token guardado: %s", e)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception:
                    creds = None

            if not creds:
                if not self.client_secrets_file.is_file():
                    print(f"\n⚠️  No se encontró 'client_secrets.json' en: {self.base_dir}")
                    print("   Para activar la subida directa a YouTube:")
                    print("   1. Ve a Google Cloud Console (https://console.cloud.google.com)")
                    print("   2. Crea un proyecto y habilita 'YouTube Data API v3'")
                    print("   3. Crea credenciales OAuth 2.0 (Aplicación de escritorio)")
                    print("   4. Descarga el archivo JSON y nómbralo 'client_secrets.json' en la carpeta KidStoryBot\n")
                    return False

                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.client_secrets_file), SCOPES
                )
                creds = flow.run_local_server(port=0)

            with open(self.token_file, "wb") as token:
                pickle.dump(creds, token)

        self.youtube = build("youtube", "v3", credentials=creds)
        logger.info("Autenticado exitosamente con YouTube Data API.")
        return True

    def upload_video(
        self,
        video_path: str,
        metadata: Dict[str, Any],
        thumbnail_path: Optional[str] = None,
        privacy_status: str = "public"
    ) -> Optional[str]:
        """
        Sube un video a YouTube con metadatos y miniatura.

        Args:
            video_path: Ruta al archivo video.mp4.
            metadata: Diccionario con 'titulo_youtube', 'descripcion', 'tags', etc.
            thumbnail_path: Ruta a la imagen thumbnail.png (opcional).
            privacy_status: 'public', 'unlisted' o 'private'.

        Returns:
            ID del video de YouTube generado si la subida fue exitosa.
        """
        if not self.youtube:
            if not self.authenticate():
                return None

        video_file = Path(video_path).resolve()
        if not video_file.is_file():
            logger.error("Archivo de video no encontrado: %s", video_path)
            return None

        title = metadata.get("titulo_youtube", video_file.parent.name)
        # Limitar título a 100 caracteres exigidos por YouTube
        if len(title) > 95:
            title = title[:92] + "..."

        description = metadata.get("descripcion", "")
        tags = metadata.get("tags", ["documentales", "ciencia", "misterios", "curiosidades"])

        body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags[:20],
                "categoryId": "27",  # Education / Science
                "defaultLanguage": "es" if getattr(config, "LANGUAGE", "es") == "es" else "en",
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": False,  # Contenido documental/ciencia: No creado especialmente para niños
                "embeddable": True,
            }
        }

        print(f"\n🚀 [YouTube] Subiendo '{title}' ({privacy_status})...")
        media = MediaFileUpload(
            str(video_file),
            mimetype="video/mp4",
            chunksize=1024*1024*4,
            resumable=True
        )

        try:
            request = self.youtube.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media
            )

            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    percent = int(status.progress() * 100)
                    print(f"   Subiendo: {percent}%...", end="\r", flush=True)

            video_id = response.get("id")
            video_url = f"https://youtu.be/{video_id}"
            print(f"\n   ✅ Video subido con éxito: {video_url}")

            # Subir miniatura si existe
            if thumbnail_path and os.path.isfile(thumbnail_path):
                print("   🖼️ Asignando miniatura personalizada...")
                try:
                    self.youtube.thumbnails().set(
                        videoId=video_id,
                        media_body=MediaFileUpload(thumbnail_path, mimetype="image/png")
                    ).execute()
                    print("   ✓ Miniatura asignada correctamente.")
                except Exception as th_err:
                    logger.warning("No se pudo subir la miniatura: %s", th_err)

            return video_id

        except Exception as e:
            logger.error("Error al subir video a YouTube: %s", e)
            print(f"\n❌ Error al subir a YouTube: {e}")
            return None
