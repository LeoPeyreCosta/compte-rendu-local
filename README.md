# Compte rendu de réunion local

[![Tests](https://github.com/LeoPeyreCosta/compte-rendu-local/actions/workflows/tests.yml/badge.svg)](https://github.com/LeoPeyreCosta/compte-rendu-local/actions/workflows/tests.yml)

Transcrire l'enregistrement d'une réunion et en tirer un compte rendu
(décisions, actions, points en suspens) **sans que l'audio quitte la
machine** : [faster-whisper](https://github.com/SYSTRAN/faster-whisper) pour
la transcription, un modèle de langue servi par [Ollama](https://ollama.com)
pour la rédaction, et une vérification qui ne garde que ce qui a réellement
été dit.

**En bref**

- **Mesuré** sur 10 réunions fictives (52 minutes lues par les voix de
  synthèse de Windows) ; chacune contient une idée proposée puis refusée.
  Sur les **3 réunions de contrôle neuves**, versées avant d'être mesurées
  et dont l'une dure 20 minutes : **21 actions retrouvées sur 23,
  16 décisions sur 20, 9 points en suspens sur 9**, aucune idée refusée
  présentée comme adoptée, 1 responsable faux. Une réunion de 4 minutes
  demande 5 secondes de transcription et une dizaine de rédaction, sur une
  RTX 3080.
- **Lancer** : `pip install -e ".[audio]"`, `ollama pull ministral-3:8b`,
  puis `greffier traiter reunion.wav` ; le compte rendu
  (`.compte-rendu.md`) cite sous chaque élément le passage de la
  transcription qui le justifie ([Installation](#installation)).
- **Limites** : audio de synthèse, bien plus propre qu'une vraie réunion ;
  pas d'identification des locuteurs, donc des tâches sans responsable ou,
  plus rarement, confiées à la mauvaise personne ; aucune réunion de plus
  de 30 minutes mesurée ([Limites](#limites)).

## Le problème

Réunions de service, comités de projet, réunions de synthèse : le compte
rendu prend du temps, et les outils qui le font automatiquement envoient
l'enregistrement à un service en ligne. Dans un hôpital, un EHPAD ou une
collectivité, ces réunions parlent de patients, d'usagers, d'agents : on ne
peut pas toujours les confier à un tiers.

Un modèle de langue qui résume une réunion se trompe aussi d'une façon
gênante pour un compte rendu : il peut présenter comme décidée une idée qui
a été écartée, ou confier une tâche à la mauvaise personne. L'outil affiche
donc, sous chaque décision et chaque point en suspens, le passage de la
transcription qui le justifie, et le code vérifie que ce passage existe.

## Exemple (sortie réelle)

Réunion fictive de 4 minutes (quatre participants, voix de synthèse),
traitée par `greffier traiter 1_ccas_grand_froid.wav`. Extrait du compte
rendu :

```markdown
## Décisions

1. l'accueil de jour reste ouvert jusqu'à 21 heures pendant toute la durée du plan grand froid (01:04)
   > Donc c'est décidé, pendant toute la durée du plan grand froid, l'accueil de jour reste ouvert jusqu'à 21 heures.
2. ajout d'une deuxième maraude nocturne à 23h en plus de celle à 19h (01:55)
   > D'accord pour deux maraudes par soir, à 19h et à 23h, pendant le plan grand froid.
3. convention avec l'association *Maintendu* pour 10 places supplémentaires en hébergement d'urgence (02:50)
   > On part sur une convention avec Maintendu pour 10 places supplémentaires.

## Actions

| Action | Responsable | Échéance | Passage |
|---|---|---|---|
| vérifier le chauffage de la salle de l'accueil de jour | Karim | avant le 10 décembre | 01:12 |
| préparer le planning des bénévoles pour les maraudes | Paul | lundi | 01:55 |
| mettre à jour la liste des personnes isolées | Sophie (à vérifier) | vendredi | 03:16 |
| envoyer le projet de convention à l'association *Maintendu* | non précisé | fin de la semaine prochaine | 02:50 |

## Points en suspens

- financement des heures supplémentaires des agents pour l'ouverture de l'accueil de jour jusqu'à 21h (03:27)
  > Bonne question, et je n'ai pas la réponse. J'ai écrit à la direction des finances, j'attends leur retour. On le note comme point à revoir.
- prévoir un défraiement pour le taxi de retour des bénévoles de la maraude de 23h (03:44)
  > Je ne sais pas encore, ça dépend aussi du budget. On en reparlera à la prochaine réunion.
```

Ce qui est juste : les trois décisions, les quatre actions, et l'idée
écartée pendant la réunion (ouvrir un gymnase la nuit) n'y figure pas. Ce
qui reste à relire : la directrice s'attribue elle-même l'envoi de la
convention (« je leur envoie »), et sans identification des locuteurs
l'outil écrit « non précisé » ; Sophie est la bonne personne, mais son nom
n'est pas prononcé autour du passage cité, d'où « à vérifier ». La
transcription a écrit « Maintendu » pour l'association « Main Tendue » : le
compte rendu reprend l'erreur.

## Fonctionnement

```text
  Enregistrement (.wav, .mp3, .m4a…)
        │
        ▼
  faster-whisper (transcription.py)          GPU si disponible, sinon processeur
        │   transcription horodatée
        ▼
  Modèle de langue local (redaction.py)      Ollama, 127.0.0.1:11434
        │   sujets, décisions, actions (quoi, qui, échéance),
        │   points en suspens, chacun avec une citation
        │   sortie imposée par un schéma JSON, température 0
        ▼
  Vérification (verification.py)
        │   citation introuvable dans la transcription → élément écarté
        │   responsable ou échéance jamais prononcés   → champ vidé
        │   pronom (« Je ») à la place d'un nom        → champ vidé
        │   responsable nommé loin du passage cité     → « à vérifier »
        ▼
  Compte rendu en Markdown (compte_rendu.py)
      chaque élément renvoie à l'instant de l'enregistrement qui le justifie ;
      ce qui a été écarté ou corrigé est listé à la fin
```

Quelques choix :

- **Le modèle propose, le code vérifie.** Une citation doit se retrouver
  dans la transcription à quelques mots près (le modèle recopie rarement à
  la lettre ; une citation qui assemble deux phrases est vérifiée phrase par
  phrase). Sinon l'élément est écarté et signalé.
- **Pas de nom inventé.** Un responsable ou une échéance qui n'apparaît pas
  dans la transcription est retiré. Sans identification des locuteurs, une
  tâche qu'un participant s'attribue (« je m'en occupe ») reste « non
  précisée » plutôt que d'être attribuée au hasard.
- **Un doute se montre.** Sans identification des locuteurs, le modèle
  confie parfois une tâche à quelqu'un qui a seulement parlé ailleurs dans
  la réunion. Quand le nom du responsable n'est pas prononcé à trois
  phrases au plus du passage cité, il est gardé mais suivi de « (à
  vérifier) ».
- **Réunions longues.** La transcription est envoyée au modèle par blocs
  d'environ 6 000 caractères (6 minutes de parole). Les 600 derniers sont
  répétés au début du bloc suivant, pour garder ensemble une demande et sa
  réponse, puis les doublons sont réunis. Si le modèle s'emballe et que sa
  réponse est coupée, les éléments déjà complets sont gardés.
- **La citation ne prouve pas l'interprétation.** Un passage retrouvé
  prouve qu'il a été dit, pas que le modèle l'a bien compris. C'est pourquoi
  il est affiché à côté de chaque élément : la relecture va vite.

## Garanties

- **L'audio et la transcription restent sur la machine.** La transcription
  n'est envoyée qu'au serveur Ollama indiqué par `--url` (par défaut
  `http://127.0.0.1:11434`). Si `--url` désigne une autre machine, elle y
  transite : à réserver à un serveur maîtrisé.
- **Modèles téléchargés, pas les réunions.** Au premier usage,
  faster-whisper télécharge le modèle de transcription depuis Hugging Face
  (environ 1,6 Go pour `large-v3-turbo`), et Ollama télécharge
  `ministral-3:8b` avec `ollama pull` (6,0 Go). Ensuite, faster-whisper interroge encore Hugging Face
  à chaque chargement pour vérifier la version du modèle ; aucune donnée de
  la réunion n'est envoyée, mais pour un poste sans accès à Internet, la
  variable `HF_HUB_OFFLINE=1` coupe cette vérification (testé : le modèle
  déjà téléchargé est utilisé, rien n'est demandé au réseau).
- **Sorties hors du dépôt.** Le `.gitignore` exclut `enregistrements/`,
  `*.wav`, `*.transcription.txt` et `*.compte-rendu.md`.

Ce que l'outil ne garantit pas : un compte rendu exact. Voir l'évaluation et
les limites.

## Évaluation

Mesures faites sur une seule carte graphique grand public (RTX 3080,
10 Go), avec des modèles qui tiennent dans sa mémoire : voir
[Matériel](#matériel).

Les mesures portent sur des réunions fictives écrites pour l'occasion, lues
par les voix de synthèse de Windows et annotées avec ce qu'un compte rendu
correct doit contenir (voir [`corpus/README.md`](corpus/README.md)) :

- **erreurs de mots** : mots mal transcrits, oubliés ou ajoutés par whisper,
  rapportés aux mots prononcés ;
- **décisions, actions, points en suspens** : combien sont retrouvés ;
- **fausses décisions** : chaque réunion contient une idée proposée puis
  refusée ; on compte les comptes rendus qui la présentent comme adoptée ;
- **responsable et échéance** des actions retrouvées : justes, non précisés
  (champ vide) ou faux. « Faux » est l'erreur dangereuse : une tâche confiée
  à la mauvaise personne.

Chaque réunion est traitée trois fois : à partir du texte exact du scénario
(le modèle de langue seul, sans erreurs de transcription), de l'audio propre
et de l'audio bruité.

Quatre corpus : `developpement/` (3 réunions, 12 minutes), `controle/` (2,
7 minutes) et `controle-2/` (2, 6 minutes) ont servi à choisir le modèle et
la taille des blocs ; leurs chiffres sont donc optimistes. **`controle-3/`**
(3 réunions, 27 minutes, dont une réunion de direction de 20 minutes), écrit
par un agent d'IA qui ne connaissait ni le code ni ses erreurs, a été versé
une fois le code figé (commits `b48b9c4` puis `94b2c08`), avant toute
mesure : ses chiffres sont les seuls indépendants.

### Contrôle : trois réunions jamais vues

Mesuré **une seule fois**, pour la version actuelle (ministral-3 8B, blocs
de 6 000 caractères) et pour la précédente (mistral 7B, blocs de 12 000),
sur les mêmes transcriptions. À retrouver : 20 décisions, 23 actions,
9 points en suspens.

| Source (erreurs de mots) | Version | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Échéance (juste / non précisée / fausse) | Points en suspens | Éléments en plus |
|---|---|---|---|---|---|---|---|---|
| Texte exact | **actuelle** | 16/20 | 0 | **22/23** | 15 / 6 / 1 | 16 / 0 / 1 | 7/9 | 7 |
| | précédente | 16/20 | 0 | 13/23 | 8 / 3 / 2 | 8 / 0 / 2 | 6/9 | 15 |
| Audio propre (4,0 %) | **actuelle** | 16/20 | 0 | **21/23** | 15 / 5 / 1 | 14 / 1 / 1 | 9/9 | 11 |
| | précédente | 13/20 | 0 | 12/23 | 8 / 2 / 2 | 10 / 0 / 0 | 7/9 | 14 |
| Audio bruité (7,0 %) | **actuelle** | 15/20 | 0 | **23/23** | 15 / 7 / 1 | 18 / 0 / 0 | 7/9 | 12 |
| | précédente | 14/20 | 0 | 13/23 | 7 / 3 / 3 | 9 / 0 / 2 | 7/9 | 13 |

Ce qu'il faut en retenir :

- **Les actions ne sont plus le point faible** : 21 à 23 sur 23, contre 12 ou
  13. La réunion de 20 minutes explique l'essentiel de l'écart (12 à 14
  actions sur 14, contre 5 ou 6).
- **Les décisions ne s'améliorent pas.** Le comptage automatique cherche des
  mots-clés, et whisper écorche des noms (« Fabrima » pour « Fabrimat »,
  « heure du compte » pour « heure du conte »). Décisions relues une par
  une, la version actuelle en retrouve 16 sur 20 sur l'audio propre et 16 sur
  l'audio bruité ; la précédente, 17 et 16. Celles qui manquent ont été
  prises au détour d'une phrase, ou rangées parmi les actions.
- **Aucune idée refusée n'est présentée comme adoptée**, quelle que soit la
  source.
- **Un responsable faux par passage.** Sur l'audio bruité, whisper entend
  « Karine » pour « Karim ». Les deux autres, marqués « à vérifier », sont
  des erreurs du comptage : il rapproche l'action d'une autre tâche de la
  même réunion. Un quart à un tiers des tâches restent sans responsable :
  celles qu'un participant s'attribue (« je m'en occupe »).
- **Des éléments en plus.** Sur la longue réunion, le modèle ajoutait des
  points « en suspens » vides, tirés de l'ordre du jour annoncé au début
  (« Journée portes ouvertes (non abordée en détail) »). Ils sont depuis
  écartés par une règle : 3 des 11 éléments en plus sur l'audio propre, 3
  des 12 sur l'audio bruité. Les tableaux sont ceux d'avant cette règle.

### Réunions déjà vues

Les 7 réunions des trois premiers corpus (21 décisions, 28 actions, 10
points en suspens), traitées une à une, puis mises bout à bout comme une
seule réunion de 25 minutes (`--bout-a-bout`) :

| Audio | Version | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Points en suspens |
|---|---|---|---|---|---|---|
| Propre, une à une | **actuelle** | 20/21 | 0 | 28/28 | 19 / 7 / 2 | 10/10 |
| | précédente | 21/21 | 0 | 21/28 | 15 / 4 / 2 | 9/10 |
| Bruité, une à une | **actuelle** | 20/21 | 0 | 28/28 | 18 / 7 / 3 | 10/10 |
| | précédente | 20/21 | 0 | 22/28 | 14 / 6 / 2 | 9/10 |
| Propre, bout à bout | **actuelle** | 19/21 | 0 | 27/28 | 17 / 7 / 3 | 9/10 |
| | précédente | 13/21 | 0 | 17/28 | 15 / 2 / 0 | 4/10 |
| Bruité, bout à bout | **actuelle** | 19/21 | 0 | 26/28 | 15 / 7 / 4 | 9/10 |
| | précédente | 10/21 | 0 | 15/28 | 10 / 4 / 1 | 2/10 |

Bout à bout, le modèle précédent est mesuré avec le code actuel, qui répare
une réponse coupée. Sans cette réparation il perdait un bloc entier : 7
décisions sur 21 sur l'audio propre.

La marque « à vérifier » repère 1 ou 2 des 2 à 4 responsables faux, au prix
de 1 à 4 justes marqués à tort : elle aide la relecture, elle ne la remplace
pas.

Les mesures de la première version, l'effet du réglage de whisper, le choix
du modèle et les essais non retenus sont dans [HISTORIQUE.md](HISTORIQUE.md).

Pour reproduire, après `python outils/generer_audio.py corpus/controle-3`
(Windows), et de même pour les autres corpus :

```sh
greffier evaluer corpus/controle-3 --source propre --details
greffier evaluer corpus/controle-3 --source reference   # modèle de langue seul, sans audio
greffier evaluer corpus/developpement corpus/controle corpus/controle-2 --bout-a-bout
greffier evaluer corpus/controle-3 --modele mistral --taille-bloc 12000 --recouvrement 0
```

## Installation

Prérequis : Python 3.10 ou plus récent, [Ollama](https://ollama.com).

```sh
git clone https://github.com/LeoPeyreCosta/compte-rendu-local.git
cd compte-rendu-local
python -m venv .venv
# Windows : .venv\Scripts\activate   —   Linux, macOS : source .venv/bin/activate
python -m pip install -e ".[audio]"
ollama pull ministral-3:8b
```

Pour transcrire sur une carte NVIDIA, faster-whisper a besoin de cuBLAS 12
(CUDA 12). S'il n'est pas déjà installé, le paquet pip suffit :

```sh
python -m pip install -e ".[audio,cuda]"
```

Sans carte graphique, ou si cuBLAS manque, la transcription bascule sur le
processeur (plus lent, non mesuré ici).

## Utilisation

```sh
# Transcription + compte rendu : reunion.transcription.txt et reunion.compte-rendu.md
greffier traiter reunion.wav --titre "Comité de projet du 4 décembre"

# Étape par étape : on peut corriger la transcription avant la rédaction
greffier transcrire reunion.wav
greffier rediger reunion.transcription.txt

# Modèle plus léger, sur le processeur
greffier transcrire reunion.wav --modele-whisper small --appareil cpu
```

`rediger` accepte aussi un texte brut, sans horodatage (notes, transcription
faite ailleurs).

## Limites

- **Audio de synthèse.** Une seule personne parle à la fois, sans
  hésitation, sans accent, au même volume, avec un micro parfait. Sur une
  vraie réunion (paroles qui se chevauchent, salle qui résonne, participants
  loin du micro), whisper fera davantage d'erreurs. Le bruit ajouté à 10 dB
  gêne peu whisper ici : les écarts entre audio propre et bruité tiennent à
  quelques mots et vont dans les deux sens.
- **Corpus petits** : 10 réunions fictives, 52 minutes en tout. Les chiffres
  servent à repérer des erreurs et à comparer des réglages, pas à garantir
  un taux.
- **Réunions longues** : la plus longue réunion mesurée d'un seul tenant dure
  20 minutes (25 pour les réunions mises bout à bout). Une réunion d'une
  heure n'a pas été mesurée.
- **Pas d'identification des locuteurs.** Une tâche qu'un participant
  s'attribue reste « non précisée » ou, plus grave, est confiée à quelqu'un
  d'autre (mesuré ci-dessus). C'est la prochaine étape utile.
- **Whisper peut sauter une phrase** sans le signaler (1 phrase sur les
  10 fichiers avec le réglage retenu) et déformer un nom propre ; le compte
  rendu hérite de ces erreurs.
- **Le modèle de langue oublie des décisions** (3 ou 4 sur 20 sur le
  contrôle) ou les range parmi les actions, et une citation retrouvée ne
  prouve pas qu'il l'a bien interprétée.
- **Français seulement** dans la consigne et les mesures.

Une relecture humaine reste indispensable avant de diffuser un compte rendu.

## Matériel

Mesures faites sur :

- carte graphique NVIDIA RTX 3080 (10 Go), Windows 11, Python 3.13 ;
- faster-whisper 1.2.1, modèle `large-v3-turbo` en float16 : 12 minutes
  d'audio transcrites en 12 à 13 secondes ;
- Ollama 0.40.12, `ministral-3:8b` quantifié (Q4_K_M, 6,0 Go), contexte de
  8 192 jetons : 7 à 13 secondes de rédaction par réunion de 4 minutes, 34
  secondes pour la réunion de 20 minutes.

La transcription est terminée et sa mémoire libérée avant l'appel au modèle
de langue, qui dispose ainsi de toute la mémoire de la carte. Sans carte
graphique, les deux étapes fonctionnent sur le processeur, plus lentement
(non mesuré ici).

**Des résultats liés à ce matériel.** Les mesures ont été faites avec les
moyens disponibles : une seule carte graphique grand public de 10 Go, et des
modèles de taille modeste qui tiennent dans cette mémoire (whisper
`large-v3-turbo` et `ministral-3:8b` quantifié).
Une installation professionnelle, avec plus de mémoire graphique, permettrait
de faire tourner des modèles plus grands, dont on peut attendre de meilleurs
résultats ; ce gain n'a pas été mesuré ici.

## Structure

```text
src/greffier/
  transcription.py   faster-whisper, segments horodatés
  redaction.py       client Ollama, consigne, schéma JSON, découpage
  verification.py    citations, responsables (et doutes), échéances
  compte_rendu.py    contenu et mise en forme Markdown
  pipeline.py        enchaînement
  evaluation.py      erreurs de mots, rappel, fausses décisions
  scenario.py        lecture des réunions fictives
  __main__.py        ligne de commande
outils/              génération de l'audio de test (voix Windows)
tests/               tests unitaires (sans GPU ni modèle)
corpus/              réunions fictives, annotations, guide
HISTORIQUE.md        mesures des versions précédentes, essais non retenus
```

## Tests et qualité

```sh
python -m pip install -e ".[dev]"
python -m pytest --cov
```

41 tests, sans GPU ni réseau : de faux clients remplacent faster-whisper et
le modèle de langue. Le contrat avec Ollama (schéma, contexte de 8 192
jetons) et le passage au processeur quand les bibliothèques CUDA manquent
sont vérifiés sur des réponses simulées. La CI (Python 3.10 à 3.13) exécute
aussi une analyse statique (pyflakes), une vérification des types (mypy) et
exige au moins 85 % de couverture (91 % aujourd'hui).

## Projets liés

Quatre outils d'IA locale, construits et évalués de la même façon (corpus
fictifs annotés, corpus de contrôle versé avant la mesure) :

- [rag-local-souverain](https://github.com/LeoPeyreCosta/rag-local-souverain) :
  interroger ses documents internes, avec une interface web accessible ;
- [pseudonymisation-locale](https://github.com/LeoPeyreCosta/pseudonymisation-locale) :
  masquer les données personnelles d'un document ;
- [tri-demandes-local](https://github.com/LeoPeyreCosta/tri-demandes-local) :
  orienter les demandes d'usagers d'une mairie et repérer les urgences ;
- compte-rendu-local (ce dépôt).

Les trois premiers sont enchaînés dans
[guichet-agents-local](https://github.com/LeoPeyreCosta/guichet-agents-local),
qui traite les messages adressés à une mairie (orchestration LangGraph,
serveur MCP, validation humaine avant tout envoi).

## Licence

MIT
