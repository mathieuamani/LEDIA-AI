# -*- coding: utf-8 -*-
"""
stt.py
------
Transcription voix -> texte, 100% locale via faster-whisper.

Note importante : le modèle Whisper (ex: "small") est téléchargé UNE SEULE
FOIS depuis Hugging Face lors du tout premier lancement (il faut donc une
connexion internet la première fois). Ensuite, il est mis en cache
localement (~/.cache/huggingface) et tout fonctionne hors-ligne.
"""

import numpy as np
from faster_whisper import WhisperModel

import config

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = WhisperModel(
            config.WHISPER_MODEL_SIZE,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
        )
    return _model


def transcribe(audio_float32: np.ndarray) -> str:
    """Transcrit un extrait audio (float32, mono, 16kHz) en texte français."""
    model = _get_model()
    segments, _info = model.transcribe(
        audio_float32,
        language=config.WHISPER_LANGUAGE,
        vad_filter=False,  # la VAD est déjà faite en amont dans audio_io.py
    )
    texte = " ".join(segment.text.strip() for segment in segments)
    return texte.strip()
