# Kenzo — Assistant IA personnel local (100% hors-ligne)

Un assistant vocal qui reconnaît ta voix, retient ce que tu lui dis, gère
tes rappels, et fonctionne **entièrement en local** — aucune API cloud,
aucune donnée envoyée à qui que ce soit. Le code est à toi, modifiable
librement.

## Ce qu'il sait faire aujourd'hui

- Écoute en continu et détecte automatiquement quand quelqu'un parle (VAD).
- Identifie **qui** parle par empreinte vocale (resemblyzer). Si la voix est
  inconnue, il demande directement le prénom et enregistre la nouvelle
  personne — **multi-utilisateurs dès le départ**, comme demandé.
- Transcrit la voix en texte en français (faster-whisper, hors-ligne après
  le premier téléchargement du modèle).
- Retient des faits ("retiens que mon anniversaire est le 12 mars") et les
  rappelle plus tard ("est-ce que tu te souviens de mon anniversaire ?").
- Crée des rappels ponctuels ou quotidiens ("rappelle-moi d'appeler le
  client à 18h", "rappelle-moi de boire de l'eau chaque jour à 10h") et les
  annonce à voix haute au bon moment.
- Se met en pause sur commande vocale ("silence" ou "pause") sans arrêter
  le programme : il continue d'écouter juste assez pour détecter "reprends"
  et réactiver la conversation.
- Se réveille sur son prénom ("Kenzo") avant de traiter une phrase, pour
  éviter qu'il ne réagisse à n'importe quelle conversation ambiante.
- Contrôle des appareils connectés (lumières, prises) via MQTT ou HTTP,
  avec confirmation par mot de passe optionnelle pour les actions
  sensibles.
- Joue de la musique locale ("joue de la musique", "joue tel morceau").
- Donne la météo de n'importe quelle ville dans le monde (gratuit, sans
  clé API).
- Convertit des devises et donne le cours du jour, y compris le franc CFA
  (gratuit, sans clé API).
- Gère une liste de courses/tâches ("ajoute du lait à ma liste de
  courses", "ma liste de courses", "vide ma liste de courses").
- Prend des notes vocales longues et les relit sur demande.
- Résume une page web trouvée en ligne, pas seulement un extrait.
- Mode réunion : enregistre, transcrit intégralement et résume une
  conversation (utile pour une réunion ou un cours).
- Une interface graphique locale minimaliste (icône animée + clavier à la
  demande), accessible depuis ton navigateur sur ta propre machine.
- Sauvegarde automatiquement sa mémoire toutes les quelques heures, avec
  rotation des anciennes sauvegardes.
- Moyenne plusieurs empreintes vocales par personne pour une
  reconnaissance plus fiable (ré-enrôle la même personne plusieurs fois
  avec `python main.py enroll "Nom"`).
- Répond à voix haute (Piper, hors-ligne).
- Toute la mémoire vit dans un seul fichier `data/memoire.db` (SQLite) que
  tu peux ouvrir, sauvegarder, copier sur un autre PC.

## Configurer les nouvelles fonctionnalités

Tout se règle dans `config.py`, section par section :

- **Domotique** : remplis `DOMOTIQUE_APPAREILS` avec tes appareils (MQTT
  ou HTTP), et éventuellement `SECURITY_PASSPHRASE` pour exiger une
  confirmation orale avant chaque action.
- **Musique** : `MUSIC_DIR` doit pointer vers ton dossier de musique.
  Sous Linux, installe un lecteur en ligne de commande (`ffmpeg` pour
  `ffplay`, ou `vlc`, ou `mpg123`).
- **Météo et taux de change** : rien à configurer, ça fonctionne dès que
  tu es connecté à internet (services publics gratuits, sans clé API).
  `CHANGE_DEVISE_LOCALE` définit ta devise par défaut (XOF par défaut).
- **Mot de réveil** : `WAKE_WORD_ENABLED` (mets à `False` pour désactiver
  et revenir à une écoute directe sans prénom à dire).
- **Interface graphique** : `GUI_ENABLED` et `GUI_PORT`. Une fois
  l'assistant lancé (`python main.py run`), ouvre
  `http://127.0.0.1:8420` dans ton navigateur.
- **Sauvegardes** : `BACKUP_DIR`, `BACKUP_INTERVAL_SECONDS`,
  `BACKUP_MAX_A_GARDER`.
- **Miroir Firestore (optionnel)** : `FIRESTORE_ENABLED`. SQLite reste la
  seule base requise ; si tu places une clé de compte de service Firebase
  dans `firebase_service_account.json` (racine du projet, jamais commité),
  chaque écriture locale est aussi recopiée vers Firestore en arrière-plan
  (voir section dédiée ci-dessous).

## Voix naturelle (Piper)

Par défaut, l'assistant utilise **Piper**, un moteur de synthèse vocale
neuronal léger qui tourne bien sur CPU et sonne beaucoup plus naturel et
fluide qu'une voix système classique — toujours 100% hors-ligne, sans
API.

1. `pip install piper-tts` (déjà dans `requirements.txt`)
2. Télécharge une voix française (fichiers `.onnx` + `.onnx.json`) depuis
   le dépôt public Hugging Face `rhasspy/piper-voices`, dossier `fr/fr_FR/`.
   Voix conseillée pour une intonation chaleureuse et amicale :
   `fr_FR-siwis-medium` (voix féminine) ou `fr_FR-upmc-medium` (choix
   masculin/féminin selon le speaker). Qualité "medium" = bon compromis
   vitesse/qualité sur CPU ; "high" sonne encore mieux mais est plus lourd.
3. Place les deux fichiers téléchargés dans `data/voices/` (crée le
   dossier), avec le nom exact attendu dans `config.py`
   (`PIPER_MODEL_PATH`).
4. Ajuste si besoin `PIPER_LENGTH_SCALE` (débit), `PIPER_NOISE_SCALE` et
   `PIPER_NOISE_W` (variation d'intonation) dans `config.py` pour affiner
   le ton.

Si le modèle n'est pas trouvé, l'assistant bascule automatiquement sur
`pyttsx3` (voix système, plus robotique) sans planter — tu peux tester
tout de suite sans attendre le téléchargement, puis passer à la voix
naturelle quand tu es prêt.

## Ce qu'il NE fait PAS encore (honnêteté avant tout)

Je préfère être clair plutôt que de te vendre du rêve :

- **Le mot de réveil n'est pas un vrai modèle entraîné** : c'est une
  transcription rapide (whisper "tiny") qui vérifie si "Kenzo" a été
  prononcé. Ça marche bien en pratique mais c'est moins précis qu'un
  modèle dédié (openWakeWord, Porcupine). Désactivable dans `config.py`
  si ça te gêne plus qu'autre chose.
- **La compréhension du langage est un moteur de règles**, pas un vrai LLM.
  Il comprend bien toutes les intentions prévues (retenir, rappeler,
  courses, notes, météo, domotique, musique, change...) mais pas une
  conversation totalement libre en dehors de ça. J'ai prévu un point de
  branchement pour un LLM local (voir plus bas) si tu veux une vraie
  conversation naturelle façon ChatGPT, toujours 100% en local.
- **La qualité de l'identification vocale dépend de ton micro et de la
  qualité de l'enrôlement.** Le seuil est réglable dans `config.py`
  (`SPEAKER_SIMILARITY_THRESHOLD`). Ré-enrôle plusieurs fois la même
  personne pour améliorer la fiabilité (moyenne des empreintes).
- **La domotique ne fonctionne que si tu la configures** : `config.py`
  attend que tu listes tes appareils avec leur protocole (MQTT ou HTTP).
  Sans configuration, l'assistant te le dira clairement plutôt que
  d'échouer silencieusement.
- **La musique locale nécessite un lecteur en ligne de commande installé**
  (ffplay/vlc/mpg123 sous Linux) et un dossier `MUSIC_DIR` correctement
  configuré.
- **Le résumé de réunion sans LLM local est simpliste** (extraction des
  phrases les plus longues, pas une vraie compréhension). Configure
  `LOCAL_LLM_MODEL_PATH` pour un résumé nettement meilleur.
- **L'interface graphique est volontairement minimaliste** : une icône,
  un clavier à la demande. Elle affiche l'état réel de l'assistant mais
  ne remplace pas encore un vrai tableau de bord (historique, réglages
  en direct...).
- Le premier lancement de faster-whisper télécharge le modèle Whisper
  depuis Hugging Face (connexion internet nécessaire une seule fois).
  Ensuite, tout tourne hors-ligne.
- Je n'ai pas pu tester avec un vrai micro ni une vraie voix humaine dans
  l'environnement où j'ai écrit ce code (pas de matériel audio ici). J'ai
  testé et corrigé toute la logique de compréhension (règles, dates,
  rappels récurrents, listes, notes) avec des simulations — deux bugs
  réels ont été trouvés et corrigés de cette façon pendant le
  développement — mais **teste le pipeline micro complet chez toi** et
  dis-moi ce qui coince, je corrigerai.


## Installation

Prérequis : Python 3.10 ou 3.11, un micro fonctionnel.

```bash
cd petit_frere_ia
python3 -m venv venv
source venv/bin/activate        # Windows : venv\Scripts\activate
pip install -r requirements.txt
```

Sur Linux, il faut aussi les paquets système pour l'audio et espeak (TTS) :
```bash
sudo apt install portaudio19-dev espeak-ng
```
Sur macOS : `brew install portaudio`. Sur Windows, `pyttsx3` et
`sounddevice` fonctionnent généralement sans rien de plus.

## Utilisation

```bash
# Lancer l'assistant en écoute continue
python main.py run

# Enregistrer manuellement une voix (utile pour le premier utilisateur)
python main.py enroll "Mathieu"

# Lister les personnes enregistrées
python main.py users

# Lister les rappels d'une personne (par son id, vu avec `users`)
python main.py reminders 1
```

Au premier lancement de `run`, si aucune voix n'est reconnue, l'assistant
demande directement ton prénom à voix haute — pas besoin de passer par
`enroll` si tu ne veux pas.

## Personnaliser

Tout se passe dans **`config.py`** en premier lieu :
- `ASSISTANT_NAME` : change le nom (par défaut "Kenzo").
- `PERSONALITY_PROMPT` : la personnalité "petit frère", à réécrire comme tu
  veux — surtout utile si tu branches un LLM local (voir plus bas).
- `SPEAKER_SIMILARITY_THRESHOLD` : ajuste la sensibilité de reconnaissance
  vocale.
- `WHISPER_MODEL_SIZE` : `tiny`/`base` = plus rapide mais moins précis,
  `medium`/`large-v3` = plus précis mais plus lourd.

Pour ajouter de nouvelles intentions (ex: "allume la lumière du salon" si tu
branches de la domotique plus tard), le fichier à modifier est **`nlu.py`**
— ajoute une nouvelle regex + fonction de traitement, sur le modèle des
règles existantes.

## Brancher un vrai LLM local (optionnel, pour une conversation plus riche)

Le moteur de règles gère les commandes utiles, mais si tu veux qu'il
réponde librement à n'importe quelle question, comme un vrai compagnon :

1. `pip install llama-cpp-python`
2. Télécharge un modèle `.gguf` quantisé (ex: Mistral-7B-Instruct ou
   Llama-3-8B-Instruct en version Q4_K_M, cherchable sur Hugging Face).
3. Dans `config.py`, mets `LOCAL_LLM_MODEL_PATH` sur le chemin du fichier
   `.gguf`.

Tout continue de tourner en local, sans API, sans connexion internet après
le téléchargement du modèle.

## Miroir Firestore (optionnel)

Kenzo reste 100% fonctionnel hors-ligne avec sa seule base SQLite
(`data/memoire.db`). Si tu veux en plus consulter ou synchroniser tes
données (utilisateurs, faits, rappels, tâches, notes, réunions) depuis
ailleurs (téléphone, tableau de bord distant), tu peux activer un miroir
Firestore :

1. Crée la base Firestore (une seule fois) dans la
   [console Firebase](https://console.firebase.google.com/) de ton projet
   (`ledia-ai`) : **Build > Firestore Database > Créer une base de
   données** (mode production, choisis la région la plus proche).
2. Récupère une clé de compte de service : **Paramètres du projet >
   Comptes de service > Générer une nouvelle clé privée**. Ça télécharge
   un fichier `.json`.
3. Place ce fichier à la racine du projet sous le nom
   `firebase_service_account.json` (déjà dans `.gitignore` — ne le commite
   jamais, il donne un accès complet à ta base).
4. `pip install -r requirements.txt` (installe `firebase-admin`).
5. Lance l'assistant normalement. Tant que le fichier de clé est présent
   et `FIRESTORE_ENABLED = True` (par défaut dans `config.py`), chaque
   écriture locale est recopiée vers Firestore dans un thread séparé,
   sans jamais bloquer ni faire planter l'assistant si Firestore est
   injoignable.

Sans le fichier de clé, `firestore_sync.py` devient un no-op silencieux :
rien ne change pour toi si tu ne veux pas de cloud.

## Entraîner / améliorer toi-même

- **Réentraîner la reconnaissance vocale** : ré-enrôle simplement une
  personne avec `python main.py enroll "Nom"` — un nouvel enregistrement
  écrase le score de comparaison avec une empreinte plus récente/meilleure
  (tu peux aussi modifier `db.py` pour faire une moyenne de plusieurs
  empreintes par personne au lieu d'une seule, pour plus de robustesse).
- **Ajouter des connaissances** : dis-lui "retiens que ..." — c'est stocké
  directement en base, aucune manipulation de code nécessaire.
- **Changer le comportement** : tout est dans des fichiers `.py` séparés
  par responsabilité (voir l'architecture ci-dessous), donc tu peux modifier
  un module sans toucher aux autres.

## Architecture

```
petit_frere_ia/
├── config.py       -> tous les réglages (à personnaliser en premier)
├── db.py           -> mémoire persistante (SQLite) : utilisateurs, faits, rappels, historique
├── firestore_sync.py -> miroir optionnel de la mémoire vers Firebase Firestore
├── speaker_id.py   -> reconnaissance de locuteur (empreinte vocale)
├── audio_io.py      -> capture micro + détection d'activité vocale (VAD)
├── stt.py          -> transcription voix -> texte (faster-whisper)
├── tts.py          -> synthèse texte -> voix (pyttsx3)
├── nlu.py          -> compréhension + génération des réponses (règles + LLM optionnel)
├── scheduler.py    -> vérification et annonce des rappels en tâche de fond
├── assistant.py    -> boucle principale qui relie tous les modules
├── main.py         -> commandes en ligne de commande (run / enroll / users / reminders)
├── requirements.txt
└── data/
    └── memoire.db  -> ta base de données locale (créée au premier lancement)
```

## Confidentialité

Aucune donnée ne sort de ta machine. Pas de compte, pas de clé API, pas de
service tiers dans la boucle de fonctionnement (le seul accès réseau est le
téléchargement initial du modèle Whisper depuis Hugging Face, une seule
fois). Tu es propriétaire à 100% du code et des données.

## Prochaines améliorations possibles (au choix, dis-moi ce qui t'intéresse)

1. Mot de réveil ("Hey Kenzo") pour ne plus écouter en continu.
2. Moyenne de plusieurs empreintes vocales par personne (meilleure robustesse).
3. Interface web locale légère pour voir/gérer rappels et faits sans passer par la voix.
4. Intégration LLM local pour une conversation totalement libre.
5. Contrôle domotique (lumières, musique) via nouvelles intentions dans `nlu.py`.
