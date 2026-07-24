# -*- coding: utf-8 -*-
"""
state.py
--------
Petit état partagé, thread-safe, entre la boucle vocale (assistant.py) et
l'interface graphique locale (gui_server.py). Volontairement minimaliste :
pas de base de données ni de fichier, juste de la mémoire partagée en
process.
"""

import threading

_lock = threading.Lock()
_etat = {
    "statut": "idle",       # idle | listening | speaking | paused | error
    "derniere_phrase": "",
    "derniere_reponse": "",
    "utilisateur_courant": None,
}


def set_statut(statut: str):
    with _lock:
        _etat["statut"] = statut


def set_echange(phrase: str, reponse: str):
    with _lock:
        _etat["derniere_phrase"] = phrase
        _etat["derniere_reponse"] = reponse


def set_utilisateur_courant(nom):
    with _lock:
        _etat["utilisateur_courant"] = nom


def get_snapshot() -> dict:
    with _lock:
        return dict(_etat)
