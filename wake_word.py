# -*- coding: utf-8 -*-
"""
wake_word.py
------------
Pas de modèle de wake-word dédié entraîné spécifiquement sur "Kenzo" (ça
demanderait des heures d'enregistrements pour entraîner un modèle
fiable). À la place : une vérification légère et rapide via un modèle
whisper "tiny" (quasi instantané, même sur CPU modeste), qui regarde si
le prénom de l'assistant apparaît dans la phrase captée.

C'est moins précis qu'un vrai modèle de wake-word (openWakeWord, Porcupine...)
mais ça fonctionne 100% hors-ligne, sans dépendance supplémentaire, et sans
entraînement préalable.
"""

from faster_whisper import WhisperModel

import config

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = WhisperModel(
            config.WAKE_WORD_MODEL_SIZE,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
        )
    return _model


def contient_mot_de_reveil(audio_float32) -> bool:
    """Vérifie rapidement si le mot de réveil est présent dans l'audio."""
    if not config.WAKE_WORD_ENABLED:
        return True  # wake-word désactivé -> tout est traité directement

    model = _get_model()
    segments, _info = model.transcribe(
        audio_float32, language=config.WHISPER_LANGUAGE, vad_filter=False
    )
    texte = " ".join(s.text for s in segments).lower()
    return config.WAKE_WORD in texte
