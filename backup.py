# -*- coding: utf-8 -*-
"""
backup.py
---------
Sauvegarde régulière de data/memoire.db vers config.BACKUP_DIR, avec
horodatage, en ne gardant que les N sauvegardes les plus récentes. Tourne
dans un thread de fond, comme scheduler.py.
"""

import os
import shutil
import threading
import time

import config


def _faire_une_sauvegarde():
    if not os.path.exists(config.DB_PATH):
        return
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    horodatage = time.strftime("%Y%m%d-%H%M%S")
    destination = os.path.join(config.BACKUP_DIR, f"memoire-{horodatage}.db")
    shutil.copy2(config.DB_PATH, destination)

    sauvegardes = sorted(
        [f for f in os.listdir(config.BACKUP_DIR) if f.startswith("memoire-")]
    )
    excedent = len(sauvegardes) - config.BACKUP_MAX_A_GARDER
    for nom in sauvegardes[:max(0, excedent)]:
        try:
            os.remove(os.path.join(config.BACKUP_DIR, nom))
        except OSError:
            pass


def _boucle(stop_event: threading.Event):
    while not stop_event.is_set():
        try:
            _faire_une_sauvegarde()
        except Exception as e:
            print(f"[backup] erreur pendant la sauvegarde : {e}")
        stop_event.wait(config.BACKUP_INTERVAL_SECONDS)


def start_backup() -> threading.Event:
    stop_event = threading.Event()
    if config.BACKUP_ENABLED:
        thread = threading.Thread(target=_boucle, args=(stop_event,), daemon=True)
        thread.start()
    return stop_event
