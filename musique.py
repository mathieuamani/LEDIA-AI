# -*- coding: utf-8 -*-
"""
musique.py
----------
Lecture de fichiers audio locaux (aucun service de streaming). Scanne
config.MUSIC_DIR et joue le fichier demandé (ou un fichier au hasard) via
le lecteur par défaut du système. Simple et robuste plutôt que
sophistiqué : pas de contrôle fin (pause/reprise) pour l'instant, juste
lecture/arrêt.
"""

import os
import random
import subprocess
import sys

import config

_processus_en_cours = None


def _lister_fichiers():
    fichiers = []
    if not os.path.isdir(config.MUSIC_DIR):
        return fichiers
    for racine, _dirs, noms in os.walk(config.MUSIC_DIR):
        for nom in noms:
            if nom.lower().endswith(config.MUSIC_EXTENSIONS):
                fichiers.append(os.path.join(racine, nom))
    return fichiers


def _lancer_lecture(chemin: str):
    global _processus_en_cours
    arreter()
    if sys.platform.startswith("win"):
        os.startfile(chemin)  # noqa: pas de handle de processus sous Windows ici
    elif sys.platform == "darwin":
        _processus_en_cours = subprocess.Popen(["afplay", chemin])
    else:
        # Linux : ffplay (ffmpeg) est largement disponible, sinon mpg123.
        for lecteur in (["ffplay", "-nodisp", "-autoexit", chemin],
                        ["mpg123", chemin],
                        ["cvlc", "--play-and-exit", chemin]):
            try:
                _processus_en_cours = subprocess.Popen(
                    lecteur, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                break
            except FileNotFoundError:
                continue


def arreter():
    global _processus_en_cours
    if _processus_en_cours is not None:
        try:
            _processus_en_cours.terminate()
        except Exception:
            pass
        _processus_en_cours = None


def jouer(titre_demande: str = None) -> str:
    fichiers = _lister_fichiers()
    if not fichiers:
        return (
            f"Je ne trouve aucun fichier audio dans {config.MUSIC_DIR}. "
            f"Change MUSIC_DIR dans config.py si ta musique est ailleurs."
        )

    if titre_demande:
        titre_demande_low = titre_demande.strip().lower()
        correspondances = [f for f in fichiers if titre_demande_low in os.path.basename(f).lower()]
        if correspondances:
            choix = correspondances[0]
            _lancer_lecture(choix)
            return f"Je joue {os.path.splitext(os.path.basename(choix))[0]}."
        return f"Je n'ai trouvé aucun morceau correspondant à \"{titre_demande}\"."

    choix = random.choice(fichiers)
    _lancer_lecture(choix)
    return f"Je joue {os.path.splitext(os.path.basename(choix))[0]}."
