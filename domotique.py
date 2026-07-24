# -*- coding: utf-8 -*-
"""
domotique.py
------------
Contrôle d'appareils connectés, configurés dans config.DOMOTIQUE_APPAREILS.
Deux protocoles : MQTT (Zigbee2MQTT, Home Assistant...) ou HTTP (Shelly,
Tasmota, webhooks). Aucun cloud tiers : MQTT parle à TON broker local,
HTTP parle directement à TES appareils sur ton réseau.

Si config.SECURITY_PASSPHRASE est défini, toute action ici doit être
confirmée avec cette phrase (vérifiée dans nlu.py avant d'appeler ce
module).
"""

import requests

import config

_mqtt_client = None


def _get_mqtt_client():
    global _mqtt_client
    if _mqtt_client is None:
        import paho.mqtt.client as mqtt
        _mqtt_client = mqtt.Client()
        if config.MQTT_USERNAME:
            _mqtt_client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        _mqtt_client.connect(config.MQTT_BROKER_HOST, config.MQTT_BROKER_PORT, keepalive=30)
        _mqtt_client.loop_start()
    return _mqtt_client


def lister_appareils():
    return list(config.DOMOTIQUE_APPAREILS.keys())


def _trouver_appareil(nom_demande: str):
    nom_demande = nom_demande.strip().lower()
    for nom, cfg in config.DOMOTIQUE_APPAREILS.items():
        if nom.lower() in nom_demande or nom_demande in nom.lower():
            return nom, cfg
    return None, None


def controler(nom_demande: str, allumer: bool) -> str:
    if not config.DOMOTIQUE_APPAREILS:
        return (
            "Je n'ai aucun appareil configuré. Ajoute-les dans "
            "config.DOMOTIQUE_APPAREILS (voir le README, section domotique)."
        )

    nom, cfg = _trouver_appareil(nom_demande)
    if cfg is None:
        appareils = ", ".join(lister_appareils())
        return f"Je ne connais pas d'appareil correspondant à \"{nom_demande}\". Les appareils configurés sont : {appareils}."

    try:
        if cfg["type"] == "mqtt":
            client = _get_mqtt_client()
            valeur = cfg["on"] if allumer else cfg["off"]
            client.publish(cfg["topic"], valeur)
        elif cfg["type"] == "http":
            url = cfg["url_on"] if allumer else cfg["url_off"]
            requests.get(url, timeout=5)
        else:
            return f"Type d'appareil inconnu pour \"{nom}\" : {cfg['type']}."
    except Exception as e:
        return f"Je n'ai pas réussi à contacter {nom} : {e}"

    action = "allumé" if allumer else "éteint"
    return f"C'est fait, {nom} est {action}."
