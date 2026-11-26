"""Scénarios de réunions fictives : le texte que lisent les voix de synthèse.

Format d'un fichier ``nom.scenario.txt`` ::

    titre: Réunion de service du CCAS — plan grand froid
    voix: NADIA=Julie, PAUL=Paul, KARIM=Paul-grave
    ---
    NADIA: Bonjour à tous. On commence par le plan grand froid.
    PAUL: D'accord.

Le texte des répliques, mis bout à bout, sert de transcription de
référence pour mesurer les erreurs de la reconnaissance vocale.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Replique:
    locuteur: str
    texte: str


@dataclass
class Scenario:
    titre: str
    voix: dict[str, str] = field(default_factory=dict)
    repliques: list[Replique] = field(default_factory=list)

    @property
    def texte(self) -> str:
        """Transcription de référence : les répliques, sans les noms des locuteurs."""
        return "\n".join(r.texte for r in self.repliques)


_REPLIQUE = re.compile(r"^(?P<locuteur>[A-ZÀ-ÖØ-Þ-]+)\s*:\s*(?P<texte>.+)$")


def lire_scenario(source: str | Path) -> Scenario:
    contenu = Path(source).read_text(encoding="utf-8")
    entete, separateur, corps = contenu.partition("\n---\n")
    if not separateur:
        raise ValueError(f"{source} : séparateur « --- » absent entre l'en-tête et les répliques")
    scenario = Scenario(titre="")
    for ligne in entete.splitlines():
        cle, _, valeur = ligne.partition(":")
        if cle.strip() == "titre":
            scenario.titre = valeur.strip()
        elif cle.strip() == "voix":
            for paire in valeur.split(","):
                locuteur, _, voix = paire.partition("=")
                scenario.voix[locuteur.strip()] = voix.strip()
    for numero, ligne in enumerate(corps.splitlines(), start=1):
        if not ligne.strip():
            continue
        m = _REPLIQUE.match(ligne.strip())
        if not m:
            raise ValueError(f"{source}, réplique {numero} : format « LOCUTEUR: texte » attendu")
        if m.group("locuteur") not in scenario.voix:
            raise ValueError(f"{source} : pas de voix pour {m.group('locuteur')}")
        scenario.repliques.append(Replique(m.group("locuteur"), m.group("texte").strip()))
    return scenario
