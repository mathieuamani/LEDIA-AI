# -*- coding: utf-8 -*-
"""
scheduler.py
------------
Vérifie périodiquement les rappels dus et les annonce à voix haute. Tourne
dans un thread séparé pour ne jamais bloquer la boucle d'écoute principale.
"""

import threading
import time

import config
import db
import tts


def _boucle_verification(stop_event: threading.Event):
    while not stop_event.is_set():
        maintenant = time.time()
        for rappel in db.get_due_reminders(maintenant):
            tts.speak(f"Petit rappel : {rappel['texte']} !")
            db.mark_reminder_done_or_reschedule(
                rappel["id"], rappel["recurring_seconds"], rappel["due_timestamp"]
            )
        stop_event.wait(config.REMINDER_CHECK_INTERVAL_SECONDS)


def start_scheduler() -> threading.Event:
    """Démarre le thread de vérification des rappels et renvoie l'event
    permettant de l'arrêter proprement (stop_event.set())."""
    stop_event = threading.Event()
    thread = threading.Thread(target=_boucle_verification, args=(stop_event,), daemon=True)
    thread.start()
    return stop_event
