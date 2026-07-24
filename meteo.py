# -*- coding: utf-8 -*-
"""
meteo.py
--------
Météo via Open-Meteo (service public gratuit, aucune clé API requise,
aucune limite d'usage personnel). Géocodage du nom de ville inclus (même
service, même absence de clé).
"""

import requests

import config

_CODES_METEO = {
    0: "ciel dégagé", 1: "plutôt dégagé", 2: "partiellement nuageux", 3: "couvert",
    45: "brouillard", 48: "brouillard givrant",
    51: "bruine légère", 53: "bruine modérée", 55: "bruine dense",
    61: "pluie légère", 63: "pluie modérée", 65: "forte pluie",
    71: "neige légère", 73: "neige modérée", 75: "forte neige",
    80: "averses légères", 81: "averses modérées", 82: "fortes averses",
    95: "orage", 96: "orage avec grêle", 99: "orage violent avec grêle",
}


def _geocoder(ville: str):
    resp = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": ville, "count": 1, "language": "fr"},
        timeout=config.METEO_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    resultats = data.get("results")
    if not resultats:
        return None
    r = resultats[0]
    return r["latitude"], r["longitude"], r.get("name", ville)


def obtenir_meteo(ville: str) -> str:
    try:
        coords = _geocoder(ville)
        if coords is None:
            return f"Je ne trouve pas la ville \"{ville}\"."
        lat, lon, nom_trouve = coords

        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,weather_code,relative_humidity_2m",
                "timezone": "auto",
            },
            timeout=config.METEO_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        courant = data["current"]
        temp = round(courant["temperature_2m"])
        humidite = round(courant["relative_humidity_2m"])
        description = _CODES_METEO.get(courant["weather_code"], "conditions inconnues")

        return f"À {nom_trouve}, il fait {temp} degrés, {description}, avec {humidite}% d'humidité."
    except requests.RequestException as e:
        return f"Je n'ai pas réussi à récupérer la météo : {e}"
