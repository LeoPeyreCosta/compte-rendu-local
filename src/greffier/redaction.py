"""Rédaction du compte rendu par un modèle de langue local (Ollama).

Le modèle lit la transcription et *propose* sujets, décisions, actions et
points en suspens, chacun accompagné d'une citation. Il ne décide pas de ce
qui figure dans le compte rendu : :mod:`greffier.verification` contrôle
chaque proposition contre la transcription.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Protocol

import requests

from .transcription import Segment, Transcription

journal = logging.getLogger(__name__)

_TEXTE = {"type": "string"}
_ELEMENT = {
    "type": "object",
    "properties": {"texte": _TEXTE, "citation": _TEXTE},
    "required": ["texte", "citation"],
}
SCHEMA: dict = {
    "type": "object",
    "properties": {
        "sujets": {"type": "array", "items": _TEXTE},
        "decisions": {"type": "array", "items": _ELEMENT},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"quoi": _TEXTE, "qui": _TEXTE, "echeance": _TEXTE, "citation": _TEXTE},
                "required": ["quoi", "qui", "echeance", "citation"],
            },
        },
        "points_en_suspens": {"type": "array", "items": _ELEMENT},
    },
    "required": ["sujets", "decisions", "actions", "points_en_suspens"],
}

CONSIGNE = """Tu rédiges le compte rendu d'une réunion de travail à partir de sa transcription automatique. La transcription peut contenir des erreurs de reconnaissance et n'indique pas qui parle.
Relève :
- sujets : les sujets abordés, en quelques mots chacun ;
- decisions : ce qui a été décidé pendant la réunion, avec l'accord des participants. Une idée proposée puis écartée, ou restée sans accord, n'est PAS une décision ;
- actions : les tâches que quelqu'un s'engage à faire ou qu'on lui confie. « qui » : le prénom ou le nom tel qu'il apparaît dans la transcription, ou une chaîne vide si on ne le sait pas. « echeance » : la date ou le délai recopié tel qu'il est dit, ou une chaîne vide ;
- points_en_suspens : les questions restées sans réponse ou reportées à plus tard.
Pour chaque décision, action et point en suspens, « citation » recopie MOT POUR MOT un passage de la transcription (une phrase ou un morceau de phrase) qui le justifie.
Écris en français, de façon brève et factuelle. N'invente rien : ce qui n'est pas dans la transcription ne doit pas apparaître."""


class ClientLLM(Protocol):
    """Tout objet qui renvoie, pour un extrait de transcription, un
    dictionnaire conforme à :data:`SCHEMA`."""

    def proposer(self, transcription: str) -> dict: ...


@dataclass
class ClientOllama:
    modele: str = "mistral"
    #: 127.0.0.1 plutôt que localhost : sous Windows, localhost essaie d'abord
    #: l'IPv6 (::1), où Ollama n'écoute pas, et chaque requête perd environ
    #: 2 secondes avant de se rabattre sur l'IPv4.
    url: str = "http://127.0.0.1:11434"
    contexte: int = 8192  # jetons ; la fenêtre par défaut d'Ollama (4096) est trop courte
    delai: float = 600.0

    def disponible(self) -> bool:
        try:
            requests.get(f"{self.url}/api/tags", timeout=3).raise_for_status()
            return True
        except requests.RequestException:
            return False

    def proposer(self, transcription: str) -> dict:
        reponse = requests.post(
            f"{self.url}/api/chat",
            json={
                "model": self.modele,
                "messages": [
                    {"role": "system", "content": CONSIGNE},
                    {"role": "user", "content": f"Transcription :\n\n{transcription}"},
                ],
                "format": SCHEMA,
                "stream": False,
                "options": {"temperature": 0, "num_ctx": self.contexte},
            },
            timeout=self.delai,
        )
        reponse.raise_for_status()
        return analyser_reponse(reponse.json()["message"]["content"])


def analyser_reponse(contenu: str) -> dict:
    """Lit la réponse du modèle ; ce qui est mal formé est ignoré."""
    try:
        donnees = json.loads(contenu)
    except json.JSONDecodeError:
        bloc = re.search(r"\{.*\}", contenu, re.DOTALL)
        try:
            donnees = json.loads(bloc.group()) if bloc else {}
        except json.JSONDecodeError:
            journal.warning("Réponse du modèle illisible : %.80s", contenu)
            donnees = {}
    if not isinstance(donnees, dict):
        donnees = {}

    def chaines(valeur) -> list[str]:
        return [v.strip() for v in valeur if isinstance(v, str) and v.strip()] if isinstance(valeur, list) else []

    def objets(valeur, cles: tuple[str, ...]) -> list[dict[str, str]]:
        propres = []
        for element in valeur if isinstance(valeur, list) else []:
            if isinstance(element, dict):
                ligne: dict[str, str] = {}
                for cle in cles:
                    valeur_cle = element.get(cle)
                    ligne[cle] = valeur_cle.strip() if isinstance(valeur_cle, str) else ""
                if ligne[cles[0]]:
                    propres.append(ligne)
        return propres

    return {
        "sujets": chaines(donnees.get("sujets")),
        "decisions": objets(donnees.get("decisions"), ("texte", "citation")),
        "actions": objets(donnees.get("actions"), ("quoi", "qui", "echeance", "citation")),
        "points_en_suspens": objets(donnees.get("points_en_suspens"), ("texte", "citation")),
    }


def decouper(segments: list[Segment], taille: int = 12_000) -> list[list[Segment]]:
    """Regroupe les segments en blocs d'environ ``taille`` caractères. Le
    dernier segment d'un bloc est répété au début du suivant, pour ne pas
    couper un échange en deux."""
    blocs: list[list[Segment]] = []
    courant: list[Segment] = []
    longueur = 0
    for segment in segments:
        if courant and longueur + len(segment.texte) > taille:
            blocs.append(courant)
            courant, longueur = [courant[-1]], len(courant[-1].texte)
        courant.append(segment)
        longueur += len(segment.texte) + 1
    if courant:
        blocs.append(courant)
    return blocs


def _proches(a: str, b: str) -> bool:
    return SequenceMatcher(None, a.casefold(), b.casefold()).ratio() >= 0.85


@dataclass
class Propositions:
    sujets: list[str] = field(default_factory=list)
    decisions: list[dict[str, str]] = field(default_factory=list)
    actions: list[dict[str, str]] = field(default_factory=list)
    points_en_suspens: list[dict[str, str]] = field(default_factory=list)


def proposer(transcription: Transcription, client: ClientLLM, taille_bloc: int = 12_000) -> Propositions:
    """Interroge le modèle bloc par bloc et réunit ses propositions, sans les
    doublons qui naissent du recouvrement des blocs."""
    propositions = Propositions()
    for bloc in decouper(transcription.segments, taille_bloc):
        reponse = client.proposer("\n".join(s.texte for s in bloc))
        for sujet in reponse.get("sujets", []):
            if not any(_proches(sujet, s) for s in propositions.sujets):
                propositions.sujets.append(sujet)
        for rubrique, cle in (("decisions", "texte"), ("actions", "quoi"), ("points_en_suspens", "texte")):
            existants = getattr(propositions, rubrique)
            for element in reponse.get(rubrique, []):
                if not any(_proches(element[cle], e[cle]) for e in existants):
                    existants.append(element)
    return propositions
