# -*- coding: utf-8 -*-
"""
change.py
---------
Taux de change via Frankfurter.app (données officielles de la Banque
Centrale Européenne, gratuit, sans clé API). Couvre les devises
majeures ; ne couvre pas nativement le franc CFA (XOF), donc pour XOF on
passe par EUR avec la parité fixe officielle (1 EUR = 655,957 XOF, taux
fixe depuis 1999, ce n'est pas une approximation).
"""

import requests

import config

_PARITE_FIXE_EUR_XOF = 655.957


def _taux_vers_eur(devise: str) -> float:
    """Retourne combien 1 unité de `devise` vaut en EUR."""
    if devise.upper() == "EUR":
        return 1.0
    if devise.upper() == "XOF":
        return 1.0 / _PARITE_FIXE_EUR_XOF

    resp = requests.get(
        "https://api.frankfurter.app/latest",
        params={"from": devise.upper(), "to": "EUR"},
        timeout=config.CHANGE_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["rates"]["EUR"]


def convertir(montant: float, devise_source: str, devise_cible: str) -> str:
    try:
        devise_source = devise_source.upper()
        devise_cible = devise_cible.upper()

        valeur_en_eur = montant * _taux_vers_eur(devise_source)

        if devise_cible == "EUR":
            resultat = valeur_en_eur
        elif devise_cible == "XOF":
            resultat = valeur_en_eur * _PARITE_FIXE_EUR_XOF
        else:
            taux_cible_vers_eur = _taux_vers_eur(devise_cible)
            resultat = valeur_en_eur / taux_cible_vers_eur

        return f"{montant} {devise_source} valent environ {round(resultat, 2)} {devise_cible}."
    except requests.RequestException as e:
        return f"Je n'ai pas réussi à récupérer le taux de change : {e}"
    except KeyError:
        return f"Je ne reconnais pas la devise \"{devise_source}\" ou \"{devise_cible}\"."


def taux_du_jour(devise: str = None) -> str:
    devise = (devise or config.CHANGE_DEVISE_LOCALE).upper()
    return convertir(1, "USD", devise)
