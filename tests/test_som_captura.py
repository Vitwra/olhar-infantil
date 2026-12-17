import io
import sys
import time
import wave

import cv2
import numpy as np
import pandas as pd
import pytest

from olhar.captura import GravadorWebcam
from olhar.sessao import Sessao
from olhar.som import Som, gerar_chamariz


def ler_wav(dados):
    with wave.open(io.BytesIO(dados)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (2, 2, 44100)
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2)


def test_chamariz_sai_do_lado_do_alvo():
    esquerda = ler_wav(gerar_chamariz(posicao_x=0.0))
    direita = ler_wav(gerar_chamariz(posicao_x=1.0))
    centro = ler_wav(gerar_chamariz(posicao_x=0.5))
    assert np.abs(esquerda[:, 1]).max() == 0 and np.abs(esquerda[:, 0]).max() > 0
    assert np.abs(direita[:, 0]).max() == 0 and np.abs(direita[:, 1]).max() > 0
    assert np.array_equal(centro[:, 0], centro[:, 1])


def test_chamariz_volume():
    assert np.abs(ler_wav(gerar_chamariz(volume=0.0))).max() == 0
    forte = np.abs(ler_wav(gerar_chamariz(volume=1.0))).max()
    fraco = np.abs(ler_wav(gerar_chamariz(volume=0.25))).max()
    assert forte <= 32767 and fraco == pytest.approx(forte / 4, rel=0.01)
    with pytest.raises(ValueError):
        gerar_chamariz(volume=1.5)


def test_som_desligado_nao_toca():
    som = Som(ativo=False)
    assert som.tocar(0.2) is False
    som.fechar()


@pytest.mark.skipif(sys.platform != "win32", reason="winsound só existe no Windows")
def test_som_cria_e_apaga_arquivos_temporarios():
    som = Som(volume=0.0)
    assert som.tocar(0.1) is True
    pasta = som._pasta
    assert any(pasta.iterdir())
    som.fechar()
    assert not pasta.exists()


def test_gravador_registra_frames_e_camera_pronta(tmp_path):
    # Um vídeo sintético faz o papel da webcam.
    video = tmp_path / "entrada.avi"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 30, (64, 48))
    for i in range(20):
        w.write(np.full((48, 64, 3), i * 10, dtype=np.uint8))
    w.release()

    sessao = Sessao(tmp_path / "sessoes", "P001")
    g = GravadorWebcam(sessao, camera=str(video), backends=[cv2.CAP_ANY])
    g.iniciar()
    assert g.pronta.wait(timeout=10)
    for _ in range(100):  # o vídeo acaba e o gravador para sozinho
        if g.erro is not None:
            break
        time.sleep(0.05)
    g.parar()
    sessao.fechar()

    assert "parou de enviar" in str(g.erro)
    frames = pd.read_csv(sessao.pasta / "frames.csv")
    assert list(frames["frame"]) == list(range(20))
    eventos = pd.read_csv(sessao.pasta / "eventos.csv")
    pronta = eventos[eventos.evento == "camera_pronta"]
    assert len(pronta) == 1
    assert pronta["t_ms"].iloc[0] == pytest.approx(frames["t_ms"].iloc[0], abs=0.01)
    cap = cv2.VideoCapture(str(sessao.pasta / "video.mp4"))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 20
    cap.release()


def test_gravador_camera_inexistente(tmp_path):
    sessao = Sessao(tmp_path, "P001")
    g = GravadorWebcam(sessao, camera=str(tmp_path / "nao_existe.avi"), backends=[cv2.CAP_ANY])
    g.iniciar()
    g._thread.join(timeout=10)
    sessao.fechar()
    assert isinstance(g.erro, RuntimeError) and not g.pronta.is_set()
