"""
Paquete de Pipeline para KidStoryBot.

Contiene los módulos encargados del procesamiento y generación del contenido:
- story_generator: Creación de guiones infantiles y prompts de ilustración con Gemini.
- seo_generator: Generación de metadatos optimizados para YouTube (título, descripción, tags).
- image_generator: Generación de ilustraciones y miniaturas con Hugging Face Inference API.
- voice_generator: Síntesis de voz y extracción de marcas temporales con Edge TTS.
- subtitle_generator: Generación y sincronización de subtítulos SRT para videos.
"""

from .story_generator import StoryGenerationError, StoryGenerator
from .seo_generator import SEOGenerationError, SEOGenerator
from .image_generator import ImageGenerationError, ImageGenerator
from .voice_generator import VoiceGenerationError, VoiceGenerator
from .subtitle_generator import SubtitleGenerationError, SubtitleGenerator
from .video_assembler import VideoAssemblyError, VideoAssembler
from .thumbnail_designer import ThumbnailDesigner
from .youtube_uploader import YouTubeUploader
from .brain import StoryBrain, brain

__all__ = [
    "StoryGenerator",
    "StoryGenerationError",
    "SEOGenerator",
    "SEOGenerationError",
    "ImageGenerator",
    "ImageGenerationError",
    "VoiceGenerator",
    "VoiceGenerationError",
    "SubtitleGenerator",
    "SubtitleGenerationError",
    "VideoAssembler",
    "VideoAssemblyError",
    "ThumbnailDesigner",
    "YouTubeUploader",
    "StoryBrain",
    "brain",
]

