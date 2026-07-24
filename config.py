# -*- coding: utf-8 -*-
"""
config.py
---------
Toute la configuration de l'assistant se trouve ici. C'est le SEUL fichier
que tu dois toucher pour personnaliser le comportement de base sans casser
le reste du code.
"""

import os

# ----------------------------------------------------------------------
# Chemins
# ----------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "memoire.db")

os.makedirs(DATA_DIR, exist_ok=True)

# ----------------------------------------------------------------------
# Audio
# ----------------------------------------------------------------------
SAMPLE_RATE = 16000          # requis par whisper / resemblyzer
FRAME_DURATION_MS = 30       # taille des blocs audio pour la VAD (10/20/30 ms)
VAD_AGGRESSIVENESS = 2       # 0 (permissif) à 3 (strict) - webrtcvad
MAX_SILENCE_MS = 800         # silence avant de considérer la phrase terminée
MIN_SPEECH_MS = 300          # durée mini pour ne pas traiter du bruit

# ----------------------------------------------------------------------
# Reconnaissance vocale (STT) - faster-whisper
# ----------------------------------------------------------------------
WHISPER_MODEL_SIZE = "small"   # tiny / base / small / medium / large-v3
WHISPER_LANGUAGE = "fr"
WHISPER_DEVICE = "cpu"         # "cuda" si tu as un GPU Nvidia + CUDA installé
WHISPER_COMPUTE_TYPE = "int8"  # int8 = rapide sur CPU, float16 si GPU

# ----------------------------------------------------------------------
# Identification du locuteur (speaker ID)
# ----------------------------------------------------------------------
SPEAKER_SIMILARITY_THRESHOLD = 0.72  # en dessous => voix inconnue
                                      # (à ajuster selon ton micro : baisse-le
                                      # si l'assistant ne te reconnaît pas
                                      # assez souvent, monte-le s'il confond
                                      # les gens)

# ----------------------------------------------------------------------
# Synthèse vocale (TTS)
# ----------------------------------------------------------------------
# Deux moteurs possibles, tous les deux 100% locaux/hors-ligne :
#
# "pyttsx3"  -> voix système (SAPI5/NSSpeech/espeak). Fonctionne partout
#               sans rien télécharger, mais sonne assez robotique.
# "piper"    -> voix neuronale (réseau de neurones léger, tourne très bien
#               sur CPU). Beaucoup plus naturelle, intonation fluide,
#               toujours 100% locale (aucune API, aucun cloud). C'est le
#               moteur recommandé pour une voix "amicale".
#
# Pour utiliser piper : voir les instructions dans le README (téléchargement
# d'une voix française, une seule fois).
TTS_ENGINE = "piper"  # "piper" ou "pyttsx3"

TTS_RATE = 175        # utilisé seulement par pyttsx3
TTS_VOLUME = 1.0
TTS_VOICE_HINT = "french"  # utilisé seulement par pyttsx3

# Modèle de voix Piper (télécharge le .onnx + .onnx.json correspondant,
# voir README). Exemple de voix française chaleureuse et naturelle :
# "fr_FR-siwis-medium" (féminine) ou "fr_FR-upmc-medium" (masculine/féminine
# selon le speaker choisi).
PIPER_MODEL_PATH = os.path.join(DATA_DIR, "voices", "fr_FR-siwis-medium.onnx")

# Réglages de prosodie Piper : baisse LENGTH_SCALE pour parler plus vite,
# monte-le pour un débit plus posé et chaleureux. NOISE_SCALE/NOISE_W
# contrôlent la variation naturelle d'intonation (trop haut = instable,
# trop bas = monocorde/robotique).
PIPER_LENGTH_SCALE = 1.05
PIPER_NOISE_SCALE = 0.667
PIPER_NOISE_W = 0.8


# ----------------------------------------------------------------------
# Personnalité de l'assistant ("petit frère")
# ----------------------------------------------------------------------
ASSISTANT_NAME = "Kenzo"  # change le nom ici si tu veux

PERSONALITY_PROMPT = (
    "Tu es {name}, l'assistant personnel de la maison, un peu comme un petit "
    "frère : proche, franc, taquin par moments mais toujours respectueux et "
    "fiable. Tu parles en français, de façon naturelle et concise. Tu "
    "retiens ce qu'on te dit et tu t'en sers plus tard. Tu ne mens jamais "
    "et tu dis clairement quand tu ne sais pas quelque chose."
).format(name=ASSISTANT_NAME)

# ----------------------------------------------------------------------
# LLM local optionnel (pour des réponses plus riches que le moteur de règles)
# Laisse à None pour rester 100% règles (aucune dépendance, aucun modèle
# à télécharger). Si tu veux brancher un cerveau plus costaud plus tard :
# 1. pip install llama-cpp-python
# 2. Télécharge un modèle .gguf (ex: Mistral-7B-Instruct quantisé) et mets
#    son chemin ci-dessous.
# Aucun appel réseau n'est fait dans les deux cas : tout tourne en local.
# ----------------------------------------------------------------------
LOCAL_LLM_MODEL_PATH = None  # ex: "/home/mathieu/modeles/mistral-7b-instruct.Q4_K_M.gguf"
LOCAL_LLM_CONTEXT_SIZE = 4096

# ----------------------------------------------------------------------
# Accès internet (recherche web)
# ----------------------------------------------------------------------
# Activé par défaut : dès que ta machine est connectée à internet,
# l'assistant peut chercher en ligne (aucune clé API requise). Aucune
# restriction de contenu ou de fréquence n'est imposée côté code — tu es
# le seul propriétaire de cette machine et de cette connexion.
ENABLE_WEB_SEARCH = True
WEB_SEARCH_TIMEOUT = 8  # secondes

# ----------------------------------------------------------------------
# Rappels
# ----------------------------------------------------------------------
REMINDER_CHECK_INTERVAL_SECONDS = 30

# ----------------------------------------------------------------------
# Mot de réveil ("Hey Kenzo")
# ----------------------------------------------------------------------
# Pas de modèle de wake-word dédié (ça demanderait d'entraîner un modèle
# spécifique à "Kenzo", ce qui n'est pas réalisable sans matériel
# d'enregistrement dédié). À la place : une détection légère via une
# transcription rapide (modèle whisper "tiny", quasi instantané) qui
# vérifie si le prénom de l'assistant a été prononcé avant de déclencher
# le traitement complet de la phrase. Fonctionne bien en pratique, un peu
# moins précis qu'un vrai modèle de wake-word entraîné.
WAKE_WORD_ENABLED = True
WAKE_WORD = ASSISTANT_NAME.lower()  # "kenzo"
WAKE_WORD_MODEL_SIZE = "tiny"

# ----------------------------------------------------------------------
# Interface graphique locale (statut visuel + saisie clavier)
# ----------------------------------------------------------------------
# Petite appli web locale (Flask), affichée uniquement sur ta machine
# (127.0.0.1) : icône animée, couleur selon l'état (écoute/parle/pause),
# et un champ de saisie pour taper une requête au lieu de parler.
GUI_ENABLED = True
GUI_HOST = "127.0.0.1"
GUI_PORT = 8420

# ----------------------------------------------------------------------
# Sécurité : mot de passe vocal pour les actions sensibles (domotique)
# ----------------------------------------------------------------------
# Si défini, l'assistant demandera cette phrase avant d'exécuter une
# commande domotique (allumer/éteindre un appareil). Laisse à None pour
# désactiver la vérification (déconseillé si tu contrôles de vrais
# appareils).
SECURITY_PASSPHRASE = None  # ex: "soleil vert"

# ----------------------------------------------------------------------
# Domotique
# ----------------------------------------------------------------------
# Deux protocoles pris en charge, configurables par appareil :
# - "mqtt"    : publie un message sur un topic (compatible Zigbee2MQTT,
#               Home Assistant, Tasmota-MQTT, etc.)
# - "http"    : appelle une URL (compatible Shelly, Tasmota HTTP, webhooks)
#
# Exemple :
# DOMOTIQUE_APPAREILS = {
#     "lumière du salon": {"type": "mqtt", "topic": "maison/salon/lumiere",
#                            "on": "ON", "off": "OFF"},
#     "prise du bureau":  {"type": "http", "url_on": "http://192.168.1.50/on",
#                            "url_off": "http://192.168.1.50/off"},
# }
DOMOTIQUE_APPAREILS = {}

MQTT_BROKER_HOST = "localhost"
MQTT_BROKER_PORT = 1883
MQTT_USERNAME = None
MQTT_PASSWORD = None

# ----------------------------------------------------------------------
# Musique locale
# ----------------------------------------------------------------------
MUSIC_DIR = os.path.join(os.path.expanduser("~"), "Musique")
MUSIC_EXTENSIONS = (".mp3", ".wav", ".flac", ".ogg", ".m4a")

# ----------------------------------------------------------------------
# Météo (Open-Meteo : gratuit, sans clé API)
# ----------------------------------------------------------------------
METEO_TIMEOUT = 8

# ----------------------------------------------------------------------
# Taux de change (Frankfurter.app : gratuit, sans clé API, données BCE)
# ----------------------------------------------------------------------
CHANGE_TIMEOUT = 8
CHANGE_DEVISE_LOCALE = "XOF"  # franc CFA — change ici si besoin

# ----------------------------------------------------------------------
# Notes vocales longues
# ----------------------------------------------------------------------
NOTE_MAX_SILENCE_MS = 1500  # silence plus long qu'une phrase normale,
                             # pour laisser le temps de réfléchir dans une note

# ----------------------------------------------------------------------
# Mode réunion
# ----------------------------------------------------------------------
REUNION_DUREE_DEFAUT_MINUTES = 15

# ----------------------------------------------------------------------
# Sauvegarde automatique de la mémoire
# ----------------------------------------------------------------------
BACKUP_ENABLED = True
BACKUP_DIR = os.path.join(DATA_DIR, "sauvegardes")
BACKUP_INTERVAL_SECONDS = 6 * 3600  # toutes les 6 heures
BACKUP_MAX_A_GARDER = 20  # ne garde que les N sauvegardes les plus récentes

# ----------------------------------------------------------------------
# Firestore (miroir cloud optionnel de la mémoire locale)
# ----------------------------------------------------------------------
# SQLite (data/memoire.db) reste la seule base requise pour que l'assistant
# fonctionne, y compris hors-ligne. Si tu places un fichier de clé de
# compte de service Firebase à FIRESTORE_SERVICE_ACCOUNT_PATH, chaque
# écriture locale (utilisateurs, faits, rappels, tâches, notes, réunions)
# est aussi recopiée vers Firestore en arrière-plan (best-effort, ne
# bloque jamais et ne fait jamais planter l'assistant si Firestore est
# injoignable ou mal configuré).
#
# Récupérer la clé : Console Firebase -> Paramètres du projet -> Comptes
# de service -> Générer une nouvelle clé privée. Place le fichier .json
# téléchargé à la racine du projet sous le nom ci-dessous (déjà ignoré par
# Git, ne jamais committer ce fichier).
FIRESTORE_ENABLED = True
FIRESTORE_SERVICE_ACCOUNT_PATH = os.path.join(BASE_DIR, "firebase_service_account.json")
FIREBASE_PROJECT_ID = "ledia-ai"

