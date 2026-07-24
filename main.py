# -*- coding: utf-8 -*-
"""
main.py
-------
Point d'entrée en ligne de commande.

Utilisation :
    python main.py run                 -> lance l'assistant (écoute continue)
    python main.py enroll "Mathieu"    -> enregistre une voix manuellement
                                           (3 secondes d'enregistrement)
    python main.py users               -> liste les personnes enregistrées
    python main.py reminders <user_id> -> liste les rappels d'une personne
"""

import sys
import time

import db
import audio_io
import speaker_id
import assistant


def cmd_run():
    assistant.run()


def cmd_enroll(nom: str):
    db.init_db()
    print(f"Enregistrement de la voix de {nom}. Parle normalement pendant quelques secondes...")
    audio = audio_io.listen_for_utterance()
    embedding = speaker_id.compute_embedding(audio)

    existants = [u for u in db.get_all_users() if u["name"].lower() == nom.lower()]
    if existants:
        user_id = existants[0]["id"]
        speaker_id.ajouter_echantillon_supplementaire(user_id, embedding)
        n = db.count_embedding_samples(user_id)
        print(f"Nouvel échantillon ajouté pour {nom} (id={user_id}, {n} échantillons au total).")
    else:
        user_id = speaker_id.enroll_new_speaker(nom, embedding)
        print(f"{nom} enregistré avec l'id {user_id}.")


def cmd_users():
    db.init_db()
    users = db.get_all_users()
    if not users:
        print("Aucun utilisateur enregistré pour l'instant.")
        return
    for u in users:
        print(f"- id={u['id']}  nom={u['name']}")


def cmd_reminders(user_id: int):
    db.init_db()
    rappels = db.list_reminders(user_id)
    if not rappels:
        print("Aucun rappel en attente.")
        return
    for r in rappels:
        date_txt = time.strftime("%d/%m/%Y %H:%M", time.localtime(r["due_timestamp"]))
        print(f"- {r['texte']} ({date_txt})")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    commande = sys.argv[1]

    if commande == "run":
        cmd_run()
    elif commande == "enroll" and len(sys.argv) >= 3:
        cmd_enroll(sys.argv[2])
    elif commande == "users":
        cmd_users()
    elif commande == "reminders" and len(sys.argv) >= 3:
        cmd_reminders(int(sys.argv[2]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
