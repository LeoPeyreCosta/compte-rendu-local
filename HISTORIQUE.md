# Historique des mesures

Les résultats de la **version actuelle** sont dans le
[README](README.md#évaluation). Ce fichier garde les mesures des versions
précédentes et les essais qui n'ont pas été retenus, du plus récent au plus
ancien. Chaque chiffre vaut pour la version de l'époque.

| Date | Changement | Décision |
|---|---|---|
| 15 décembre 2026 | [ministral-3 8B, blocs plus courts, responsables à vérifier](#15-décembre-2026--ministral-3-8b-blocs-plus-courts-responsables-à-vérifier) | retenu |
| 26 novembre 2026 | [Première version : mistral 7B, blocs de 12 000 caractères](#26-novembre-2026--première-version-mistral-7b) | remplacée le 15 décembre |

## 15 décembre 2026 : ministral-3 8B, blocs plus courts, responsables à vérifier

Deux faiblesses visées : les actions oubliées (une sur quatre) et les longues
réunions, où plus de la moitié des décisions se perdait.

**Choix du modèle et de la taille des blocs**, sur les 7 réunions déjà vues
(21 décisions, 28 actions, 10 points en suspens), audio propre, mêmes
transcriptions pour tous. Réunions traitées une à une :

| Modèle et lecture | Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) | Points en suspens | Éléments en plus |
|---|---|---|---|---|---|---|
| mistral 7B, blocs de 12 000 (version précédente) | 21/21 | 0 | 21/28 | 15 / 4 / 2 | 9/10 | 8 |
| mistral 7B, une lecture par rubrique | 20/21 | 0 | 25/28 | 16 / 9 / 0 | 10/10 | 21 |
| **ministral-3 8B, une seule lecture** | 20/21 | 0 | **28/28** | 19 / 7 / 2 | 10/10 | **2** |
| ministral-3 8B, une lecture par rubrique | 21/21 | 0 | 27/28 | 15 / 12 / 0 | 10/10 | 19 |

Mises bout à bout (25 minutes), avec ministral-3 8B en une seule lecture :

| Blocs (caractères répétés d'un bloc au suivant) | Décisions | Actions | Responsable (juste / non précisé / faux) | Points en suspens | Éléments en plus |
|---|---|---|---|---|---|
| 12 000 (une phrase) | 18/21 | 25/28 | 17 / 5 / 3 | 10/10 | 0 |
| 8 000 (800) | 18/21 | 26/28 | 16 / 7 / 3 | 10/10 | 5 |
| **6 000 (600), retenu** | 19/21 | 27/28 | 17 / 7 / 3 | 9/10 | 5 |
| 4 000 (600) | 20/21 | 28/28 | 16 / 10 / 2 | 10/10 | 13 |

- **Changer de modèle a plus compté que découper la tâche.** Une lecture
  séparée pour les décisions, les actions et les points en suspens aidait
  mistral, mais lui faisait relever beaucoup de détails. ministral-3 8B, de
  taille voisine, fait mieux en une seule lecture, presque sans élément
  inutile. La lecture par rubrique n'a pas été gardée.
- **Des blocs plus courts retrouvent plus, et relèvent plus de détails** : le
  réglage retenu est un compromis.

**Responsables.** Trois contrôles essayés sur les mêmes réunions, audio
propre, une à une puis bout à bout (juste / non précisé / faux) :

| Contrôle | Une à une | Bout à bout |
|---|---|---|
| aucun | 19 / 7 / 2 | 17 / 7 / 3 |
| nom effacé s'il n'est pas prononcé autour du passage cité | 15 / 13 / 0 | 16 / 10 / 1 |
| second échange avec le modèle : « qui s'en charge ? » | 14 / 10 / 4 | 14 / 10 / 3 |

Redemander au modèle ajoute des erreurs. Effacer un nom prononcé trop loin
en retire, mais efface aussi quatre responsables justes. D'où la solution
retenue : garder le nom, et l'écrire « (à vérifier) ».

**Corrections de la mesure.** Bout à bout, deux réunions peuvent contenir la
même tâche (« envoyer le planning révisé ») : chaque élément n'est plus
comparé qu'à ce que sa propre réunion attendait. Le rapport compte aussi les
éléments en plus. Le rapprochement reste approximatif : il se fait par
mots-clés, dans l'ordre, et peut associer une action à une tâche voisine.

**Contrôle** sur trois réunions neuves : voir le
[README](README.md#contrôle--trois-réunions-jamais-vues).

## 26 novembre 2026 : première version, mistral 7B

Modèle `mistral` 7B, blocs de 12 000 caractères qui ne partagent que leur
dernière phrase. « Le code actuel », « le réglage par défaut » : ceux de
l'époque.

### Développement et premier contrôle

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
