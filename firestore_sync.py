# -*- coding: utf-8 -*-
"""
firestore_sync.py
------------------
Miroir optionnel de la mémoire locale (SQLite, db.py) vers Firebase
Firestore. SQLite reste la source de vérité et le seul stockage requis
pour que l'assistant fonctionne (100% hors-ligne) : Firestore ne sert
qu'à consulter/synchroniser les mêmes données depuis ailleurs (téléphone,
tableau de bord web distant...).

Fonctionnement :
- Si config.FIRESTORE_ENABLED est False, ou si le fichier de clé de
  compte de service (config.FIRESTORE_SERVICE_ACCOUNT_PATH) est absent,
  toutes les fonctions ci-dessous deviennent des no-op silencieux : rien
  ne casse, l'assistant continue de fonctionner uniquement avec SQLite.
- Chaque synchronisation s'exécute dans un thread séparé (best-effort,
  ne bloque jamais la boucle vocale, n'interrompt jamais un enregistrement
  local même si Firestore est injoignable).
"""

import os
import threading

import config

_app = None
_client = None
_lock = threading.Lock()
_avertissement_affiche = False


def _disponible() -> bool:
    return bool(config.FIRESTORE_ENABLED) and os.path.exists(config.FIRESTORE_SERVICE_ACCOUNT_PATH)


def _get_client():
    """Charge paresseusement le SDK Admin Firebase. Renvoie None si la
    synchro est désactivée, la clé de service absente, ou l'import/connexion
    échoue (dans tous les cas, on ne lève jamais d'exception vers l'appelant)."""
    global _app, _client, _avertissement_affiche

    if not _disponible():
        return None

    if _client is not None:
        return _client

    with _lock:
        if _client is not None:
            return _client
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore

            cred = credentials.Certificate(config.FIRESTORE_SERVICE_ACCOUNT_PATH)
            _app = firebase_admin.initialize_app(cred, {"projectId": config.FIREBASE_PROJECT_ID})
            _client = firestore.client()
        except Exception as e:
            if not _avertissement_affiche:
                print(f"[firestore] Synchro indisponible ({e}) — l'assistant continue avec SQLite seul.")
                _avertissement_affiche = True
            _client = None
    return _client


def _executer_en_arriere_plan(fonction, *args, **kwargs):
    def _tache():
        client = _get_client()
        if client is None:
            return
        try:
            fonction(client, *args, **kwargs)
        except Exception as e:
            print(f"[firestore] Échec de synchronisation ({e}), les données restent à jour dans SQLite.")

    threading.Thread(target=_tache, daemon=True).start()


# ------------------------------------------------------------------
# Utilisateurs
# ------------------------------------------------------------------
def sync_user(user_id, name: str, created_at: float):
    def _run(client):
        client.collection("users").document(str(user_id)).set({
            "id": user_id, "name": name, "created_at": created_at,
        })
    _executer_en_arriere_plan(_run)


# ------------------------------------------------------------------
# Faits retenus
# ------------------------------------------------------------------
def sync_fact(user_id, cle: str, valeur: str, created_at: float):
    def _run(client):
        client.collection("users").document(str(user_id)) \
            .collection("facts").add({
                "cle": cle, "valeur": valeur, "created_at": created_at,
            })
    _executer_en_arriere_plan(_run)


# ------------------------------------------------------------------
# Rappels
# ------------------------------------------------------------------
def sync_reminder(reminder_id, user_id, texte: str, due_timestamp: float, recurring_seconds: int, done: int = 0):
    def _run(client):
        client.collection("reminders").document(str(reminder_id)).set({
            "id": reminder_id, "user_id": user_id, "texte": texte,
            "due_timestamp": due_timestamp,
            "recurring_seconds": recurring_seconds, "done": bool(done),
        })
    _executer_en_arriere_plan(_run)


def sync_reminder_status(reminder_id, due_timestamp: float, done: int):
    def _run(client):
        client.collection("reminders").document(str(reminder_id)).update({
            "due_timestamp": due_timestamp, "done": bool(done),
        })
    _executer_en_arriere_plan(_run)


# ------------------------------------------------------------------
# Tâches / listes
# ------------------------------------------------------------------
def sync_tache(tache_id, user_id, liste: str, texte: str, created_at: float, fait: int = 0):
    def _run(client):
        client.collection("taches").document(str(tache_id)).set({
            "id": tache_id, "user_id": user_id, "liste": liste,
            "texte": texte, "fait": bool(fait), "created_at": created_at,
        })
    _executer_en_arriere_plan(_run)


def sync_tache_faite(tache_id):
    def _run(client):
        client.collection("taches").document(str(tache_id)).update({"fait": True})
    _executer_en_arriere_plan(_run)


def sync_liste_videe(user_id, liste: str):
    def _run(client):
        docs = client.collection("taches") \
            .where("user_id", "==", user_id) \
            .where("liste", "==", liste).stream()
        for doc in docs:
            doc.reference.delete()
    _executer_en_arriere_plan(_run)


# ------------------------------------------------------------------
# Notes vocales
# ------------------------------------------------------------------
def sync_note(note_id, user_id, contenu: str, created_at: float):
    def _run(client):
        client.collection("notes").document(str(note_id)).set({
            "id": note_id, "user_id": user_id,
            "contenu": contenu, "created_at": created_at,
        })
    _executer_en_arriere_plan(_run)


# ------------------------------------------------------------------
# Réunions
# ------------------------------------------------------------------
def sync_reunion(reunion_id, user_id, transcription: str, resume: str, created_at: float):
    def _run(client):
        client.collection("reunions").document(str(reunion_id)).set({
            "id": reunion_id, "user_id": user_id, "transcription": transcription,
            "resume": resume, "created_at": created_at,
        })
    _executer_en_arriere_plan(_run)
