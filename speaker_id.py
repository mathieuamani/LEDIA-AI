# -*- coding: utf-8 -*-
"""
speaker_id.py
-------------
Reconnaissance du locuteur à partir d'un extrait audio.

Fonctionnement :
- On calcule une "empreinte vocale" (embedding) à partir de l'audio avec
  resemblyzer (réseau de neurones pré-entraîné, tourne 100% en local, aucun
  appel réseau après l'installation du package).
- On compare cette empreinte à celles déjà enregistrées dans la base
  (similarité cosinus). Si le meilleur score dépasse le seuil défini dans
  config.py, on identifie la personne. Sinon, on considère que c'est une
  voix inconnue -> l'appelant (assistant.py) déclenche l'enregistrement
  d'un nouvel utilisateur.

C'est ce module qu'il faut remplacer/améliorer en premier si tu veux une
identification plus fine (ex: passer sur un modèle speaker-embedding plus
récent comme SpeechBrain ECAPA-TDNN).
"""

import numpy as np
from resemblyzer import VoiceEncoder, preprocess_wav

import config
import db

_encoder = None


def _get_encoder():
    global _encoder
    if _encoder is None:
        # Chargé une seule fois en mémoire (paresseux) pour ne pas payer
        # le coût de chargement à chaque appel.
        _encoder = VoiceEncoder()
    return _encoder


def compute_embedding(audio_float32: np.ndarray, sample_rate: int = config.SAMPLE_RATE) -> np.ndarray:
    """Calcule l'empreinte vocale d'un extrait audio (float32, mono, -1..1)."""
    wav = preprocess_wav(audio_float32, source_sr=sample_rate)
    encoder = _get_encoder()
    return encoder.embed_utterance(wav)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    a = a / (np.linalg.norm(a) + 1e-8)
    b = b / (np.linalg.norm(b) + 1e-8)
    return float(np.dot(a, b))


def identify_speaker(embedding: np.ndarray):
    """
    Retourne (user_id, name, score) du meilleur candidat si le score dépasse
    le seuil, sinon (None, None, meilleur_score) pour signaler une voix
    inconnue.
    """
    users = db.get_all_users()
    if not users:
        return None, None, 0.0

    best_score = -1.0
    best_user = None
    for user in users:
        score = _cosine_similarity(embedding, user["embedding"])
        if score > best_score:
            best_score = score
            best_user = user

    if best_score >= config.SPEAKER_SIMILARITY_THRESHOLD:
        return best_user["id"], best_user["name"], best_score
    return None, None, best_score


def enroll_new_speaker(name: str, embedding: np.ndarray) -> int:
    """Enregistre une nouvelle personne dans la base et retourne son id."""
    user_id = db.add_user(name, embedding)
    db.add_embedding_sample(user_id, embedding)  # premier échantillon de la moyenne
    return user_id


def ajouter_echantillon_supplementaire(user_id: int, embedding: np.ndarray):
    """Ajoute un nouvel échantillon vocal pour un utilisateur existant, ce
    qui améliore la robustesse de la reconnaissance (moyenne sur plusieurs
    enregistrements plutôt qu'un seul, utile si le premier enrôlement était
    dans un environnement bruyant par exemple)."""
    db.add_embedding_sample(user_id, embedding)
