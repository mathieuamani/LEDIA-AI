# -*- coding: utf-8 -*-
"""
gui_server.py
-------------
Petite appli web locale (Flask), accessible uniquement depuis TA machine
(127.0.0.1 par défaut — pas exposée sur le réseau). Affiche l'icône
animée avec ses couleurs selon l'état (écoute/parle/pause), et permet de
taper une requête au lieu de parler (elle est alors traitée exactement
comme une phrase dite à voix haute, puis Kenzo répond à voix haute).

Lancée automatiquement par assistant.py si config.GUI_ENABLED est vrai.
"""

import threading

from flask import Flask, jsonify, render_template, request

import config
import db
import nlu
import tts
import state

app = Flask(__name__, template_folder="gui_templates")

_utilisateur_web_id = None


def _get_utilisateur_web():
    """Utilisateur générique pour les requêtes tapées depuis l'interface
    web (pas d'identification vocale possible ici puisqu'il n'y a pas de
    micro côté serveur pour cette requête précise)."""
    global _utilisateur_web_id
    if _utilisateur_web_id is not None:
        return _utilisateur_web_id

    utilisateurs = db.get_all_users()
    if utilisateurs:
        _utilisateur_web_id = utilisateurs[0]["id"]
    else:
        import numpy as np
        _utilisateur_web_id = db.add_user("Interface web", np.zeros(256, dtype="float32"))
    return _utilisateur_web_id


@app.route("/")
def index():
    return render_template("index.html", assistant_name=config.ASSISTANT_NAME)


@app.route("/api/state")
def api_state():
    return jsonify(state.get_snapshot())


@app.route("/api/say", methods=["POST"])
def api_say():
    texte = (request.json or {}).get("texte", "").strip()
    if not texte:
        return jsonify({"reponse": ""})

    user_id = _get_utilisateur_web()
    db.log_conversation(user_id, "utilisateur", texte)
    reponse = nlu.repondre(user_id, texte)
    db.log_conversation(user_id, "assistant", reponse)
    state.set_echange(texte, reponse)

    state.set_statut("speaking")
    tts.speak(reponse)
    state.set_statut("idle")

    return jsonify({"reponse": reponse})


def _lancer():
    app.run(host=config.GUI_HOST, port=config.GUI_PORT, debug=False, use_reloader=False)


def start_gui_server():
    thread = threading.Thread(target=_lancer, daemon=True)
    thread.start()
    return thread
