# -*- coding: utf-8 -*-
"""
web_search.py
-------------
Accès internet complet pour l'assistant, quand une connexion est
disponible. Aucune clé API requise (utilise le point d'entrée HTML public
de DuckDuckGo). Fonctionne uniquement sur TA machine avec TA connexion :
aucun serveur intermédiaire d'Anthropic ou d'ailleurs n'est impliqué.

Fonctions :
- est_connecte()          -> vérifie s'il y a une connexion internet active
- rechercher(query)       -> renvoie une liste de résultats (titre, extrait, url)
- repondre_avec_recherche(query) -> construit une réponse parlée à partir
  des meilleurs résultats

Pas de limite de requêtes imposée côté code : tu peux chercher autant que
tu veux, aussi souvent que tu veux. La seule limite réelle est celle que
DuckDuckGo pourrait imposer en cas d'usage massif/automatisé (comme pour
n'importe quel site), donc en usage personnel normal tu n'auras aucun
souci.
"""

import socket
import requests
from bs4 import BeautifulSoup

import config

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}


def est_connecte(timeout=2) -> bool:
    """Vérifie rapidement s'il y a une connexion internet active."""
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=timeout)
        return True
    except OSError:
        return False


def rechercher(query: str, max_resultats: int = 5):
    """
    Effectue une recherche web réelle et renvoie une liste de dicts :
    [{"titre": ..., "extrait": ..., "url": ...}, ...]
    """
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers=HEADERS,
            timeout=config.WEB_SEARCH_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return {"erreur": str(e)}

    soup = BeautifulSoup(resp.text, "html.parser")
    resultats = []
    for bloc in soup.select(".result")[:max_resultats]:
        titre_el = bloc.select_one(".result__title")
        extrait_el = bloc.select_one(".result__snippet")
        url_el = bloc.select_one(".result__url")
        if not titre_el:
            continue
        resultats.append({
            "titre": titre_el.get_text(strip=True),
            "extrait": extrait_el.get_text(strip=True) if extrait_el else "",
            "url": url_el.get_text(strip=True) if url_el else "",
        })
    return resultats


def lire_page(url: str, max_caracteres: int = 2000) -> str:
    """Récupère et nettoie le texte principal d'une page web (accès complet,
    sans restriction de domaine)."""
    if not url.startswith("http"):
        url = "https://" + url
    try:
        resp = requests.get(url, headers=HEADERS, timeout=config.WEB_SEARCH_TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as e:
        return f"(impossible d'ouvrir la page : {e})"

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    texte = " ".join(soup.get_text(separator=" ").split())
    return texte[:max_caracteres]


def repondre_avec_recherche(query: str) -> str:
    """Construit une réponse orale courte à partir d'une recherche internet
    réelle. Utilisé par nlu.py quand une question demande une info
    d'actualité ou externe."""
    if not est_connecte():
        return (
            "Je ne suis pas connecté à internet en ce moment, je ne peux "
            "pas vérifier ça tout de suite."
        )

    resultats = rechercher(query, max_resultats=3)
    if isinstance(resultats, dict) and "erreur" in resultats:
        return f"J'ai eu un problème pour chercher ça en ligne : {resultats['erreur']}"

    if not resultats:
        return "Je n'ai rien trouvé de concluant sur internet pour ça."

    premier = resultats[0]
    reponse = f"D'après ce que je trouve en ligne ({premier['titre']}) : {premier['extrait']}"
    if len(resultats) > 1:
        reponse += f" (Source : {premier['url']})"
    return reponse


def resumer_sujet(query: str) -> str:
    """Cherche un sujet en ligne, ouvre le meilleur résultat, et en fait un
    résumé plus complet que le simple extrait de repondre_avec_recherche.
    Utilise le LLM local s'il est configuré (config.LOCAL_LLM_MODEL_PATH),
    sinon un résumé simple par extraction des premières phrases."""
    if not est_connecte():
        return "Je ne suis pas connecté à internet, je ne peux pas résumer ça."

    resultats = rechercher(query, max_resultats=1)
    if isinstance(resultats, dict) and "erreur" in resultats:
        return f"J'ai eu un problème pour chercher ça en ligne : {resultats['erreur']}"
    if not resultats:
        return f"Je n'ai rien trouvé sur \"{query}\"."

    page = lire_page(resultats[0]["url"], max_caracteres=4000)

    if config.LOCAL_LLM_MODEL_PATH:
        try:
            from llama_cpp import Llama
            llm = Llama(model_path=config.LOCAL_LLM_MODEL_PATH, n_ctx=config.LOCAL_LLM_CONTEXT_SIZE, verbose=False)
            prompt = (
                f"Résume ce texte en 3 phrases claires en français :\n\n{page}\n\nRésumé :"
            )
            sortie = llm(prompt, max_tokens=200, temperature=0.4)
            return sortie["choices"][0]["text"].strip()
        except Exception:
            pass  # repli silencieux sur le résumé simple ci-dessous

    # Résumé simple par extraction : les 3 premières phrases significatives.
    phrases = [p.strip() for p in page.replace("\n", " ").split(".") if len(p.strip()) > 30]
    resume = ". ".join(phrases[:3])
    if resume:
        resume += "."
    return resume or "Je n'ai pas réussi à extraire un résumé clair de cette page."
