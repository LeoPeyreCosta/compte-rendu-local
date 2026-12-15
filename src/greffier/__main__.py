"""Ligne de commande.

    greffier traiter reunion.wav            transcription + compte rendu
    greffier transcrire reunion.wav         transcription seule
    greffier rediger reunion.transcription.txt
    greffier evaluer corpus/developpement
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

from .evaluation import SOURCES, evaluer_corpus
from .pipeline import rediger
from .redaction import MODELE, RECOUVREMENT, TAILLE_BLOC, ClientOllama
from .transcription import TranscripteurWhisper, Transcription, lire_transcription


def _client(args: argparse.Namespace) -> ClientOllama:
    client = ClientOllama(modele=args.modele, url=args.url)
    if not client.disponible():
        sys.exit(f"Ollama est injoignable sur {args.url}. Lancez « ollama serve ».")
    return client


def _transcripteur(args: argparse.Namespace) -> TranscripteurWhisper:
    if importlib.util.find_spec("faster_whisper") is None:
        sys.exit("La transcription demande faster-whisper : pip install -e \".[audio]\"")
    return TranscripteurWhisper(modele=args.modele_whisper, appareil=args.appareil)


def _base(chemin: Path) -> Path:
    nom = chemin.name
    for suffixe in (".transcription.txt", ".txt", chemin.suffix):
        if nom.endswith(suffixe):
            return chemin.with_name(nom[: -len(suffixe)])
    return chemin


def _transcrire(args: argparse.Namespace) -> tuple[Path, Transcription]:
    audio = Path(args.audio)
    transcripteur = _transcripteur(args)
    transcription = transcripteur.transcrire(audio)
    transcripteur.liberer()
    sortie = Path(args.transcription) if args.transcription else _base(audio).with_suffix(".transcription.txt")
    sortie.write_text(transcription.en_texte_horodate(), encoding="utf-8")
    print(
        f"Transcription → {sortie} ({transcription.duree_audio / 60:.1f} min d'audio "
        f"en {transcription.duree_calcul:.0f} s)"
    )
    return audio, transcription


def _rediger(args: argparse.Namespace, source: Path, transcription: Transcription) -> None:
    compte_rendu = rediger(transcription, _client(args), titre=args.titre or "",
                          taille_bloc=args.taille_bloc, recouvrement=args.recouvrement)
    sortie = Path(args.sortie) if args.sortie else _base(source).with_suffix(".compte-rendu.md")
    sortie.write_text(compte_rendu.en_markdown(), encoding="utf-8")
    print(
        f"Compte rendu → {sortie} : {len(compte_rendu.decisions)} décisions, "
        f"{len(compte_rendu.actions)} actions, {len(compte_rendu.points_en_suspens)} points en suspens."
    )
    if compte_rendu.rejets or compte_rendu.corrections:
        print(
            f"Vérification : {len(compte_rendu.rejets)} proposition(s) écartée(s), "
            f"{len(compte_rendu.corrections)} correction(s) ; détail en fin de compte rendu."
        )
    print("Relisez le compte rendu avant de le diffuser.")


def _commande_transcrire(args: argparse.Namespace) -> None:
    _transcrire(args)


def _commande_rediger(args: argparse.Namespace) -> None:
    source = Path(args.fichier)
    _rediger(args, source, lire_transcription(source))


def _commande_traiter(args: argparse.Namespace) -> None:
    audio, transcription = _transcrire(args)
    _rediger(args, audio, transcription)


def _commande_evaluer(args: argparse.Namespace) -> None:
    client = _client(args)
    transcripteur = None if args.source == "reference" else _transcripteur(args)
    rapport = evaluer_corpus(
        args.dossier, client, args.source, transcripteur, args.bout_a_bout, args.taille_bloc, args.recouvrement
    )
    print(rapport.en_markdown())
    if args.details:
        for r in rapport.reunions:
            print(f"\n## {r.nom}")
            for titre, liste in (
                ("Manquants", r.manques),
                ("Fausses décisions", r.fausses_decisions),
                ("Refus correctement rapportés", r.refus_rapportes),
                ("Erreurs sur les actions", r.erreurs_actions),
                ("Non attendus (à relire : justes ou non)", r.non_attendus),
                ("Écartés à la vérification", [f"{x.rubrique} : {x.texte} ({x.motif})" for x in r.rejets]),
                ("Corrections", r.corrections),
            ):
                if liste:
                    print(f"{titre} :")
                    print("\n".join(f"  - {element}" for element in liste))


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        prog="greffier",
        description="Compte rendu de réunion 100 % local : faster-whisper puis un modèle de langue via Ollama.",
    )
    llm = argparse.ArgumentParser(add_help=False)
    llm.add_argument("--modele", default=MODELE, help=f"modèle Ollama (défaut : {MODELE})")
    llm.add_argument("--url", default="http://127.0.0.1:11434", help="adresse du serveur Ollama")
    llm.add_argument("--taille-bloc", type=int, default=TAILLE_BLOC,
                     help=f"caractères de transcription envoyés au modèle à la fois (défaut : {TAILLE_BLOC})")
    llm.add_argument("--recouvrement", type=int, default=RECOUVREMENT,
                     help=f"caractères répétés d'un bloc au suivant (défaut : {RECOUVREMENT})")
    audio = argparse.ArgumentParser(add_help=False)
    audio.add_argument("--modele-whisper", default="large-v3-turbo", help="modèle de transcription")
    audio.add_argument("--appareil", default="auto", choices=("auto", "cuda", "cpu"))
    sorties = argparse.ArgumentParser(add_help=False)
    sorties.add_argument("-o", "--sortie", help="fichier du compte rendu (Markdown)")
    sorties.add_argument("--titre", help="titre du compte rendu")

    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("transcrire", parents=[audio], help="transcrire un enregistrement")
    p.add_argument("audio")
    p.add_argument("-t", "--transcription", help="fichier de la transcription")
    p.set_defaults(fonction=_commande_transcrire)

    p = sous.add_parser("rediger", parents=[llm, sorties], help="rédiger le compte rendu d'une transcription")
    p.add_argument("fichier", help="transcription (texte, horodaté ou non)")
    p.set_defaults(fonction=_commande_rediger)

    p = sous.add_parser("traiter", parents=[audio, llm, sorties], help="transcrire puis rédiger")
    p.add_argument("audio")
    p.add_argument("-t", "--transcription", help="fichier de la transcription")
    p.set_defaults(fonction=_commande_traiter)

    p = sous.add_parser("evaluer", parents=[audio, llm], help="mesurer la qualité sur un corpus")
    p.add_argument("dossier", nargs="+", help="un ou plusieurs dossiers de réunions")
    p.add_argument("--bout-a-bout", action="store_true",
                   help="traiter toutes les réunions comme une seule longue réunion")
    p.add_argument("--source", default="propre", choices=SOURCES,
                   help="reference : texte exact du scénario ; propre / bruit : audio transcrit")
    p.add_argument("--details", action="store_true")
    p.set_defaults(fonction=_commande_evaluer)

    args = parser.parse_args(argv)
    args.fonction(args)


if __name__ == "__main__":
    main()
