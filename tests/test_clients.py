"""Le contrat avec Ollama et avec faster-whisper (sans réseau ni GPU)."""

import sys
import types

import pytest

from greffier import redaction
from greffier.redaction import SCHEMA, ClientOllama
from greffier.transcription import TranscripteurWhisper


class Reponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": '{"sujets": ["Budget"], "decisions": [], "actions": [], "points_en_suspens": []}'}}


def test_requete_au_modele(monkeypatch):
    envois = []
    monkeypatch.setattr(redaction.requests, "post", lambda url, json, timeout: envois.append(json) or Reponse())
    assert ClientOllama().proposer("On parle du budget.")["sujets"] == ["Budget"]
    corps = envois[0]
    assert corps["format"] == SCHEMA
    # Ollama tronque à 4096 jetons sinon ; num_predict : pas de liste sans fin.
    assert corps["options"] == {"temperature": 0, "num_ctx": 8192, "num_predict": 3000}
    assert corps["messages"][1]["content"].endswith("On parle du budget.")


@pytest.fixture
def faux_whisper(monkeypatch):
    """Faux faster_whisper : sur « cuda », la transcription échoue comme quand
    cuBLAS manque ; sur « cpu », elle réussit."""
    appareils = []

    class Segment:
        def __init__(self, debut, fin, texte):
            self.start, self.end, self.text = debut, fin, texte

    class WhisperModel:
        def __init__(self, modele, device, compute_type):
            self.device = device
            appareils.append((device, compute_type))

        def transcribe(self, chemin, **options):
            assert options["condition_on_previous_text"] is False and options["language"] == "fr"

            def segments():
                if self.device == "cuda":
                    raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
                yield Segment(0.0, 2.5, " Bonjour à tous. ")
                yield Segment(2.5, 3.0, "  ")

            return segments(), types.SimpleNamespace(duration=3.0)

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WhisperModel))
    monkeypatch.setitem(sys.modules, "ctranslate2", types.SimpleNamespace(get_cuda_device_count=lambda: 1))
    return appareils


def test_bascule_sur_le_processeur_si_cuda_manque(faux_whisper, tmp_path):
    transcription = TranscripteurWhisper(appareil="auto").transcrire(tmp_path / "reunion.wav")
    assert faux_whisper == [("cuda", "float16"), ("cpu", "int8")]
    assert [s.texte for s in transcription.segments] == ["Bonjour à tous."]  # segment vide écarté
    assert transcription.duree_audio == 3.0


def test_cuda_demande_explicitement_ne_bascule_pas(faux_whisper, tmp_path):
    with pytest.raises(RuntimeError, match="cublas"):
        TranscripteurWhisper(appareil="cuda").transcrire(tmp_path / "reunion.wav")
