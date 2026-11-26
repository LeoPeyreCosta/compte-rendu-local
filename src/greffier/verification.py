"""Vérification des propositions du modèle contre la transcription.

Le modèle peut se tromper de trois façons dangereuses pour un compte rendu :
attribuer à la réunion une phrase qui n'y a pas été dite, confier une tâche
à quelqu'un qui n'a jamais été nommé, inventer une échéance. Le code ne
retient donc que :

* les décisions, actions et points en suspens dont la citation se retrouve
  dans la transcription (à quelques mots près : le modèle recopie rarement
  à la lettre ; une citation qui assemble plusieurs phrases est vérifiée
  phrase par phrase) ;
* les responsables et les échéances dont les mots figurent dans la
  transcription ; sinon le champ est vidé (« non précisé ») et la correction
  est signalée. Un pronom (« Je ») n'est pas un responsable : sans
  identification des locuteurs, on ne sait pas qui parle.

Une citation retrouvée prouve que le passage existe, pas qu'il dit ce que le
modèle en conclut : une décision mal interprétée passe la vérification.
C'est pourquoi le compte rendu affiche la citation à côté de chaque élément.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

from .compte_rendu import Action, CompteRendu, Element, Rejet
from .redaction import Propositions
from .transcription import Transcription

#: Mots ignorés quand on vérifie un responsable ou une échéance.
MOTS_VIDES = frozenset("le la les l de du des d au aux a et en un une pour par sur ici".split())
#: Un responsable fait de ces seuls mots n'en est pas un : pronoms (« Je »,
#: « J' ») et formules que le modèle écrit au lieu de laisser le champ vide.
NON_RESPONSABLES = frozenset(
    "je j moi tu toi il elle on nous vous ils elles lui eux me m te t se s "
    # « De mon côté », « moi-même » : celui qui parle, dont on ignore le nom.
    "mon ma mes cote meme memes "
    "non specifie specifiee precise precisee identifie identifiee inconnu inconnue "
    "aucun aucune personne na nc".split()
)
#: Idem pour une échéance.
NON_ECHEANCES = frozenset(
    "non specifie specifiee precise precisee definie defini inconnue inconnu aucune aucun na nc".split()
)


def _vide(texte: str, mots_sans_valeur: frozenset[str]) -> bool:
    return all(m in mots_sans_valeur or m in MOTS_VIDES for m in normaliser(texte))
#: Ressemblance minimale (0 à 1) entre la citation et un passage de la transcription.
SEUIL_CITATION = 0.8
#: En dessous, une citation (« c'est décidé ») se retrouverait n'importe où.
MOTS_MIN_CITATION = 4


def normaliser(texte: str) -> list[str]:
    """Mots en minuscules, sans accents ni ponctuation : « L'équipe ! » → [l, equipe]."""
    texte = texte.casefold().replace("œ", "oe").replace("æ", "ae")
    texte = "".join(
        c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn"
    )
    return re.findall(r"[a-z0-9]+", texte)


@dataclass
class Index:
    """Les mots de la transcription, avec l'instant du segment de chacun."""

    mots: list[str]
    instants: list[float]
    frequences: Counter[str]

    @classmethod
    def construire(cls, transcription: Transcription) -> Index:
        mots: list[str] = []
        instants: list[float] = []
        for segment in transcription.segments:
            for mot in normaliser(segment.texte):
                mots.append(mot)
                instants.append(segment.debut)
        return cls(mots, instants, Counter(mots))

    def contient(self, texte: str) -> bool:
        """Vrai si chaque mot significatif du texte figure dans la transcription."""
        return all(self.frequences[m] for m in normaliser(texte) if m not in MOTS_VIDES)


def localiser(citation: str, index: Index) -> int | None:
    """Position (en mots) du passage de la transcription le plus proche de la
    citation, ou None s'il n'en existe pas d'assez proche.

    Pour ne pas comparer la citation à chaque fenêtre de la transcription, on
    part des occurrences de ses trois mots les plus rares."""
    cible = normaliser(citation)
    n = len(cible)
    if n < MOTS_MIN_CITATION:
        return None
    presents = [(index.frequences[m], k, m) for k, m in enumerate(cible) if index.frequences[m]]
    debuts: set[int] = set()
    for _, k, mot in sorted(presents)[:3]:
        debuts |= {i - k for i, m in enumerate(index.mots) if m == mot}
    comparateur = SequenceMatcher(None, autojunk=False)
    comparateur.set_seq2(cible)
    meilleur, position = 0.0, None
    for debut in debuts:
        for decalage in range(-2, 3):
            d = max(0, debut + decalage)
            for taille in range(max(1, n - 3), n + 4):
                comparateur.set_seq1(index.mots[d : d + taille])
                if comparateur.real_quick_ratio() <= meilleur or comparateur.quick_ratio() <= meilleur:
                    continue
                score = comparateur.ratio()
                if score > meilleur:
                    meilleur, position = score, d
    return position if meilleur >= SEUIL_CITATION else None


def localiser_citation(citation: str, index: Index) -> int | None:
    """Comme :func:`localiser`, mais phrase par phrase : le modèle assemble
    souvent deux phrases proches (« Je suis d'accord. La mise en production
    est reportée… ») en sautant ce qui les sépare. Chaque phrase assez longue
    pour être vérifiée doit se retrouver ; la position est celle de la plus
    longue."""
    phrases = [p for p in re.split(r"[.!?;…]+", citation) if len(normaliser(p)) >= MOTS_MIN_CITATION]
    if len(phrases) <= 1:
        return localiser(citation, index)
    positions = [localiser(p, index) for p in phrases]
    if any(p is None for p in positions):
        return None
    return positions[max(range(len(phrases)), key=lambda i: len(normaliser(phrases[i])))]


def verifier(propositions: Propositions, transcription: Transcription) -> CompteRendu:
    index = Index.construire(transcription)
    compte_rendu = CompteRendu(sujets=list(propositions.sujets), duree_audio=transcription.duree_audio)

    def instant(position: int) -> float | None:
        valeur = index.instants[position] if position < len(index.instants) else -1.0
        return valeur if valeur >= 0 else None

    def citation_retrouvee(rubrique: str, texte: str, citation: str) -> int | None:
        if not citation:
            compte_rendu.rejets.append(Rejet(rubrique, texte, "sans citation"))
            return None
        position = localiser_citation(citation, index)
        if position is None:
            motif = (
                "citation trop courte pour être vérifiée"
                if len(normaliser(citation)) < MOTS_MIN_CITATION
                else "citation introuvable dans la transcription"
            )
            compte_rendu.rejets.append(Rejet(rubrique, texte, motif))
        return position

    for rubrique, source, cible in (
        ("Décision", propositions.decisions, compte_rendu.decisions),
        ("Point en suspens", propositions.points_en_suspens, compte_rendu.points_en_suspens),
    ):
        for p in source:
            position = citation_retrouvee(rubrique, p["texte"], p["citation"])
            if position is not None:
                cible.append(Element(p["texte"], p["citation"], instant(position)))

    for p in propositions.actions:
        position = citation_retrouvee("Action", p["quoi"], p["citation"])
        if position is None:
            continue
        qui = "" if _vide(p["qui"], NON_RESPONSABLES) else p["qui"]
        echeance = "" if _vide(p["echeance"], NON_ECHEANCES) else p["echeance"]
        if qui and not index.contient(qui):
            compte_rendu.corrections.append(
                f"Responsable « {qui} » retiré de l'action « {p['quoi']} » : absent de la transcription."
            )
            qui = ""
        if echeance and not index.contient(echeance):
            compte_rendu.corrections.append(
                f"Échéance « {echeance} » retirée de l'action « {p['quoi']} » : absente de la transcription."
            )
            echeance = ""
        compte_rendu.actions.append(Action(p["quoi"], qui, echeance, p["citation"], instant(position)))
    return compte_rendu
