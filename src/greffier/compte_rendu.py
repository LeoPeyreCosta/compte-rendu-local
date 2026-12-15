"""Le compte rendu : son contenu et sa mise en forme en Markdown."""

from __future__ import annotations

from dataclasses import dataclass, field

from .transcription import horodatage


@dataclass
class Element:
    """Une décision ou un point en suspens, avec le passage qui le justifie."""

    texte: str
    citation: str
    instant: float | None = None  # position de la citation dans l'audio, en secondes


@dataclass
class Action:
    quoi: str
    qui: str
    echeance: str
    citation: str
    instant: float | None = None
    #: Le nom du responsable a été prononcé, mais loin du passage cité.
    qui_a_verifier: bool = False


@dataclass
class Rejet:
    """Une proposition du modèle écartée à la vérification."""

    rubrique: str
    texte: str
    motif: str


@dataclass
class CompteRendu:
    sujets: list[str] = field(default_factory=list)
    decisions: list[Element] = field(default_factory=list)
    actions: list[Action] = field(default_factory=list)
    points_en_suspens: list[Element] = field(default_factory=list)
    #: Propositions écartées (citation introuvable dans la transcription).
    rejets: list[Rejet] = field(default_factory=list)
    #: Responsables ou échéances retirés car absents de la transcription.
    corrections: list[str] = field(default_factory=list)
    titre: str = ""
    duree_audio: float = 0.0

    def en_markdown(self) -> str:
        lignes = [f"# Compte rendu{' : ' + self.titre if self.titre else ''}", ""]
        origine = "transcription automatique"
        if self.duree_audio:
            origine += f" d'un enregistrement de {_duree(self.duree_audio)}"
        lignes += [
            f"Rédigé à partir d'une {origine}. Chaque décision, action et point en "
            "suspens renvoie au passage de la transcription qui le justifie. "
            "À relire avant diffusion.",
            "",
            "## Sujets abordés",
            "",
        ]
        lignes += [f"- {sujet}" for sujet in self.sujets] or ["Aucun sujet relevé."]
        lignes += ["", "## Décisions", ""]
        lignes += [
            f"{i}. {d.texte}{_source(d.instant)}\n   > {d.citation}"
            for i, d in enumerate(self.decisions, start=1)
        ] or ["Aucune décision relevée."]
        lignes += ["", "## Actions", ""]
        if self.actions:
            lignes += ["| Action | Responsable | Échéance | Passage |", "|---|---|---|---|"]
            lignes += [
                f"| {_cellule(a.quoi)} | {_responsable(a)} "
                f"| {_cellule(a.echeance) or 'non précisée'} "
                f"| {horodatage(a.instant) if a.instant is not None else ''} |"
                for a in self.actions
            ]
        else:
            lignes.append("Aucune action relevée.")
        lignes += ["", "## Points en suspens", ""]
        lignes += [
            f"- {p.texte}{_source(p.instant)}\n  > {p.citation}" for p in self.points_en_suspens
        ] or ["Aucun point en suspens relevé."]
        if self.rejets or self.corrections:
            lignes += ["", "## Vérification", ""]
            lignes += [f"- {r.rubrique} écartée ({r.motif}) : {r.texte}" for r in self.rejets]
            lignes += [f"- {c}" for c in self.corrections]
        return "\n".join(lignes) + "\n"


def _source(instant: float | None) -> str:
    return f" ({horodatage(instant)})" if instant is not None and instant >= 0 else ""


def _responsable(action: Action) -> str:
    if not action.qui:
        return "non précisé"
    return _cellule(action.qui) + (" (à vérifier)" if action.qui_a_verifier else "")


def _cellule(texte: str) -> str:
    return texte.replace("|", "/").replace("\n", " ")


def _duree(secondes: float) -> str:
    minutes, sec = divmod(round(secondes), 60)
    return f"{minutes} min {sec:02d} s" if minutes else f"{sec} s"
