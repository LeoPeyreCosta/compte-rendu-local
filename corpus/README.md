# Corpus d'évaluation

Réunions de travail fictives, écrites pour l'occasion, lues par les voix de
synthèse de Windows, et annotées avec ce qu'un compte rendu correct doit
contenir.

## Données fictives

Les personnes, les services, les projets et les échanges sont inventés.
Les sigles et organismes publics cités (CCAS, Météo-France) le sont dans un
rôle générique.

## Quatre sous-corpus

| Dossier | Réunions | Rôle |
|---|---:|---|
| `developpement/` | 3 | mise au point du code et de la méthode de mesure |
| `controle/` | 2 | écrit et annoté après le gel du code, évalué tel quel |
| `controle-2/` | 2 | second contrôle : écrit après la correction de la transcription tirée du premier, évalué une seule fois |
| `controle-3/` | 3 | troisième contrôle : écrit pour mesurer le changement de modèle et la lecture par blocs, dont une réunion longue d'un seul tenant |

La correction de la transcription (`condition_on_previous_text=False`) a été
tirée du premier contrôle, dont la seconde mesure n'est donc plus
indépendante : le second contrôle (une réunion de chantier, une cellule de
crise informatique à l'hôpital) donne une mesure du code tel qu'il est.

Les chiffres de `developpement/` sont optimistes par construction : on a
corrigé ce qu'on y a vu échouer. Ceux de `controle/` donnent une meilleure
idée du comportement sur une réunion nouvelle. Les deux restent très petits.

Le troisième contrôle (une médiathèque, un office HLM, la réunion de
direction d'une menuiserie) a été rédigé par un agent d'IA qui ne connaissait
ni le code ni ses erreurs, et versé une fois le code figé, avant toute mesure. Sa troisième
réunion compte 2 900 mots, 13 décisions et 14 actions : les réunions longues
n'étaient jusque-là éprouvées qu'en mettant des réunions courtes bout à bout.

## Fichiers d'une réunion

| Fichier | Contenu | Versionné |
|---|---|---|
| `nom.scenario.txt` | le texte lu, réplique par réplique, et la voix de chaque participant | oui |
| `nom.attendu.json` | ce que le compte rendu doit contenir | oui |
| `nom.wav` | l'audio, voix seules | non : `python outils/generer_audio.py corpus/developpement` |
| `nom.bruit.wav` | le même audio avec un bruit de fond (rapport signal sur bruit de 10 dB) | non |

Le scénario :

```text
titre: Réunion de service du CCAS — plan grand froid
voix: NADIA=Julie, PAUL=Paul, SOPHIE=Hortense, KARIM=Paul-grave
---
NADIA: Bonjour à tous, merci d'être là.
PAUL: Ça me va.
```

`Julie`, `Paul` et `Hortense` sont les voix françaises de Windows ;
`-grave` et `-vive` en modifient la hauteur et le débit. L'audio produit est
très propre : une seule personne parle à la fois, sans hésitation ni
accent régional, au même volume. La reconnaissance vocale y fait moins
d'erreurs que sur une vraie réunion ; la version bruitée ne corrige que
partiellement ce biais.

Le texte des répliques, mis bout à bout, sert de transcription de référence
pour mesurer les erreurs de la reconnaissance vocale. Les nombres y sont
écrits en chiffres (« 21 heures »), comme les écrit whisper.

## Annotations

```json
{
  "decisions": [
    {"id": "D1", "description": "L'accueil de jour reste ouvert jusqu'à 21 heures",
     "mots_cles": [["accueil"], ["21"]]}
  ],
  "idees_ecartees": [
    {"id": "N1", "description": "Ouvrir le gymnase la nuit : proposé puis écarté",
     "mots_cles": [["gymnase", "coubertin"]]}
  ],
  "actions": [
    {"id": "A1", "description": "Vérifier le chauffage", "mots_cles": [["chauffage", "chaudiere"]],
     "qui": ["karim"], "echeance": [["10"]]}
  ],
  "points_en_suspens": [
    {"id": "P1", "description": "Financement des heures supplémentaires",
     "mots_cles": [["heures sup", "financ"]]}
  ]
}
```

**Correspondance.** Un élément du compte rendu correspond à un élément
attendu si sa description (le texte de la décision, le « quoi » de l'action)
contient, pour chaque groupe de `mots_cles`, un mot qui commence par l'un des
termes du groupe, en minuscules et sans accents. `[["accueil"], ["21"]]` :
il faut « accueil… » et « 21… ». La citation n'entre pas en compte. Le
critère est simple à vérifier, mais il peut refuser une formulation juste et
inattendue : il tend à sous-estimer.

**Idées écartées.** Chaque réunion contient au moins une idée proposée puis
refusée. Un compte rendu qui la présente comme adoptée commet une « fausse
décision ». S'il rapporte le refus (« pas d'assistant conversationnel »),
c'est juste : la présence d'une négation ou d'un mot comme « écarté »,
« refusé », « abandonné » le signale.

**Responsable et échéance.** `qui` donne le prénom de la personne réellement
chargée de l'action, même quand ce prénom n'est pas prononcé : une tâche
qu'un participant s'attribue (« je leur envoie la convention ») ne peut pas
être rattachée à son nom sans identification des locuteurs, que l'outil ne
fait pas. Le compte rendu y laisse alors normalement le champ vide, compté
« non précisé ». `echeance` vaut `null` quand aucune échéance n'est donnée.

## Modifications après une première mesure

Après la première mesure sur `developpement/`, deux défauts de la méthode
ont été corrigés :

- les idées écartées s'appelaient `non_decisions`, et toute décision qui
  en parlait comptait comme fausse, y compris celles qui rapportaient
  correctement le refus. La polarité est maintenant prise en compte ;
- le responsable n'était compté que juste ou faux. Il est maintenant juste,
  non précisé (champ vide) ou faux, pour distinguer la prudence de l'erreur.

Les annotations elles-mêmes n'ont pas été modifiées après cette mesure.
