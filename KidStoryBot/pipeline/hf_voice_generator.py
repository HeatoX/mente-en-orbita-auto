"""
Módulo Generador de Voz con Rotación de 11 Tokens de Hugging Face para KidStoryBot.

Gestiona las 11 cuentas gratuitas de Hugging Face para clonación y síntesis de voz:
- Conexión a Spaces ZeroGPU mediante gradio_client con autenticación por token.
- Rotación automática de tokens cuando se agota la cuota (429/ZeroGPU limit).
- Fallback inteligente y encadenamiento de reintentos sobre todo el pool de cuentas.
"""

import logging
import os
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import gradio_client
from pipeline.hf_token_manager import hf_token_manager

logger = logging.getLogger("KidStoryBot.HFVoiceGenerator")


class HFVoiceGenerator:
    """
    Generador de voz que utiliza el pool de 11 cuentas de Hugging Face
    con rotación automática de tokens para síntesis y clonación de voz.
    """

    def __init__(self, preferred_space: str = "mrfakename/E2-F5-TTS"):
        self.preferred_space = preferred_space
        self.token_manager = hf_token_manager

    def generate_cloned_voice(
        self,
        text_to_generate: str,
        ref_audio_path: str,
        ref_audio_transcript: str,
        output_path: str,
        max_token_retries: int = 11,
    ) -> bool:
        """
        Genera audio clonado utilizando el Space de Hugging Face.
        Si la cuenta actual agota su cuota ZeroGPU o falla, rota automáticamente
        al siguiente token del pool de 11 cuentas y reintenta.
        """
        retries = 0
        total_tokens = self.token_manager.get_token_count()
        attempts = min(max_token_retries, total_tokens)

        while retries < attempts:
            current_token = self.token_manager.get_current_token()
            masked = current_token[:6] + "..." + current_token[-4:] if current_token else "N/A"
            print(f"🎙️ [HF Voice] Generando con cuenta #{self.token_manager.active_index + 1} ({masked})...")

            try:
                client = gradio_client.Client(self.preferred_space, token=current_token)
                result = client.predict(
                    ref_audio=gradio_client.handle_file(ref_audio_path),
                    ref_text=ref_audio_transcript,
                    gen_text=text_to_generate,
                    remove_silence=False,
                    api_name="/predict",
                )

                if result and os.path.exists(result):
                    shutil.copy2(result, output_path)
                    print(f"✅ [HF Voice] Audio generado exitosamente con cuenta #{self.token_manager.active_index + 1} -> {output_path}")
                    return True
                else:
                    raise RuntimeError("El Space devolvió una respuesta vacía o sin archivo.")

            except Exception as e:
                err_str = str(e)
                print(f"⚠️ [HF Voice] Cuenta #{self.token_manager.active_index + 1} falló o agotó cuota: {err_str[:90]}")
                self.token_manager.mark_token_exhausted(current_token)
                self.token_manager.rotate_to_next()
                retries += 1
                time.sleep(1)

        print(f"❌ [HF Voice] Se agotaron las {attempts} cuentas de Hugging Face.")
        return False
