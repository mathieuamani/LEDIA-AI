# -*- coding: utf-8 -*-
"""
nlu.py
------
Le "cerveau" conversationnel. Deux couches :

1. Moteur de règles (toujours actif, aucune dépendance lourde) : reconnaît
   de nombreuses intentions par mots-clés/regex — mémoire, rappels,
   recherche internet, domotique, musique, météo, taux de change, listes
   de courses/tâches, notes vocales, résumé de page web.

2. LLM local optionnel (si config.LOCAL_LLM_MODEL_PATH est défini) : pour
   toutes les phrases qui ne correspondent à aucune règle, on peut router
   vers un modèle local via llama-cpp-python. Complètement optionnel et
   100% local (pas d'API distante).

C'est le fichier à enrichir en premier si tu veux ajouter de nouvelles
capacités.
"""

import re
import datetime as dt

import dateparser

import config
import db
import web_search
import domotique
import musique
import meteo
import change

_llm = None

# Actions domotiques en attente de confirmation par mot de passe, par
# utilisateur : {user_id: (nom_appareil_demande, allumer_bool)}
_actions_en_attente = {}


def _get_llm():
    global _llm
    if _llm is None and config.LOCAL_LLM_MODEL_PATH:
        from llama_cpp import Llama
        _llm = Llama(
            model_path=config.LOCAL_LLM_MODEL_PATH,
            n_ctx=config.LOCAL_LLM_CONTEXT_SIZE,
            verbose=False,
        )
    return _llm


# ------------------------------------------------------------------
# Règles — mémoire et rappels
# ------------------------------------------------------------------
RE_RETIENS = re.compile(r"^retiens que (.+)", re.IGNORECASE)
RE_RAPPEL = re.compile(r"rappelle[- ]moi d(?:e |')(.+)", re.IGNORECASE)
JOURS_SEMAINE = {
    "lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3,
    "vendredi": 4, "samedi": 5, "dimanche": 6,
}


def _parser_heure_simple(texte: str):
    """Extrait une heure:minute directement par regex (ex: 'à 9h', '18h30'),
    plus fiable que dateparser pour une heure isolée sans date : dateparser
    interprète parfois 'Xh' comme une durée relative ('dans X heures') au
    lieu d'une heure fixe du jour."""
    m = re.search(r"(\d{1,2})\s*h\s*(\d{2})?", texte, re.IGNORECASE)
    if not m:
        return None
    heure = int(m.group(1))
    minute = int(m.group(2)) if m.group(2) else 0
    if 0 <= heure <= 23 and 0 <= minute <= 59:
        return heure, minute
    return None
RE_SOUVIENS = re.compile(r"souviens.*(de|que) (.+)\??$", re.IGNORECASE)
RE_LISTE_RAPPELS = re.compile(r"(mes rappels|quels sont mes rappels|qu'est[- ]ce que j'ai à faire)", re.IGNORECASE)
RE_QUI_ES_TU = re.compile(r"(qui es[- ]tu|tu es qui|comment tu t'appelles)", re.IGNORECASE)
RE_SALUTATION = re.compile(r"^(salut|bonjour|coucou|hello|yo)\b", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — internet
# ------------------------------------------------------------------
RE_RECHERCHE_WEB = re.compile(r"^(cherche|recherche|regarde)( sur internet| en ligne)? (.+)", re.IGNORECASE)
RE_RESUME_WEB = re.compile(r"^résume[- ]moi (.+)", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — domotique
# ------------------------------------------------------------------
RE_DOMOTIQUE_ON = re.compile(r"^(allume|active|ouvre)\s+(la |le |l')?(.+)", re.IGNORECASE)
RE_DOMOTIQUE_OFF = re.compile(r"^(éteins|eteins|coupe|désactive|desactive|ferme)\s+(la |le |l')?(.+)", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — musique
# ------------------------------------------------------------------
RE_MUSIQUE_JOUE = re.compile(r"^(joue|mets)(?: de la musique| une chanson)?\s*(.*)$", re.IGNORECASE)
RE_MUSIQUE_STOP = re.compile(r"^(arrête|arrete|stoppe|coupe) la musique", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — météo
# ------------------------------------------------------------------
RE_METEO = re.compile(r"(?:météo|meteo|quel temps fait[- ]il)\s*(?:à|a|pour|de)?\s*(.+)?", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — taux de change
# ------------------------------------------------------------------
RE_CONVERTIR = re.compile(r"convertis?\s+(\d+[.,]?\d*)\s*(\w+)\s+en\s+(\w+)", re.IGNORECASE)
RE_COURS = re.compile(r"(cours du dollar|taux de change)(?:\s+en\s+(\w+))?", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — listes de courses / tâches
# ------------------------------------------------------------------
RE_COURSES_AJOUTE = re.compile(r"ajoute (.+?) à ma liste de courses", re.IGNORECASE)
RE_COURSES_LISTE = re.compile(r"(ma liste de courses|qu'est[- ]ce qu'il y a sur ma liste)", re.IGNORECASE)
RE_COURSES_VIDE = re.compile(r"vide ma liste de courses", re.IGNORECASE)

# ------------------------------------------------------------------
# Règles — notes vocales
# ------------------------------------------------------------------
RE_NOTE_PRENDS = re.compile(r"^prends note(?: que)? (.+)", re.IGNORECASE)
RE_NOTES_LISTE = re.compile(r"(mes notes|lis mes notes)", re.IGNORECASE)


def _extraire_cle_valeur(texte_fait: str):
    m = re.split(r"\b(est|sont|c'est|c est)\b", texte_fait, maxsplit=1, flags=re.IGNORECASE)
    if len(m) >= 3:
        return m[0].strip(), m[2].strip()
    return texte_fait.strip(), ""


def _traiter_rappel(user_id, texte: str) -> str:
    match = RE_RAPPEL.search(texte)
    if not match:
        return None
    reste = match.group(1).strip()
    reste_low = reste.lower()

    # --- Cas 1 : récurrence hebdomadaire ("chaque lundi", "tous les mardis") ---
    for nom_jour, index_jour in JOURS_SEMAINE.items():
        m_jour = re.search(rf"(chaque|tous les) {nom_jour}s?\b", reste_low)
        if m_jour:
            quoi = reste[:m_jour.start()].strip(" ,")
            apres = reste[m_jour.end():].strip()
            heure_minute = _parser_heure_simple(apres) if apres else None
            heure, minute = heure_minute if heure_minute else (9, 0)

            aujourdhui = dt.datetime.now()
            jours_a_ajouter = (index_jour - aujourdhui.weekday()) % 7
            date_cible = (aujourdhui + dt.timedelta(days=jours_a_ajouter)).replace(
                hour=heure, minute=minute, second=0, microsecond=0
            )
            if jours_a_ajouter == 0 and date_cible <= aujourdhui:
                date_cible += dt.timedelta(days=7)

            db.add_reminder(user_id, quoi, date_cible.timestamp(), 7 * 86400)
            heure_txt = date_cible.strftime("%H:%M")
            return f"C'est noté, je te rappellerai de {quoi} tous les {nom_jour}s à {heure_txt}."

    # --- Cas 2 : récurrence "tous les N jours" ---
    m_n_jours = re.search(r"tous les (\d+) jours?", reste_low)
    if m_n_jours:
        quoi = reste[:m_n_jours.start()].strip(" ,")
        apres = reste[m_n_jours.end():].strip()
        date_cible = dateparser.parse(apres, languages=["fr"], settings={"PREFER_DATES_FROM": "future"}) if apres else None
        date_cible = date_cible or dt.datetime.now()
        recurring = int(m_n_jours.group(1)) * 86400
        db.add_reminder(user_id, quoi, date_cible.timestamp(), recurring)
        return f"C'est noté, je te rappellerai de {quoi} tous les {m_n_jours.group(1)} jours."

    # --- Cas 3 : récurrence quotidienne ("chaque jour", "tous les jours") ---
    m_quotidien = re.search(r"(chaque jour|tous les jours|quotidien(?:nement)?)\b", reste_low)
    if m_quotidien:
        quoi = reste[:m_quotidien.start()].strip(" ,")
        apres = reste[m_quotidien.end():].strip()
        heure_minute = _parser_heure_simple(apres) if apres else None
        heure, minute = heure_minute if heure_minute else (9, 0)
        date_cible = dt.datetime.now().replace(hour=heure, minute=minute, second=0, microsecond=0)
        if date_cible <= dt.datetime.now():
            date_cible += dt.timedelta(days=1)
        db.add_reminder(user_id, quoi, date_cible.timestamp(), 86400)
        heure_txt = date_cible.strftime("%H:%M")
        return f"C'est noté, je te rappellerai de {quoi} tous les jours à {heure_txt}."

    # --- Cas 4 : rappel ponctuel (pas de récurrence détectée) ---
    m_stop = re.search(r"\b(à \d|dans \d|ce soir|demain|après[- ]demain)", reste_low)
    if not m_stop:
        return (
            f"J'ai compris qu'il faut te rappeler de quelque chose, mais je n'ai "
            f"pas compris quand. Tu peux redire l'heure ou la date ?"
        )
    quoi = reste[:m_stop.start()].strip(" ,")
    quand_brut = reste[m_stop.start():].strip()

    date_cible = dateparser.parse(quand_brut, languages=["fr"], settings={"PREFER_DATES_FROM": "future"})
    if date_cible is None:
        return (
            f"J'ai compris qu'il faut te rappeler de \"{quoi}\", mais je n'ai "
            f"pas compris quand exactement. Tu peux redire l'heure ou la date ?"
        )

    db.add_reminder(user_id, quoi, date_cible.timestamp(), 0)
    heure_txt = date_cible.strftime("%H:%M le %d/%m")
    return f"C'est noté, je te rappellerai de {quoi} à {heure_txt}."


def _traiter_liste_rappels(user_id) -> str:
    rappels = db.list_reminders(user_id)
    if not rappels:
        return "Tu n'as aucun rappel en attente."
    lignes = [
        f"- {r['texte']} ({dt.datetime.fromtimestamp(r['due_timestamp']).strftime('%d/%m à %H:%M')})"
        for r in rappels
    ]
    return "Voici tes rappels :\n" + "\n".join(lignes)


def _construire_contexte_llm(user_id, texte_utilisateur):
    nom = db.get_user_by_id(user_id)
    nom = nom["name"] if nom else "cette personne"
    faits = db.get_all_facts(user_id)
    faits_txt = "\n".join(f"- {c}: {v}" for c, v in faits) or "(aucun fait connu pour l'instant)"
    historique = db.get_recent_conversation(user_id, limit=6)
    hist_txt = "\n".join(f"{h['role']}: {h['contenu']}" for h in historique)
    return (
        f"{config.PERSONALITY_PROMPT}\n\n"
        f"Tu parles avec {nom}. Faits connus sur cette personne :\n{faits_txt}\n\n"
        f"Historique récent :\n{hist_txt}\n\n"
        f"{nom}: {texte_utilisateur}\n{config.ASSISTANT_NAME}:"
    )


def repondre(user_id, texte_utilisateur: str) -> str:
    """Point d'entrée principal : renvoie la réponse texte de l'assistant."""
    texte = texte_utilisateur.strip()
    if not texte:
        return "Je n'ai pas bien entendu, tu peux répéter ?"
    t = texte.lower()

    # 0. Confirmation d'une action domotique en attente (mot de passe)
    if user_id in _actions_en_attente:
        nom_appareil, allumer = _actions_en_attente.pop(user_id)
        if texte.strip().lower() == (config.SECURITY_PASSPHRASE or "").lower():
            return domotique.controler(nom_appareil, allumer)
        return "Mot de passe incorrect, j'annule cette action."

    # 1. Salutation
    if RE_SALUTATION.search(texte):
        nom = db.get_user_by_id(user_id)
        nom = nom["name"] if nom else ""
        return f"Salut {nom} ! Je t'écoute."

    # 2. Identité
    if RE_QUI_ES_TU.search(texte):
        return f"Je suis {config.ASSISTANT_NAME}, ton assistant personnel."

    # 3. Mémoriser un fait
    m = RE_RETIENS.match(texte)
    if m:
        cle, valeur = _extraire_cle_valeur(m.group(1))
        if valeur:
            db.add_fact(user_id, cle, valeur)
            return f"C'est noté : {cle} {valeur}."
        db.add_fact(user_id, cle, m.group(1))
        return "D'accord, je m'en souviendrai."

    # 4. Rappels (création)
    reponse_rappel = _traiter_rappel(user_id, texte)
    if reponse_rappel:
        return reponse_rappel

    # 5. Rappeler un fait mémorisé
    m = RE_SOUVIENS.search(texte)
    if m:
        cle = m.group(2).strip().rstrip("?")
        valeur = db.get_fact(user_id, cle)
        return f"Oui : {cle} {valeur}." if valeur else f"Non, je n'ai rien noté sur \"{cle}\"."

    # 6. Rappels (liste)
    if RE_LISTE_RAPPELS.search(texte):
        return _traiter_liste_rappels(user_id)

    # 7. Domotique — allumer
    m = RE_DOMOTIQUE_ON.match(texte)
    if m and config.DOMOTIQUE_APPAREILS:
        nom_appareil = m.group(3).strip()
        if config.SECURITY_PASSPHRASE:
            _actions_en_attente[user_id] = (nom_appareil, True)
            return "Dis le mot de passe pour confirmer."
        return domotique.controler(nom_appareil, True)

    # 8. Domotique — éteindre
    m = RE_DOMOTIQUE_OFF.match(texte)
    if m and config.DOMOTIQUE_APPAREILS:
        nom_appareil = m.group(3).strip()
        if config.SECURITY_PASSPHRASE:
            _actions_en_attente[user_id] = (nom_appareil, False)
            return "Dis le mot de passe pour confirmer."
        return domotique.controler(nom_appareil, False)

    # 9. Musique — stop (vérifié avant "joue" pour éviter les conflits)
    if RE_MUSIQUE_STOP.match(texte):
        musique.arreter()
        return "Musique arrêtée."

    # 10. Musique — jouer
    m = RE_MUSIQUE_JOUE.match(texte)
    if m and ("musique" in t or "chanson" in t or "morceau" in t or m.group(2).strip()):
        titre = m.group(2).strip() or None
        return musique.jouer(titre)

    # 11. Météo
    m = RE_METEO.search(texte)
    if m:
        ville = (m.group(1) or "").strip().rstrip("?")
        if not ville:
            return "Pour quelle ville veux-tu la météo ?"
        return meteo.obtenir_meteo(ville)

    # 12. Taux de change — conversion explicite
    m = RE_CONVERTIR.search(texte)
    if m:
        montant = float(m.group(1).replace(",", "."))
        return change.convertir(montant, m.group(2), m.group(3))

    # 13. Taux de change — cours du jour
    m = RE_COURS.search(texte)
    if m:
        devise_cible = m.group(2) or config.CHANGE_DEVISE_LOCALE
        return change.taux_du_jour(devise_cible)

    # 14. Liste de courses — ajouter
    m = RE_COURSES_AJOUTE.search(texte)
    if m:
        db.add_tache(user_id, m.group(1).strip(), liste="courses")
        return f"J'ai ajouté {m.group(1).strip()} à ta liste de courses."

    # 15. Liste de courses — vider
    if RE_COURSES_VIDE.search(texte):
        db.vider_liste(user_id, liste="courses")
        return "Ta liste de courses est vide."

    # 16. Liste de courses — lister
    if RE_COURSES_LISTE.search(texte):
        items = db.list_taches(user_id, liste="courses")
        if not items:
            return "Ta liste de courses est vide."
        return "Sur ta liste de courses : " + ", ".join(i["texte"] for i in items)

    # 17. Notes vocales — prendre note
    m = RE_NOTE_PRENDS.match(texte)
    if m:
        db.add_note(user_id, m.group(1).strip())
        return "C'est noté dans tes notes."

    # 18. Notes vocales — lister
    if RE_NOTES_LISTE.search(texte):
        notes = db.list_notes(user_id, limit=5)
        if not notes:
            return "Tu n'as aucune note enregistrée."
        lignes = [
            f"- {dt.datetime.fromtimestamp(n['created_at']).strftime('%d/%m')} : {n['contenu']}"
            for n in notes
        ]
        return "Tes dernières notes :\n" + "\n".join(lignes)

    # 19. Résumé d'un sujet trouvé en ligne
    m = RE_RESUME_WEB.match(texte)
    if m and config.ENABLE_WEB_SEARCH:
        return web_search.resumer_sujet(m.group(1))

    # 20. Recherche internet explicite
    m = RE_RECHERCHE_WEB.match(texte)
    if m and config.ENABLE_WEB_SEARCH:
        return web_search.repondre_avec_recherche(m.group(3))

    # 21. Repli : LLM local si configuré, sinon recherche internet
    # automatique si activée, sinon réponse générique honnête.
    llm = _get_llm()
    if llm is not None:
        prompt = _construire_contexte_llm(user_id, texte)
        sortie = llm(
            prompt,
            max_tokens=200,
            stop=[f"\n{db.get_user_by_id(user_id)['name']}:", "\nutilisateur:"],
            temperature=0.7,
        )
        return sortie["choices"][0]["text"].strip()

    if config.ENABLE_WEB_SEARCH and web_search.est_connecte():
        return web_search.repondre_avec_recherche(texte)

    return (
        "Je n'ai pas encore de règle pour ça, et aucun modèle de langage "
        "local ni accès internet n'est disponible actuellement. Tu peux "
        "m'apprendre une nouvelle réponse dans nlu.py, activer "
        "ENABLE_WEB_SEARCH dans config.py, ou configurer LOCAL_LLM_MODEL_PATH."
    )
