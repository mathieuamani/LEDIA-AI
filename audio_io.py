# -*- coding: utf-8 -*-
"""
audio_io.py
-----------
Capture le micro en continu, découpe le flux en segments de parole grâce à
une détection d'activité vocale (VAD - webrtcvad), et renvoie chaque
segment complet (numpy float32) dès qu'un silence suffisant est détecté.

C'est un micro "toujours à l'écoute" simple. Si tu veux un vrai mot de
réveil ("Hey Kenzo") pour éviter qu'il n'écoute/traite en permanence,
l'endroit à modifier est listen_for_utterance() : ajoute une librairie de
wake-word (ex: openWakeWord) en amont, qui active la capture seulement
après avoir entendu le mot-clé.
"""

import collections
import numpy as np
import sounddevice as sd
import webrtcvad

import config

_vad = webrtcvad.Vad(config.VAD_AGGRESSIVENESS)

_FRAME_SAMPLES = int(config.SAMPLE_RATE * config.FRAME_DURATION_MS / 1000)


def _frame_generator(stream):
    """Génère des frames PCM 16-bit de taille fixe depuis le flux micro."""
    while True:
        frame, _ = stream.read(_FRAME_SAMPLES)
        yield frame[:, 0]


def listen_for_utterance() -> np.ndarray:
    """
    Bloque jusqu'à ce qu'une phrase complète soit prononcée (détectée via
    VAD), puis renvoie l'audio correspondant en float32 normalisé (-1..1).
    """
    max_silence_frames = int(config.MAX_SILENCE_MS / config.FRAME_DURATION_MS)
    min_speech_frames = int(config.MIN_SPEECH_MS / config.FRAME_DURATION_MS)

    ring_buffer = collections.deque(maxlen=max_silence_frames)
    voiced_frames = []
    triggered = False

    with sd.InputStream(
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="int16",
        blocksize=_FRAME_SAMPLES,
    ) as stream:
        for frame in _frame_generator(stream):
            frame_bytes = frame.tobytes()
            is_speech = _vad.is_speech(frame_bytes, config.SAMPLE_RATE)

            if not triggered:
                ring_buffer.append((frame, is_speech))
                num_voiced = len([f for f, speech in ring_buffer if speech])
                if num_voiced > 0.5 * ring_buffer.maxlen:
                    triggered = True
                    voiced_frames.extend([f for f, _ in ring_buffer])
                    ring_buffer.clear()
            else:
                voiced_frames.append(frame)
                ring_buffer.append((frame, is_speech))
                num_unvoiced = len([f for f, speech in ring_buffer if not speech])
                if num_unvoiced >= 0.9 * ring_buffer.maxlen:
                    if len(voiced_frames) >= min_speech_frames:
                        break
                    else:
                        # Trop court, probablement du bruit : on relance.
                        triggered = False
                        voiced_frames = []
                        ring_buffer.clear()

    audio_int16 = np.concatenate(voiced_frames)
    audio_float32 = audio_int16.astype(np.float32) / 32768.0
    return audio_float32
