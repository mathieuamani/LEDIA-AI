# -*- coding: utf-8 -*-
"""
reunion.py
----------
Mode réunion : enregistre en continu pendant une durée donnée (pas de
découpage par silence comme audio_io.listen_for_utterance, on veut TOUT
capter), transcrit l'ensemble, puis produit un résumé (LLM local si
configuré, sinon extraction simple des phrases les plus longues/denses en
information, une heuristique simple mais raisonnable sans dépendance
supplémentaire).
"""

import numpy as np
import sounddevice as sd

import config
import db
import stt


def _enregistrer(duree_minutes: float) -> np.ndarray:
    duree_secondes = duree_minutes * 60
    audio = sd.rec(
        int(duree_secondes * config.SAMPLE_RATE),
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )
    sd.wait()
    return audio[:, 0].astype(np.float32) / 32768.0


def _resumer(transcription: str) -> str:
    if config.LOCAL_LLM_MODEL_PATH:
        try:
            from llama_cpp import Llama
            llm = Llama(model_path=config.LOCAL_LLM_MODEL_PATH, n_ctx=config.LOCAL_LLM_CONTEXT_SIZE, verbose=False)
            prompt = (
                "Voici la transcription d'une réunion. Résume les points clés, "
                "décisions et actions à suivre, en français, en quelques "
                f"phrases :\n\n{transcription}\n\nRésumé :"
            )
            sortie = llm(prompt, max_tokens=300, temperature=0.4)
            return sortie["choices"][0]["text"].strip()
        except Exception:
            pass

    # Repli simple : garde les phrases les plus longues (souvent les plus
    # informatives), sans prétendre à un vrai résumé intelligent.
    phrases = [p.strip() for p in transcription.split(".") if len(p.strip()) > 40]
    phrases_triees = sorted(phrases, key=len, reverse=True)[:5]
    if not phrases_triees:
        return "Résumé automatique non disponible (réunion trop courte ou peu de contenu détecté)."
    return (
        "Résumé simple (extraction des phrases les plus denses, configure "
        "LOCAL_LLM_MODEL_PATH pour un vrai résumé) : " + " [...] ".join(phrases_triees)
    )


def enregistrer_et_resumer(user_id, duree_minutes: float = None) -> dict:
    """Enregistre, transcrit, résume, et stocke le tout. Retourne un dict
    avec 'transcription' et 'resume'."""
    duree_minutes = duree_minutes or config.REUNION_DUREE_DEFAUT_MINUTES
    audio = _enregistrer(duree_minutes)
    transcription = stt.transcribe(audio)
    resume = _resumer(transcription)
    db.add_reunion(user_id, transcription, resume)
    return {"transcription": transcription, "resume": resume}
