# -*- coding: utf-8 -*-
"""
assistant.py
------------
Boucle principale : écoute -> (mot de réveil) -> identifie qui parle (ou
propose d'enregistrer une nouvelle voix) -> transcrit -> comprend/répond
-> parle -> mémorise.

C'est le fichier qui relie tous les modules entre eux.
"""

import re

import config
import db
import audio_io
import stt
import tts
import nlu
import scheduler
import backup
import speaker_id
import wake_word
import reunion
import state

try:
    import gui_server
except ImportError:
    gui_server = None

# État global de pause : quand activé (commande vocale "silence"/"pause"),
# l'assistant continue de capter l'audio (pour pouvoir entendre "reprends")
# mais n'identifie personne, ne transcrit rien d'autre et ne répond à rien
# tant qu'on ne lui a pas redemandé de reprendre.
_en_pause = False

RE_PAUSE = re.compile(r"^(silence|pause)\b", re.IGNORECASE)
RE_REPRENDS = re.compile(r"^(reprends|continue|je suis l[àa])\b", re.IGNORECASE)
RE_REUNION = re.compile(r"(démarre|demarre|lance)\s+(une réunion|le mode réunion|la réunion)", re.IGNORECASE)
RE_RESUME_REUNION = re.compile(r"résume la (dernière |derniere )?réunion", re.IGNORECASE)


def _gerer_voix_inconnue() -> int:
    """
    Déclenché quand aucune voix connue ne correspond assez bien. Demande le
    prénom à voix haute, ré-écoute la réponse, transcrit, et enregistre la
    nouvelle personne avec l'empreinte vocale de CETTE MÊME phrase.
    """
    tts.speak(
        "Je ne reconnais pas ta voix. Comment tu t'appelles, pour que je "
        "puisse te reconnaître la prochaine fois ?"
    )
    audio_reponse = audio_io.listen_for_utterance()
    texte_reponse = stt.transcribe(audio_reponse)

    nom = texte_reponse.strip()
    for prefixe in ["je m'appelle", "je m appelle", "moi c'est", "moi c est", "c'est", "c est"]:
        if nom.lower().startswith(prefixe):
            nom = nom[len(prefixe):].strip()
            break
    nom = nom.strip(" .!?").capitalize() or "Ami"

    embedding = speaker_id.compute_embedding(audio_reponse)
    user_id = speaker_id.enroll_new_speaker(nom, embedding)

    tts.speak(f"Enchanté {nom}, je m'en souviendrai !")
    return user_id


def _parler(texte_reponse: str):
    state.set_statut("speaking")
    tts.speak(texte_reponse)
    state.set_statut("listening" if not _en_pause else "paused")


def traiter_un_echange():
    """Un cycle complet : écoute une phrase, identifie, répond."""
    global _en_pause

    state.set_statut("paused" if _en_pause else "listening")
    audio = audio_io.listen_for_utterance()

    if _en_pause:
        texte = stt.transcribe(audio)
        if texte and RE_REPRENDS.match(texte.strip()):
            _en_pause = False
            _parler("Je t'écoute de nouveau.")
        return

    # Mot de réveil : si activé, on vérifie rapidement que "Kenzo" a bien
    # été prononcé avant de faire tout le traitement (identification,
    # transcription complète, etc.).
    if config.WAKE_WORD_ENABLED and not wake_word.contient_mot_de_reveil(audio):
        return

    embedding = speaker_id.compute_embedding(audio)
    user_id, nom, score = speaker_id.identify_speaker(embedding)
    state.set_utilisateur_courant(nom)

    if user_id is None:
        user_id = _gerer_voix_inconnue()
        return

    texte = stt.transcribe(audio)
    if not texte:
        return

    if RE_PAUSE.match(texte.strip()):
        _en_pause = True
        _parler("D'accord, silence. Dis \"reprends\" quand tu veux que je réécoute.")
        return

    if RE_REUNION.search(texte):
        _parler(f"Je lance le mode réunion pour {config.REUNION_DUREE_DEFAUT_MINUTES} minutes. Je t'écoute.")
        resultat = reunion.enregistrer_et_resumer(user_id)
        db.log_conversation(user_id, "assistant", resultat["resume"])
        _parler("Réunion terminée. " + resultat["resume"])
        return

    if RE_RESUME_REUNION.search(texte):
        derniere = db.get_derniere_reunion(user_id)
        if derniere:
            _parler(derniere["resume"])
        else:
            _parler("Je n'ai enregistré aucune réunion pour l'instant.")
        return

    db.log_conversation(user_id, "utilisateur", texte)
    reponse = nlu.repondre(user_id, texte)
    db.log_conversation(user_id, "assistant", reponse)
    state.set_echange(texte, reponse)
    _parler(reponse)


def run():
    db.init_db()
    print(f"=== {config.ASSISTANT_NAME} est à l'écoute (Ctrl+C pour arrêter) ===")
    stop_scheduler = scheduler.start_scheduler()
    stop_backup = backup.start_backup()
    if config.GUI_ENABLED and gui_server is not None:
        gui_server.start_gui_server()
        print(f"Interface locale disponible sur http://{config.GUI_HOST}:{config.GUI_PORT}")

    try:
        while True:
            try:
                traiter_un_echange()
            except Exception as e:
                # On ne veut jamais que l'assistant plante et s'arrête pour
                # une erreur ponctuelle (bruit, micro coupé, etc.).
                print(f"[erreur récupérée] {e}")
    except KeyboardInterrupt:
        print("\nArrêt demandé.")
    finally:
        stop_scheduler.set()
        stop_backup.set()


if __name__ == "__main__":
    run()
