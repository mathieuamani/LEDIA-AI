# -*- coding: utf-8 -*-
"""
db.py
-----
Toute la mémoire de l'assistant vit dans une base SQLite locale (aucun
serveur, aucun cloud). Un seul fichier : data/memoire.db. Tu peux l'ouvrir
avec n'importe quel outil SQLite (ex: DB Browser for SQLite) si tu veux
inspecter ou modifier les données à la main.
"""

import sqlite3
import json
import time
import threading
import numpy as np

import config
import firestore_sync


_lock = threading.Lock()


def get_connection():
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                embedding TEXT NOT NULL,   -- vecteur JSON (empreinte vocale)
                created_at REAL NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                cle TEXT NOT NULL,
                valeur TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT NOT NULL,      -- 'utilisateur' ou 'assistant'
                contenu TEXT NOT NULL,
                timestamp REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                texte TEXT NOT NULL,
                due_timestamp REAL NOT NULL,
                recurring_seconds INTEGER DEFAULT 0,  -- 0 = ponctuel, sinon répète toutes les X sec (ex: 86400 = quotidien)
                done INTEGER DEFAULT 0,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                embedding TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS taches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                liste TEXT NOT NULL DEFAULT 'courses',
                texte TEXT NOT NULL,
                fait INTEGER DEFAULT 0,
                created_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                contenu TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reunions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                transcription TEXT NOT NULL,
                resume TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        conn.commit()
        conn.close()


# ------------------------------------------------------------------
# Utilisateurs / empreintes vocales
# ------------------------------------------------------------------
def add_user(name: str, embedding: np.ndarray) -> int:
    created_at = time.time()
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (name, embedding, created_at) VALUES (?, ?, ?)",
            (name, json.dumps(embedding.tolist()), created_at),
        )
        conn.commit()
        user_id = cur.lastrowid
        conn.close()
    firestore_sync.sync_user(user_id, name, created_at)
    return user_id


def get_all_users():
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, name, embedding FROM users")
        rows = cur.fetchall()
        conn.close()
    result = []
    for row in rows:
        result.append({
            "id": row["id"],
            "name": row["name"],
            "embedding": np.array(json.loads(row["embedding"]), dtype=np.float32),
        })
    return result


def get_user_by_id(user_id: int):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        conn.close()
    return dict(row) if row else None


# ------------------------------------------------------------------
# Faits retenus ("retiens que...")
# ------------------------------------------------------------------
def add_fact(user_id, cle: str, valeur: str):
    cle = cle.strip().lower()
    valeur = valeur.strip()
    created_at = time.time()
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO facts (user_id, cle, valeur, created_at) VALUES (?, ?, ?, ?)",
            (user_id, cle, valeur, created_at),
        )
        conn.commit()
        conn.close()
    firestore_sync.sync_fact(user_id, cle, valeur, created_at)


def get_fact(user_id, cle: str):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """SELECT valeur FROM facts
               WHERE user_id = ? AND cle = ?
               ORDER BY created_at DESC LIMIT 1""",
            (user_id, cle.strip().lower()),
        )
        row = cur.fetchone()
        conn.close()
    return row["valeur"] if row else None


def get_all_facts(user_id):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT cle, valeur FROM facts WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        )
        rows = cur.fetchall()
        conn.close()
    return [(r["cle"], r["valeur"]) for r in rows]


# ------------------------------------------------------------------
# Historique de conversation
# ------------------------------------------------------------------
def log_conversation(user_id, role: str, contenu: str):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO conversations (user_id, role, contenu, timestamp) VALUES (?, ?, ?, ?)",
            (user_id, role, contenu, time.time()),
        )
        conn.commit()
        conn.close()


def get_recent_conversation(user_id, limit=10):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """SELECT role, contenu, timestamp FROM conversations
               WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?""",
            (user_id, limit),
        )
        rows = cur.fetchall()
        conn.close()
    return list(reversed([dict(r) for r in rows]))


# ------------------------------------------------------------------
# Rappels
# ------------------------------------------------------------------
def add_reminder(user_id, texte: str, due_timestamp: float, recurring_seconds: int = 0):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO reminders (user_id, texte, due_timestamp, recurring_seconds, done)
               VALUES (?, ?, ?, ?, 0)""",
            (user_id, texte, due_timestamp, recurring_seconds),
        )
        conn.commit()
        reminder_id = cur.lastrowid
        conn.close()
    firestore_sync.sync_reminder(reminder_id, user_id, texte, due_timestamp, recurring_seconds)


def get_due_reminders(now_ts: float):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM reminders WHERE done = 0 AND due_timestamp <= ?",
            (now_ts,),
        )
        rows = cur.fetchall()
        conn.close()
    return [dict(r) for r in rows]


def mark_reminder_done_or_reschedule(reminder_id, recurring_seconds, due_timestamp):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        if recurring_seconds and recurring_seconds > 0:
            nouvelle_echeance = due_timestamp + recurring_seconds
            cur.execute(
                "UPDATE reminders SET due_timestamp = ? WHERE id = ?",
                (nouvelle_echeance, reminder_id),
            )
            done = 0
        else:
            nouvelle_echeance = due_timestamp
            cur.execute("UPDATE reminders SET done = 1 WHERE id = ?", (reminder_id,))
            done = 1
        conn.commit()
        conn.close()
    firestore_sync.sync_reminder_status(reminder_id, nouvelle_echeance, done)


def list_reminders(user_id):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM reminders WHERE user_id = ? AND done = 0 ORDER BY due_timestamp",
            (user_id,),
        )
        rows = cur.fetchall()
        conn.close()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------
# Empreintes vocales multiples (meilleure robustesse de reconnaissance)
# ------------------------------------------------------------------
def add_embedding_sample(user_id: int, embedding: np.ndarray):
    """Ajoute un nouvel échantillon d'empreinte pour cet utilisateur, puis
    recalcule la moyenne stockée dans users.embedding (plus robuste qu'un
    échantillon unique)."""
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO user_embeddings (user_id, embedding, created_at) VALUES (?, ?, ?)",
            (user_id, json.dumps(embedding.tolist()), time.time()),
        )
        cur.execute("SELECT embedding FROM user_embeddings WHERE user_id = ?", (user_id,))
        echantillons = [np.array(json.loads(r["embedding"]), dtype=np.float32) for r in cur.fetchall()]
        moyenne = np.mean(echantillons, axis=0)
        cur.execute(
            "UPDATE users SET embedding = ? WHERE id = ?",
            (json.dumps(moyenne.tolist()), user_id),
        )
        conn.commit()
        conn.close()


def count_embedding_samples(user_id: int) -> int:
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) as n FROM user_embeddings WHERE user_id = ?", (user_id,))
        n = cur.fetchone()["n"]
        conn.close()
    return n


# ------------------------------------------------------------------
# Tâches / listes (courses, à faire...)
# ------------------------------------------------------------------
def add_tache(user_id, texte: str, liste: str = "courses"):
    created_at = time.time()
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO taches (user_id, liste, texte, fait, created_at) VALUES (?, ?, ?, 0, ?)",
            (user_id, liste, texte, created_at),
        )
        conn.commit()
        tache_id = cur.lastrowid
        conn.close()
    firestore_sync.sync_tache(tache_id, user_id, liste, texte, created_at)


def list_taches(user_id, liste: str = "courses", inclure_faites: bool = False):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        if inclure_faites:
            cur.execute(
                "SELECT * FROM taches WHERE user_id = ? AND liste = ? ORDER BY created_at",
                (user_id, liste),
            )
        else:
            cur.execute(
                "SELECT * FROM taches WHERE user_id = ? AND liste = ? AND fait = 0 ORDER BY created_at",
                (user_id, liste),
            )
        rows = cur.fetchall()
        conn.close()
    return [dict(r) for r in rows]


def marquer_tache_faite(tache_id: int):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE taches SET fait = 1 WHERE id = ?", (tache_id,))
        conn.commit()
        conn.close()
    firestore_sync.sync_tache_faite(tache_id)


def vider_liste(user_id, liste: str = "courses"):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM taches WHERE user_id = ? AND liste = ?", (user_id, liste))
        conn.commit()
        conn.close()
    firestore_sync.sync_liste_videe(user_id, liste)


# ------------------------------------------------------------------
# Notes vocales longues
# ------------------------------------------------------------------
def add_note(user_id, contenu: str):
    created_at = time.time()
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO notes (user_id, contenu, created_at) VALUES (?, ?, ?)",
            (user_id, contenu, created_at),
        )
        conn.commit()
        note_id = cur.lastrowid
        conn.close()
    firestore_sync.sync_note(note_id, user_id, contenu, created_at)


def list_notes(user_id, limit=20):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM notes WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        rows = cur.fetchall()
        conn.close()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------
# Réunions (transcription + résumé)
# ------------------------------------------------------------------
def add_reunion(user_id, transcription: str, resume: str):
    created_at = time.time()
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO reunions (user_id, transcription, resume, created_at) VALUES (?, ?, ?, ?)",
            (user_id, transcription, resume, created_at),
        )
        conn.commit()
        reunion_id = cur.lastrowid
        conn.close()
    firestore_sync.sync_reunion(reunion_id, user_id, transcription, resume, created_at)
    return reunion_id


def get_derniere_reunion(user_id):
    with _lock:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM reunions WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
            (user_id,),
        )
        row = cur.fetchone()
        conn.close()
    return dict(row) if row else None
