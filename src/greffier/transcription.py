"""Transcription de l'audio avec faster-whisper, sur la machine.

faster-whisper est une dépendance optionnelle (option « audio ») : la
rédaction d'un compte rendu à partir d'une transcription existante, et les
tests, n'en ont pas besoin.
"""

from __future__ import annotations

import gc
import logging
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

journal = logging.getLogger(__name__)


@dataclass(frozen=True)
class Segment:
    debut: float  # secondes
    fin: float
    texte: str


@dataclass
class Transcription:
    segments: list[Segment] = field(default_factory=list)
    duree_audio: float = 0.0
    duree_calcul: float = 0.0

    @property
    def texte(self) -> str:
        return "\n".join(s.texte for s in self.segments)

    def en_texte_horodate(self) -> str:
        return "\n".join(f"[{horodatage(s.debut)}] {s.texte}" for s in self.segments) + "\n"


def horodatage(secondes: float) -> str:
    minutes, sec = divmod(int(secondes), 60)
    heures, minutes = divmod(minutes, 60)
    return f"{heures}:{minutes:02d}:{sec:02d}" if heures else f"{minutes:02d}:{sec:02d}"


_LIGNE = re.compile(r"^\[(?:(?P<h>\d+):)?(?P<m>\d{1,2}):(?P<s>\d{2})\]\s*(?P<texte>.*)$")


def lire_transcription(source: str | Path) -> Transcription:
    """Relit une transcription horodatée (« [01:23] texte ») ou un texte brut,
    dont chaque ligne non vide devient un segment sans horodatage."""
    segments: list[Segment] = []
    for ligne in Path(source).read_text(encoding="utf-8").splitlines():
        if not ligne.strip():
            continue
        m = _LIGNE.match(ligne.strip())
        if m:
            debut = int(m.group("h") or 0) * 3600 + int(m.group("m")) * 60 + int(m.group("s"))
            segments.append(Segment(float(debut), float(debut), m.group("texte").strip()))
        else:
            segments.append(Segment(-1.0, -1.0, ligne.strip()))
    return Transcription(segments)


class Transcripteur(Protocol):
    def transcrire(self, chemin: Path) -> Transcription: ...


def _bibliotheques_cuda_pip() -> None:
    """Sous Windows, ctranslate2 (moteur de faster-whisper) cherche cuBLAS 12
    dans le PATH. Si le paquet pip ``nvidia-cublas-cu12`` est installé, ses DLL
    sont ajoutées au chemin de recherche : pas besoin du CUDA Toolkit complet."""
    if sys.platform != "win32":
        return
    try:
        import nvidia  # type: ignore[import-not-found]
    except ImportError:
        return
    for racine in nvidia.__path__:
        for dossier in Path(racine).glob("*/bin"):
            os.environ["PATH"] = f"{dossier}{os.pathsep}{os.environ['PATH']}"
            os.add_dll_directory(str(dossier))


@dataclass
class TranscripteurWhisper:
    """Transcription locale par faster-whisper. Le modèle est téléchargé une
    fois depuis Hugging Face puis lu sur le disque ; avec la variable
    d'environnement ``HF_HUB_OFFLINE=1``, aucune requête n'est faite."""

    modele: str = "large-v3-turbo"
    appareil: str = "auto"  # « auto », « cuda » ou « cpu »
    langue: str = "fr"
    _whisper: Any = field(default=None, init=False, repr=False)  # faster_whisper.WhisperModel
    _appareil_charge: str = field(default="", init=False, repr=False)

    def _charger(self, appareil: str) -> None:
        from faster_whisper import WhisperModel

        calcul = "float16" if appareil == "cuda" else "int8"
        self._whisper = WhisperModel(self.modele, device=appareil, compute_type=calcul)
        self._appareil_charge = appareil

    def _appareil_voulu(self) -> str:
        if self.appareil != "auto":
            return self.appareil
        import ctranslate2

        return "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"

    def _decoder(self, chemin: Path):
        segments, info = self._whisper.transcribe(
            str(chemin),
            language=self.langue,
            vad_filter=True,  # les silences ne sont pas transcrits
            # Conditionner chaque fenêtre de 30 s sur le texte déjà transcrit
            # (réglage par défaut) a fait sauter une phrase entière en fin de
            # réunion sur le corpus de contrôle. Sans ce conditionnement, elle
            # est transcrite.
            condition_on_previous_text=False,
        )
        return list(segments), info  # le calcul a lieu pendant le parcours

    def transcrire(self, chemin: Path) -> Transcription:
        _bibliotheques_cuda_pip()
        appareil = self._appareil_voulu()
        if self._whisper is None or self._appareil_charge != appareil:
            self._charger(appareil)
        depart = time.perf_counter()
        try:
            segments, info = self._decoder(chemin)
        except RuntimeError as erreur:
            if appareil != "cuda" or self.appareil == "cuda":
                raise
            # Carte présente mais bibliothèques CUDA absentes : on bascule sur le processeur.
            journal.warning("GPU inutilisable (%s) : transcription sur le processeur.", erreur)
            self._charger("cpu")
            segments, info = self._decoder(chemin)
        return Transcription(
            [Segment(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()],
            duree_audio=info.duration,
            duree_calcul=time.perf_counter() - depart,
        )

    def liberer(self) -> None:
        """Rend la mémoire graphique avant d'appeler le modèle de langue."""
        self._whisper = None
        gc.collect()
