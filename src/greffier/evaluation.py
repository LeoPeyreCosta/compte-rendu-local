"""Mesure de la qualité sur un corpus de réunions fictives.

Chaque réunion ``nom`` comprend :

* ``nom.scenario.txt`` : le texte lu par les voix de synthèse, qui sert de
  transcription de référence ;
* ``nom.wav`` et ``nom.bruit.wav`` : l'audio (voir ``outils/generer_audio.py``) ;
* ``nom.attendu.json`` : ce qu'un compte rendu correct doit contenir.

Indicateurs :

* **erreurs de mots** (WER) : mots remplacés, oubliés ou ajoutés par la
  reconnaissance vocale, rapportés au nombre de mots prononcés ;
* **rappel** des décisions, des actions et des points en suspens ;
* **fausses décisions** : idées écartées pendant la réunion mais présentées
  comme adoptées. Chaque scénario en contient au moins une, à dessein. Une
  décision qui rapporte le refus (« pas d'assistant conversationnel ») est
  juste : elle n'est pas comptée ;
* pour les actions retrouvées, **responsable** et **échéance** : justes,
  non précisés (le champ est vide : prudent, mais incomplet) ou faux (un
  autre nom, une autre date : l'erreur dangereuse). Sans identification des
  locuteurs, une tâche qu'un participant s'attribue (« je m'en occupe ») ne
  peut pas être rattachée à son nom ; « non précisé » est alors le mieux
  qu'on puisse attendre.

Un élément produit correspond à un élément attendu si sa description
contient, pour chaque groupe de mots-clés de l'annotation, au moins un mot
commençant par l'un des termes du groupe (minuscules, sans accents). Le
critère est simple et vérifiable ; il peut refuser une formulation juste mais
inhabituelle, ce qui fait plutôt baisser les chiffres.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypeVar

from .compte_rendu import Action, CompteRendu, Element, Rejet
from .pipeline import rediger
from .redaction import RECOUVREMENT, TAILLE_BLOC, ClientLLM
from .scenario import lire_scenario
from .transcription import Segment, Transcripteur, Transcription
from .verification import normaliser

SOURCES = ("reference", "propre", "bruit")


# ------------------------------------------------------------ transcription
def mots_pour_wer(texte: str) -> list[str]:
    """Minuscules, sans ponctuation ; les accents comptent."""
    return re.findall(r"\w+", texte.casefold().replace("’", " ").replace("'", " "))


def erreurs_de_mots(reference: str, hypothese: str) -> tuple[int, int]:
    """Distance d'édition entre les deux suites de mots, et nombre de mots
    de la référence : WER = erreurs / mots."""
    ref, hyp = mots_pour_wer(reference), mots_pour_wer(hypothese)
    precedente = list(range(len(hyp) + 1))
    for i, mot_ref in enumerate(ref, start=1):
        courante = [i] + [0] * len(hyp)
        for j, mot_hyp in enumerate(hyp, start=1):
            courante[j] = min(
                precedente[j] + 1,  # mot oublié
                courante[j - 1] + 1,  # mot ajouté
                precedente[j - 1] + (mot_ref != mot_hyp),  # mot remplacé
            )
        precedente = courante
    return precedente[-1], len(ref)


# --------------------------------------------------------------- appariement
def correspond(description: str, groupes: list[list[str]]) -> bool:
    texte = " ".join(normaliser(description))
    return all(
        any(re.search(rf"(?<![a-z0-9]){re.escape(' '.join(normaliser(terme)))}", texte) for terme in groupe)
        for groupe in groupes
    )


def _dans_la_periode(instant: float | None, attendu: dict, marge: float = 10.0) -> bool:
    """Réunions mises bout à bout : un élément n'est comparé qu'à ce qui est
    attendu de sa réunion. « Envoyer le planning révisé » peut être une tâche
    de deux réunions différentes."""
    if instant is None or "periode" not in attendu:
        return True
    debut, fin = attendu["periode"]
    return debut - marge <= instant <= fin + marge


T = TypeVar("T", Element, Action)


def apparier(
    attendus: list[dict], produits: list[T], description: Callable[[T], str]
) -> tuple[dict[str, T], list[T]]:
    """Associe chaque élément attendu au premier élément produit qui lui
    correspond et n'est pas déjà pris. Renvoie les paires et les restes."""
    paires: dict[str, T] = {}
    libres = list(produits)
    for attendu in attendus:
        for produit in libres:
            if _dans_la_periode(produit.instant, attendu) and correspond(description(produit), attendu["mots_cles"]):
                paires[attendu["id"]] = produit
                libres.remove(produit)
                break
    return paires, libres


_REFUS = re.compile(
    r"(?<![a-z0-9])(?:pas|non|ne|n|ni|aucun\w*|sans|jamais|ecart\w*|refus\w*|abandon\w*"
    r"|renonc\w*|rejet\w*|exclu\w*|oubli\w*)(?![a-z0-9])"
)


def presente_comme_refusee(description: str) -> bool:
    """Vrai si la décision rapporte un refus : « Le gymnase n'est pas retenu »."""
    return bool(_REFUS.search(" ".join(normaliser(description))))


def _juger(produit: str, juste: bool) -> int:
    """0 : juste, 1 : non précisé, 2 : faux."""
    return 0 if juste else (1 if not produit.strip() else 2)


# ------------------------------------------------------------------- rapport
@dataclass
class RapportReunion:
    nom: str
    erreurs_mots: int | None = None
    mots_reference: int = 0
    duree_audio: float = 0.0
    duree_transcription: float = 0.0
    duree_redaction: float = 0.0
    decisions: tuple[int, ...] = (0, 0)  # trouvées, attendues
    actions: tuple[int, ...] = (0, 0)
    #: Pour les actions trouvées : justes, non précisés, faux.
    responsables: tuple[int, ...] = (0, 0, 0)
    #: Parmi eux, ceux que le compte rendu marque « à vérifier » : justes, faux.
    a_verifier: tuple[int, ...] = (0, 0)
    #: Idem, pour les actions trouvées dont l'échéance est annotée.
    echeances: tuple[int, ...] = (0, 0, 0)
    points: tuple[int, ...] = (0, 0)
    fausses_decisions: list[str] = field(default_factory=list)
    refus_rapportes: list[str] = field(default_factory=list)
    manques: list[str] = field(default_factory=list)
    non_attendus: list[str] = field(default_factory=list)
    erreurs_actions: list[str] = field(default_factory=list)
    rejets: list[Rejet] = field(default_factory=list)
    corrections: list[str] = field(default_factory=list)


def _somme(valeurs: list[tuple[int, ...]]) -> tuple[int, ...]:
    return tuple(sum(v[i] for v in valeurs) for i in range(len(valeurs[0]))) if valeurs else (0, 0)


def _fraction(valeur: tuple[int, ...]) -> str:
    return " / ".join(map(str, valeur)) if len(valeur) == 3 else f"{valeur[0]}/{valeur[1]}"


def _pourcent(numerateur: int, denominateur: int) -> str:
    return f"{numerateur / denominateur:.1%}".replace(".", ",") if denominateur else "–"


@dataclass
class RapportCorpus:
    source: str
    reunions: list[RapportReunion] = field(default_factory=list)

    def total(self, attribut: str) -> tuple[int, ...]:
        return _somme([getattr(r, attribut) for r in self.reunions])

    def en_markdown(self) -> str:
        avec_audio = self.source != "reference"
        entete = "| Réunion | " + ("Erreurs de mots | " if avec_audio else "")
        entete += (
            "Décisions | Fausses décisions | Actions | Responsable (juste / non précisé / faux) "
            "| Échéance (juste / non précisée / fausse) | Points en suspens | En plus | Écartés |"
        )
        lignes = [entete, "|---" * (entete.count("|") - 1) + "|"]
        for r in self.reunions:
            ligne = f"| {r.nom} | "
            if avec_audio:
                ligne += f"{_pourcent(r.erreurs_mots or 0, r.mots_reference)} | "
            ligne += (
                f"{_fraction(r.decisions)} | {len(r.fausses_decisions)} | {_fraction(r.actions)} "
                f"| {_fraction(r.responsables)} | {_fraction(r.echeances)} | {_fraction(r.points)} "
                f"| {len(r.non_attendus)} | {len(r.rejets)} |"
            )
            lignes.append(ligne)
        ligne = "| **Total** | "
        if avec_audio:
            erreurs = sum(r.erreurs_mots or 0 for r in self.reunions)
            ligne += f"{_pourcent(erreurs, sum(r.mots_reference for r in self.reunions))} | "
        ligne += " | ".join([
            _fraction(self.total("decisions")),
            str(sum(len(r.fausses_decisions) for r in self.reunions)),
            _fraction(self.total("actions")),
            _fraction(self.total("responsables")),
            _fraction(self.total("echeances")),
            _fraction(self.total("points")),
            str(sum(len(r.non_attendus) for r in self.reunions)),
            str(sum(len(r.rejets) for r in self.reunions)),
        ]) + " |"
        lignes.append(ligne)
        justes, faux = self.total("a_verifier")
        lignes += ["", f"Responsables marqués « à vérifier » : {justes + faux}, dont {faux} faux."]
        audio = sum(r.duree_audio for r in self.reunions)
        lignes += [
            "",
            f"Source : {self.source}. {len(self.reunions)} réunions"
            + (f", {audio / 60:.1f} min d'audio" if audio else "")
            + f" ; transcription {sum(r.duree_transcription for r in self.reunions):.0f} s, "
            f"rédaction {sum(r.duree_redaction for r in self.reunions):.0f} s.",
        ]
        return "\n".join(lignes)


def evaluer_compte_rendu(nom: str, compte_rendu: CompteRendu, attendu: dict) -> RapportReunion:
    rapport = RapportReunion(nom)

    decisions, decisions_en_trop = apparier(attendu["decisions"], compte_rendu.decisions, lambda d: d.texte)
    rapport.decisions = (len(decisions), len(attendu["decisions"]))
    for decision in decisions_en_trop:
        ecartee = next(
            (n for n in attendu.get("idees_ecartees", [])
             if _dans_la_periode(decision.instant, n) and correspond(decision.texte, n["mots_cles"])), None
        )
        if ecartee is None:
            rapport.non_attendus.append(f"Décision : {decision.texte}")
        elif presente_comme_refusee(decision.texte):
            rapport.refus_rapportes.append(f"{ecartee['id']} : {decision.texte}")
        else:
            rapport.fausses_decisions.append(f"{ecartee['id']} : {decision.texte}")

    actions, actions_en_trop = apparier(attendu["actions"], compte_rendu.actions, lambda a: a.quoi)
    rapport.actions = (len(actions), len(attendu["actions"]))
    responsables, echeances, a_verifier = [0, 0, 0], [0, 0, 0], [0, 0]
    for a in attendu["actions"]:
        produit = actions.get(a["id"])
        if produit is None:
            continue
        verdict = _juger(produit.qui, bool(set(a["qui"]) & set(normaliser(produit.qui))))
        responsables[verdict] += 1
        if produit.qui_a_verifier:
            a_verifier[verdict == 2] += 1
        if verdict:
            marque = " (à vérifier)" if produit.qui_a_verifier else ""
            rapport.erreurs_actions.append(f"{a['id']} : responsable « {produit.qui} »{marque}, attendu {a['qui']}")
        if a.get("echeance"):
            verdict = _juger(produit.echeance, correspond(produit.echeance, a["echeance"]))
            echeances[verdict] += 1
            if verdict:
                rapport.erreurs_actions.append(
                    f"{a['id']} : échéance « {produit.echeance} », attendue {a['echeance']}"
                )
    rapport.responsables = tuple(responsables)
    rapport.echeances = tuple(echeances)
    rapport.a_verifier = tuple(a_verifier)
    rapport.non_attendus += [f"Action : {action.quoi}" for action in actions_en_trop]

    points, points_en_trop = apparier(
        attendu["points_en_suspens"], compte_rendu.points_en_suspens, lambda p: p.texte
    )
    rapport.points = (len(points), len(attendu["points_en_suspens"]))
    rapport.non_attendus += [f"Point en suspens : {point.texte}" for point in points_en_trop]

    trouves = {"decisions": set(decisions), "actions": set(actions), "points_en_suspens": set(points)}
    for rubrique, identifiants in trouves.items():
        rapport.manques += [
            f"{a['id']} : {a['description']}" for a in attendu[rubrique] if a["id"] not in identifiants
        ]
    rapport.rejets = list(compte_rendu.rejets)
    rapport.corrections = list(compte_rendu.corrections)
    return rapport


def mettre_bout_a_bout(
    reunions: list[tuple[str, str, Transcription, dict, str]],
) -> tuple[str, str, Transcription, dict, str]:
    """Une seule longue réunion faite de plusieurs : transcriptions mises à la
    suite (horodatages décalés), attendus réunis (identifiants préfixés par le
    nom de la réunion). Sert à éprouver le découpage en blocs et la fusion des
    doublons, qu'une réunion de quelques minutes ne sollicite pas."""
    segments: list[Segment] = []
    attendu: dict[str, list] = {"decisions": [], "idees_ecartees": [], "actions": [], "points_en_suspens": []}
    decalage, duree_calcul = 0.0, 0.0
    for nom, _, transcription, attendu_reunion, _ in reunions:
        debut = decalage
        for s in transcription.segments:
            segments.append(Segment(s.debut + decalage, s.fin + decalage, s.texte) if s.debut >= 0 else s)
        decalage += transcription.duree_audio
        duree_calcul += transcription.duree_calcul
        fin = decalage
        for rubrique, elements in attendu_reunion.items():
            attendu[rubrique] += [{**e, "id": f"{nom}/{e['id']}", "periode": [debut, fin]} for e in elements]
    longue = Transcription(segments, duree_audio=decalage, duree_calcul=duree_calcul)
    nom = f"{len(reunions)} réunions bout à bout"
    return nom, "Réunions bout à bout", longue, attendu, "\n".join(r[4] for r in reunions)


def evaluer_corpus(
    dossier: str | Path | list[str | Path],
    client: ClientLLM,
    source: str = "propre",
    transcripteur: Transcripteur | None = None,
    bout_a_bout: bool = False,
    taille_bloc: int = TAILLE_BLOC,
    recouvrement: int = RECOUVREMENT,
) -> RapportCorpus:
    """Évalue chaque réunion du ou des dossiers. Avec ``source="reference"``,
    le compte rendu est rédigé à partir du texte exact du scénario : on mesure
    alors le modèle de langue seul, sans les erreurs de transcription. Avec
    ``bout_a_bout``, toutes les réunions forment une seule longue réunion."""
    if source not in SOURCES:
        raise ValueError(f"source inconnue : {source}")
    dossiers = [Path(d) for d in (dossier if isinstance(dossier, (list, tuple)) else [dossier])]
    rapport = RapportCorpus(source)
    travaux: list[tuple[str, str, Transcription, dict, str]] = []
    for dossier in dossiers:
        for chemin in sorted(dossier.glob("*.scenario.txt")):
            nom = chemin.name.removesuffix(".scenario.txt")
            scenario = lire_scenario(chemin)
            attendu = json.loads((dossier / f"{nom}.attendu.json").read_text(encoding="utf-8"))
            if source == "reference":
                transcription = Transcription([Segment(-1.0, -1.0, r.texte) for r in scenario.repliques])
            else:
                if transcripteur is None:
                    raise ValueError("un transcripteur est nécessaire pour évaluer à partir de l'audio")
                audio = dossier / (f"{nom}.wav" if source == "propre" else f"{nom}.bruit.wav")
                if not audio.exists():
                    raise FileNotFoundError(f"{audio} absent : lancez outils/generer_audio.py {dossier}")
                transcription = transcripteur.transcrire(audio)
            travaux.append((nom, scenario.titre, transcription, attendu, scenario.texte))

    # Toute la transcription d'abord, puis la mémoire graphique est rendue au modèle de langue.
    if transcripteur is not None and hasattr(transcripteur, "liberer"):
        transcripteur.liberer()
    if bout_a_bout:
        travaux = [mettre_bout_a_bout(travaux)]

    for nom, titre, transcription, attendu, reference in travaux:
        depart = time.perf_counter()
        compte_rendu = rediger(transcription, client, titre, taille_bloc, recouvrement)
        reunion = evaluer_compte_rendu(nom, compte_rendu, attendu)
        reunion.duree_redaction = time.perf_counter() - depart
        reunion.duree_audio = transcription.duree_audio
        reunion.duree_transcription = transcription.duree_calcul
        if source != "reference":
            reunion.erreurs_mots, reunion.mots_reference = erreurs_de_mots(reference, transcription.texte)
        rapport.reunions.append(reunion)
    return rapport
