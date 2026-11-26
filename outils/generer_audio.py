"""Fabrique l'audio des réunions fictives avec les voix françaises de Windows.

    python outils/generer_audio.py corpus/developpement

Pour chaque ``nom.scenario.txt``, écrit ``nom.wav`` (voix seules) et
``nom.bruit.wav`` (même audio avec un bruit de fond, rapport signal sur bruit
de 10 dB). L'audio n'est pas versionné : ce script le régénère à l'identique
(pauses et bruit tirés avec une graine fixe).

Nécessite Windows 10 ou 11 avec les voix Julie, Paul et Hortense (fr-FR) et
numpy (installé avec l'option « audio »).
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from greffier.scenario import lire_scenario  # noqa: E402

FREQUENCE = 16_000
#: Variantes de voix : (hauteur, débit) en SSML.
VARIANTES = {"": ("+0%", "+0%"), "grave": ("-15%", "-5%"), "vive": ("+8%", "+8%")}
SIGNAL_SUR_BRUIT_DB = 10.0
POWERSHELL = Path(__file__).with_name("synthese_windows.ps1")


def _ssml(texte: str, variante: str) -> str:
    hauteur, debit = VARIANTES[variante]
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="fr-FR">'
        f'<prosody pitch="{hauteur}" rate="{debit}">{escape(texte)}</prosody></speak>'
    )


def _lire_wav(chemin: Path) -> np.ndarray:
    with wave.open(str(chemin)) as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, FREQUENCE):
            raise ValueError(f"{chemin} : format inattendu (16 kHz, mono, 16 bits attendu)")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)


def _ecrire_wav(chemin: Path, signal: np.ndarray) -> None:
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FREQUENCE)
        w.writeframes(np.clip(signal, -32768, 32767).astype(np.int16).tobytes())


def generer(chemin_scenario: Path) -> None:
    scenario = lire_scenario(chemin_scenario)
    nom = chemin_scenario.name.removesuffix(".scenario.txt")
    hasard = random.Random(nom)  # graine fixe : même audio à chaque génération
    with tempfile.TemporaryDirectory() as dossier:
        elements = []
        for i, replique in enumerate(scenario.repliques):
            voix, _, variante = scenario.voix[replique.locuteur].partition("-")
            elements.append({
                "voix": voix,
                "ssml": _ssml(replique.texte, variante),
                "fichier": str(Path(dossier) / f"{i:04d}.wav"),
            })
        liste = Path(dossier) / "liste.json"
        liste.write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(POWERSHELL), "-Liste", str(liste)],
            check=True,
        )
        morceaux = []
        for element in elements:
            morceaux.append(_lire_wav(Path(element["fichier"])))
            pause = hasard.uniform(0.4, 0.9)
            morceaux.append(np.zeros(int(pause * FREQUENCE), dtype=np.float32))
    signal = np.concatenate(morceaux)
    _ecrire_wav(chemin_scenario.with_name(f"{nom}.wav"), signal)

    generateur = np.random.default_rng(hasard.randrange(2**32))
    puissance = float(np.mean(signal**2))
    bruit = generateur.normal(0.0, 1.0, signal.shape).astype(np.float32)
    bruit *= np.sqrt(puissance / 10 ** (SIGNAL_SUR_BRUIT_DB / 10))
    _ecrire_wav(chemin_scenario.with_name(f"{nom}.bruit.wav"), signal + bruit)
    print(f"{nom} : {len(signal) / FREQUENCE / 60:.1f} min, {len(scenario.repliques)} répliques")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier", type=Path)
    args = parser.parse_args()
    for chemin in sorted(args.dossier.glob("*.scenario.txt")):
        generer(chemin)


if __name__ == "__main__":
    main()
