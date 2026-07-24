# -*- coding: utf-8 -*-
"""
tts.py
------
Synthèse vocale 100% locale, deux moteurs au choix (config.TTS_ENGINE) :

- "piper" (recommandé) : voix neuronale légère, tourne très bien sur CPU,
  intonation fluide et naturelle, aucune API/cloud. C'est le moteur
  utilisé pour la voix "amicale" demandée.
- "pyttsx3" : voix système, plus robotique mais zéro téléchargement,
  fallback automatique si piper ou le modèle de voix n'est pas disponible.
"""

import io
import wave

import numpy as np

import config

_pyttsx3_engine = None
_piper_voice = None


# ------------------------------------------------------------------
# Moteur pyttsx3 (fallback)
# ------------------------------------------------------------------
def _get_pyttsx3_engine():
    global _pyttsx3_engine
    if _pyttsx3_engine is None:
        import pyttsx3
        _pyttsx3_engine = pyttsx3.init()
        _pyttsx3_engine.setProperty("rate", config.TTS_RATE)
        _pyttsx3_engine.setProperty("volume", config.TTS_VOLUME)
        for voice in _pyttsx3_engine.getProperty("voices"):
            name = (voice.name or "").lower()
            langs = [str(l).lower() for l in getattr(voice, "languages", [])]
            if config.TTS_VOICE_HINT in name or any("fr" in l for l in langs):
                _pyttsx3_engine.setProperty("voice", voice.id)
                break
    return _pyttsx3_engine


def _speak_pyttsx3(texte: str):
    engine = _get_pyttsx3_engine()
    engine.say(texte)
    engine.runAndWait()


# ------------------------------------------------------------------
# Moteur Piper (voix neuronale naturelle)
# ------------------------------------------------------------------
def _get_piper_voice():
    global _piper_voice
    if _piper_voice is None:
        from piper.voice import PiperVoice
        _piper_voice = PiperVoice.load(config.PIPER_MODEL_PATH)
    return _piper_voice


def _speak_piper(texte: str):
    import sounddevice as sd

    voice = _get_piper_voice()
    audio_bytes = io.BytesIO()

    with wave.open(audio_bytes, "wb") as wav_file:
        voice.synthesize(
            texte,
            wav_file,
            length_scale=config.PIPER_LENGTH_SCALE,
            noise_scale=config.PIPER_NOISE_SCALE,
            noise_w=config.PIPER_NOISE_W,
        )

    audio_bytes.seek(0)
    with wave.open(audio_bytes, "rb") as wav_file:
        frames = wav_file.readframes(wav_file.getnframes())
        sample_rate = wav_file.getframerate()

    audio = np.frombuffer(frames, dtype=np.int16)
    sd.play(audio, samplerate=sample_rate)
    sd.wait()


# ------------------------------------------------------------------
# Point d'entrée public
# ------------------------------------------------------------------
def speak(texte: str):
    if not texte:
        return
    print(f"[{config.ASSISTANT_NAME}] {texte}")

    if config.TTS_ENGINE == "piper":
        try:
            _speak_piper(texte)
            return
        except Exception as e:
            print(
                f"[tts] Piper indisponible ({e}), repli sur pyttsx3. "
                f"Vérifie que le modèle de voix est bien téléchargé "
                f"(voir README, section voix naturelle)."
            )

    _speak_pyttsx3(texte)
