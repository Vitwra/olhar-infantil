import json

import pandas as pd
import pytest

from olhar.calibracao import desenhar_alvo, pontos_calibracao
from olhar.formato import salvar_tabela_olhar, validar_tabela_olhar
from olhar.privacidade import apagar_video
from olhar.sessao import Sessao


def test_sessao_grava_arquivos(tmp_path):
    with Sessao(tmp_path, "P001", {"tela": {"largura": 1920, "altura": 1080}}) as s:
        s.frame(0, 10.0)
        s.evento("alvo_inicio", "alvo_0", (0.1, 0.9))
        s.qualidade(0, 10.0, {"n_rostos": 1, "distancia": float("nan"), "ok": 0})
    eventos = pd.read_csv(s.pasta / "eventos.csv")
    assert list(eventos["evento"]) == ["sessao_inicio", "alvo_inicio", "sessao_fim"]
    assert eventos["t_ms"].is_monotonic_increasing
    assert eventos.loc[1, "x"] == pytest.approx(0.1)
    assert pd.read_csv(s.pasta / "frames.csv").shape == (1, 2)
    meta = json.loads((s.pasta / "sessao.json").read_text(encoding="utf-8"))
    assert meta["participante"] == "P001" and "fim" in meta


def test_participante_invalido(tmp_path):
    with pytest.raises(ValueError):
        Sessao(tmp_path, "../fora", None)


def test_apagar_video_exige_olhar_estimado(tmp_path):
    (tmp_path / "video.mp4").write_bytes(b"rosto")
    with pytest.raises(RuntimeError):
        apagar_video(tmp_path)
    assert (tmp_path / "video.mp4").exists()

    (tmp_path / "olhar.parquet").write_bytes(b"")
    registro = json.loads(apagar_video(tmp_path).read_text(encoding="utf-8"))
    assert not (tmp_path / "video.mp4").exists()
    assert registro["arquivos"][0]["bytes"] == 5
    assert len(registro["arquivos"][0]["sha256"]) == 64


def tabela(**mudancas):
    dados = {
        "Participant": ["P001", "P001"],
        "Stimulus": ["s1", "s1"],
        "RecordingTime [ms]": [0.0, 33.3],
        "x_clean": [0.5, None],
        "y_clean": [0.5, None],
        "valid_mask": [1.0, 0.0],
        "gaze_class": ["left", "invalid"],
        "confidence": [0.9, 0.0],
    }
    dados.update(mudancas)
    return pd.DataFrame(dados)


def test_formato_valido(tmp_path):
    salvar_tabela_olhar(tabela(), tmp_path / "olhar.parquet")
    assert pd.read_parquet(tmp_path / "olhar.parquet").shape == (2, 8)


@pytest.mark.parametrize(
    "mudanca",
    [
        {"gaze_class": ["up", "left"]},
        {"valid_mask": [0.5, 0.0]},
        {"x_clean": [None, None]},
        {"RecordingTime [ms]": [10.0, 0.0]},
    ],
)
def test_formato_invalido(mudanca):
    with pytest.raises(ValueError):
        validar_tabela_olhar(tabela(**mudanca))


def test_pontos_calibracao():
    pontos = pontos_calibracao(9, semente=1)
    assert len(set(pontos)) == 9
    assert all(0 < x < 1 and 0 < y < 1 for x, y in pontos)
    assert pontos_calibracao(9, semente=1) == pontos


def test_desenhar_alvo():
    tela = desenhar_alvo(800, 600, (0.25, 0.75), 0.3)
    assert tela.shape == (600, 800, 3)
    assert tela[450, 200].sum() > 0 and tuple(tela[0, 0]) == (40, 40, 40)
