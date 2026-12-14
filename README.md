# Compte rendu de réunion local

[![Tests](https://github.com/LeoPeyreCosta/compte-rendu-local/actions/workflows/tests.yml/badge.svg)](https://github.com/LeoPeyreCosta/compte-rendu-local/actions/workflows/tests.yml)

Transcrire l'enregistrement d'une réunion et en tirer un compte rendu
(décisions, actions, points en suspens) **sans que l'audio quitte la
machine** : [faster-whisper](https://github.com/SYSTRAN/faster-whisper) pour
la transcription, un modèle de langue servi par [Ollama](https://ollama.com)
pour la rédaction, et une vérification qui ne garde que ce qui a réellement
été dit.

**En bref**

- **Mesuré** sur 7 réunions fictives (25 minutes lues par les voix de
  synthèse de Windows), dont 4 de contrôle versées avant d'être mesurées ;
  chacune contient une idée proposée puis refusée. Sur l'audio propre :
  21 décisions retrouvées sur 21, aucune idée refusée présentée comme
  adoptée, 21 actions sur 28, et 2 tâches confiées à la mauvaise personne
  (les locuteurs ne sont pas identifiés). Whisper se trompe sur 1,4 à 4,6 %
  des mots. Pour une réunion de 4 minutes : 5 secondes de transcription,
  7 de rédaction, sur une RTX 3080.
- **Lancer** : `pip install -e ".[audio]"`, `ollama pull mistral`, puis
  `greffier traiter reunion.wav` ; le compte rendu (`.compte-rendu.md`)
  cite sous chaque élément le passage de la transcription qui le justifie
  ([Installation](#installation)).
- **Limites** : audio de synthèse, bien plus propre qu'une vraie réunion ;
  pas d'identification des locuteurs ; sur 20 minutes traitées d'un seul
  tenant, 7 décisions sur 15 seulement sont retrouvées, d'où la
  recommandation de découper par point de l'ordre du jour
  ([Limites](#limites)).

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
traitée par `greffier traiter 1_ccas_grand_froid.wav` : transcription en
5 secondes, rédaction en 7 secondes environ. Extrait du compte rendu :

```markdown
## Décisions

1. L'accueil de jour reste ouvert jusqu'à 21 heures pendant toute la durée du plan grand froid. (01:04)
   > Donc c'est décidé, pendant toute la durée du plan grand froid, l'accueil de jour reste ouvert jusqu'à 21 heures.
2. Il y aura deux maraudes par soir, à 19h et à 23h, pendant le plan grand froid. (01:55)
   > D'accord pour deux maraudes par soir, à 19h et à 23h, pendant le plan grand froid. Paul, tu prépares le planning des bénévoles.
3. On part sur une convention avec Maintendu pour 10 places supplémentaires d'hébergement d'urgence. (02:42)
   > Et l'association Maintendu. Ils ont proposé 10 places dans leur foyer de la rue Lacanale. […]

## Actions

| Action | Responsable | Échéance | Passage |
|---|---|---|---|
| Vérifier le chauffage de la salle | Karim | avant le 10 décembre | 01:12 |
| Préparer le planning des bénévoles | Paul | lundi | 01:55 |
| Mettre à jour la liste des personnes isolées | Sophie | vendredi | 03:16 |

## Points en suspens

- Qui paie les heures supplémentaires des agents pour l'ouverture jusqu'à 21h ? (03:21)
  > Une question, qui paie les heures supplémentaires des agents pour l'ouverture jusqu'à 21h ?
- Est-ce qu'on prévoit un défraiement pour le taxi du retour des bénévoles de la maraude de 23h ? (03:36)
  > Et pour les bénévoles de la maraude de 23h, est-ce qu'on prévoit un défraiement pour le taxi du retour ?
```

Ce qui est juste : les trois décisions, et l'idée écartée pendant la réunion
(ouvrir un gymnase la nuit) n'y figure pas. Ce qui manque : une quatrième
action, que la directrice s'attribue elle-même (« je leur envoie le projet de
convention ») ; sans identification des locuteurs, le modèle l'a laissée de
côté dans ce passage. La transcription a écrit « Maintendu » pour
l'association « Main Tendue » : le compte rendu reprend l'erreur.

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
- **Réunions longues.** La transcription est envoyée au modèle par blocs
  d'environ 12 000 caractères qui se chevauchent, puis les doublons sont
  fusionnés. Au-delà d'une dizaine de minutes, la qualité baisse nettement
  (voir l'évaluation) : mieux vaut découper l'enregistrement par point de
  l'ordre du jour.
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
  (environ 1,6 Go pour `large-v3-turbo`), et Ollama télécharge `mistral`
  avec `ollama pull`. Ensuite, faster-whisper interroge encore Hugging Face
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
par les voix de synthèse de Windows et annotées à la main (voir
[`corpus/README.md`](corpus/README.md)) :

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

Trois corpus : `developpement/` (3 réunions, 12 minutes) a servi à mettre au
point le code et la mesure ; ses chiffres sont optimistes. `controle/`
(2 réunions, 7 minutes) a été écrit et versé après le gel du code (commit
`072f993`), puis mesuré ; la transcription a été corrigée d'après lui.
`controle-2/` (2 réunions, 6 minutes), écrit après cette correction, en
donne une mesure indépendante.

### Code actuel

Développement (9 décisions, 12 actions, 5 points en suspens) :

| Source | Erreurs de mots | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Échéance (juste / non précisée / fausse) | Points en suspens |
|---|---|---|---|---|---|---|---|
| Texte exact | – | 9/9 | 0 | 10/12 | 7 / 3 / 0 | 9 / 0 / 0 | 5/5 |
| Audio propre | 3,0 % | 9/9 | 0 | 10/12 | 7 / 3 / 0 | 10 / 0 / 0 | 5/5 |
| Audio bruité | 4,6 % | 8/9 | 0 | 12/12 | 6 / 5 / 1 | 10 / 1 / 0 | 3/5 |

Contrôle (6 décisions, 8 actions, 3 points en suspens) :

| Source | Erreurs de mots | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Échéance (juste / non précisée / fausse) | Points en suspens |
|---|---|---|---|---|---|---|---|
| Texte exact | – | 6/6 | 0 | 6/8 | 4 / 1 / 1 | 6 / 0 / 0 | 2/3 |
| Audio propre | 4,2 % | 6/6 | 0 | 6/8 | 4 / 0 / 2 | 5 / 1 / 0 | 2/3 |
| Audio bruité | 2,9 % | 6/6 | 0 | 6/8 | 5 / 0 / 1 | 6 / 0 / 0 | 3/3 |

Ce qu'il faut en retenir :

- **Les décisions sont bien relevées** (14 ou 15 sur 15 selon la source) et
  aucune idée écartée n'a été présentée comme adoptée.
- **Les actions sont le point faible** : 2 à 4 sur 20 manquent selon la
  source, oubliées ou rangées parmi les décisions.
- **Des responsables faux** : 1 ou 2 par passage sur le contrôle. Dans
  chaque cas, un participant s'attribue la tâche (« Moi, j'écris aux
  familles », « Je vous envoie tout ça vendredi ») et le modèle la confie à
  la personne nommée juste avant. La vérification ne peut pas l'empêcher :
  ce nom a bien été prononcé. C'est le coût, mesuré, de l'absence
  d'identification des locuteurs.
- **Un nom mal transcrit passe** : sur l'audio bruité, whisper a entendu
  « Karine » pour « Karim », et l'action lui est attribuée.

### Historique du corpus de contrôle

| Mesure | Source | Erreurs de mots | Décisions | Actions | Responsable (juste / non précisé / faux) | Points en suspens |
|---|---|---|---|---|---|---|
| Première mesure, code gelé | propre | 4,2 % | 6/6 | 7/8 | 5 / 1 / 1 | 3/3 |
| | bruité | 3,1 à 3,3 % | 6/6 | 7/8 | 5 / 1 / 1 | 3/3 |
| Après correction de la transcription (`fbfed39`) | propre | 4,2 % | 6/6 | 6/8 | 4 / 0 / 2 | 2/3 |
| | bruité | 2,9 % | 6/6 | 6/8 | 5 / 0 / 1 | 3/3 |

La première mesure a révélé que whisper **avait sauté une phrase entière**
à la fin d'une réunion, une action confiée au directeur général. En
vérifiant les 10 fichiers audio des deux corpus, le réglage par défaut de
faster-whisper (`condition_on_previous_text=True`) laissait passer 5
omissions de 5 mots ou plus ; sans ce conditionnement, il en reste une :

| Réglage de whisper | Erreurs de mots (10 fichiers) | Phrases sautées (5 mots ou plus) |
|---|---|---|
| par défaut | 5,5 % | 5 |
| retenu (`condition_on_previous_text=False`) | 3,7 % | 1 |

La phrase encore sautée est le récapitulatif final d'une réunion ; ni le
filtre de silence ni un silence ajouté en fin d'enregistrement ne la font
revenir. La correction a été gardée : perdre une phrase sans le signaler est
la pire erreur pour un compte rendu. Elle n'a pourtant pas amélioré les
comptes rendus du contrôle, qui perdent une action et un point en suspens :
sur si peu d'éléments, un écart d'un élément est du même ordre que la
variation due au modèle quand son entrée change de quelques mots. La seconde
mesure n'est de toute façon plus indépendante.

**Variabilité.** Chaque configuration a été mesurée deux fois, le modèle
rechargé avant chaque série : les résultats sont identiques, à une exception
près (la première mesure bruitée du contrôle, où la transcription a varié de
quelques mots).

**Ce qui n'a pas marché.** Une consigne plus détaillée (citations d'au moins
huit mots, « jamais un pronom », distinguer tâche et décision) n'a rien
apporté au total sur le développement et a ajouté une erreur de responsable
sur l'audio bruité. La consigne d'origine a été gardée.

### Second contrôle : une mesure indépendante du code corrigé

Deux réunions nouvelles (réunion de chantier dans une école, cellule de crise
informatique dans un hôpital), versées avant d'être mesurées (commit
`d2d208e`), mesurées une seule fois, modèles rechargés :

| Source | Erreurs de mots | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Échéance (juste / non précisée / fausse) | Points en suspens |
|---|---|---|---|---|---|---|---|
| Texte exact | – | 6/6 | 0 | 4/8 | 4 / 0 / 0 | 4 / 0 / 0 | 1/2 |
| Audio propre | 1,4 % | 6/6 | 0 | 5/8 | 4 / 1 / 0 | 5 / 0 / 0 | 2/2 |
| Audio bruité | 2,0 % | 6/6 | 0 | 5/8 | 3 / 1 / 1 | 3 / 0 / 1 | 2/2 |

- **Les décisions se confirment** : toutes retrouvées, aucune idée refusée
  présentée comme adoptée (fermer l'école une semaine, désactiver la
  vérification du certificat : les deux refus sont rapportés comme tels).
- **Les actions restent le point faible** : 4 à 5 sur 8. Manquent surtout
  les tâches qu'un participant s'attribue (« Je la fais reposer dès demain
  matin », « De mon côté, je préviens les parents »).
- **Une faiblesse de la vérification est apparue** : sur l'audio bruité,
  le modèle a écrit « de mon côté » comme responsable, et la vérification
  l'a gardé parce que ces mots figurent dans la transcription. Les formules
  par lesquelles un participant se désigne lui-même (« de mon côté »,
  « moi-même ») sont depuis écartées comme les pronoms ; le tableau
  ci-dessus est celui d'avant cette correction.

### Réunion longue

Les réunions du corpus durent 3 à 4 minutes : elles tiennent dans un seul
bloc, et le découpage n'est jamais sollicité. Pour l'éprouver, les 5
réunions des deux corpus ont été mises bout à bout et traitées comme une
seule réunion de 19,6 minutes (`--bout-a-bout`), à partir de l'audio propre
transcrit :

| | Réunions traitées une à une | Bout à bout, blocs de 12 000 caractères (réglage par défaut) | Blocs de 6 000 | Blocs de 3 000 |
|---|---|---|---|---|
| Décisions | 15/15 | 7/15 | 12/15 | 12/15 |
| Fausses décisions | 0 | 0 | 0 | 0 |
| Actions | 16/20 | 17/20 | 12/20 | 16/20 |
| Responsable (juste / non précisé / faux) | 11 / 3 / 2 | 10 / 7 / 0 | 10 / 0 / 2 | 7 / 6 / 3 |
| Points en suspens | 7/8 | 2/8 | 5/8 | 6/8 |

- **Sur une longue réunion, le compte rendu perd beaucoup** : avec le
  réglage par défaut, moins de la moitié des décisions et le quart des
  points en suspens. Explication probable, non vérifiée : sur un long bloc,
  mistral 7B relève à peu près autant d'éléments que sur une réunion de
  4 minutes, alors que le bloc en contient trois fois plus.
- **Des blocs plus petits retrouvent des décisions, au prix d'erreurs de
  responsable** : une tâche se retrouve séparée de l'endroit où la personne
  est nommée, et le modèle l'attribue à quelqu'un d'autre (3 responsables
  faux avec des blocs de 3 000 caractères).
- **Aucun réglage ne rattrape le traitement réunion par réunion.** Le
  réglage par défaut est gardé (aucune attribution fausse ici), et la
  recommandation est de découper un long enregistrement par point de l'ordre
  du jour. Ces chiffres viennent d'un seul passage, sur des réunions qui
  ont aussi servi au reste de l'évaluation.

Pour reproduire, après `python outils/generer_audio.py corpus/developpement`
et `python outils/generer_audio.py corpus/controle` (Windows) :

```sh
greffier evaluer corpus/controle --source propre --details
greffier evaluer corpus/controle --source reference   # modèle de langue seul, sans audio
greffier evaluer corpus/developpement corpus/controle --bout-a-bout --taille-bloc 6000
```

## Installation

Prérequis : Python 3.10 ou plus récent, [Ollama](https://ollama.com).

```sh
git clone https://github.com/LeoPeyreCosta/compte-rendu-local.git
cd compte-rendu-local
python -m venv .venv
# Windows : .venv\Scripts\activate   —   Linux, macOS : source .venv/bin/activate
python -m pip install -e ".[audio]"
ollama pull mistral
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
- **Corpus petits et courts** : 5 réunions de 3 à 4 minutes, écrites par
  l'auteur de l'outil. Les chiffres servent à repérer des erreurs et à
  comparer des réglages, pas à garantir un taux.
- **Réunions longues** : mises bout à bout (19,6 minutes), les mêmes
  réunions donnent un compte rendu nettement moins complet (voir
  l'évaluation). Une réunion d'une heure n'a pas été mesurée ; il faut
  s'attendre à pire, et découper l'enregistrement.
- **Pas d'identification des locuteurs.** Une tâche qu'un participant
  s'attribue reste « non précisée », ou, plus grave, est confiée à la
  personne nommée juste avant (mesuré ci-dessus). Une identification des
  locuteurs (par exemple avec pyannote) serait la prochaine étape.
- **Whisper peut sauter une phrase** sans le signaler (1 phrase sur les
  10 fichiers avec le réglage retenu) et déformer un nom propre ; le compte
  rendu hérite de ces erreurs.
- **Le modèle de langue oublie et classe mal** des actions, et une citation
  retrouvée ne prouve pas qu'il l'a bien interprétée.
- **Français seulement** dans la consigne et les mesures.

Une relecture humaine reste indispensable avant de diffuser un compte rendu.

## Matériel

Mesures faites sur :

- carte graphique NVIDIA RTX 3080 (10 Go), Windows 11, Python 3.13 ;
- faster-whisper 1.2.1, modèle `large-v3-turbo` en float16 : 12 minutes
  d'audio transcrites en 12 à 13 secondes ;
- Ollama 0.40.12, `mistral` 7B quantifié (Q4_K_M), contexte de 8 192
  jetons : 7 à 8 secondes de rédaction par réunion de 4 minutes (23 s pour
  les 3 réunions du développement).

Ces durées de rédaction ont été mesurées après avoir remplacé `localhost`
par `127.0.0.1` dans l'adresse d'Ollama : sous Windows, `localhost` essaie
d'abord l'IPv6 (`::1`), où Ollama n'écoute pas, et chaque requête perdait
environ 2 secondes (9 secondes par réunion auparavant). Le corpus de
développement a été re-mesuré à cette occasion, sur l'audio propre :
résultats identiques.

La transcription est terminée et sa mémoire libérée avant l'appel au modèle
de langue, qui dispose ainsi de toute la mémoire de la carte. Sans carte
graphique, les deux étapes fonctionnent sur le processeur, plus lentement
(non mesuré ici).

**Des résultats liés à ce matériel.** Les mesures ont été faites avec les
moyens disponibles : une seule carte graphique grand public de 10 Go, et des
modèles de taille modeste qui tiennent dans cette mémoire (whisper `large-v3-turbo` et `mistral` 7B quantifié).
Une installation professionnelle, avec plus de mémoire graphique, permettrait
de faire tourner des modèles plus grands, dont on peut attendre de meilleurs
résultats ; ce gain n'a pas été mesuré ici.

## Structure

```text
src/greffier/
  transcription.py   faster-whisper, segments horodatés
  redaction.py       client Ollama, consigne, schéma JSON, découpage
  verification.py    citations, responsables, échéances
  compte_rendu.py    contenu et mise en forme Markdown
  pipeline.py        enchaînement
  evaluation.py      erreurs de mots, rappel, fausses décisions
  scenario.py        lecture des réunions fictives
  __main__.py        ligne de commande
outils/              génération de l'audio de test (voix Windows)
tests/               tests unitaires (sans GPU ni modèle)
corpus/              réunions fictives, annotations, guide
```

## Tests et qualité

```sh
python -m pip install -e ".[dev]"
python -m pytest --cov
```

28 tests, sans GPU ni réseau : de faux clients remplacent faster-whisper et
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
