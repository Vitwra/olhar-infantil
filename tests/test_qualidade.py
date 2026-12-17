import math

import numpy as np
import pytest

from olhar.deteccao import Rosto, selecionar_rosto_principal
from olhar.qualidade import (
    AvaliadorQualidade,
    LimitesQualidade,
    avaliar_frame,
    brilho_e_assimetria,
    rotacao_graus,
)


def rosto(x=270, y=190, w=100, h=100, olhos=((295, 220), (345, 220)), nariz=(320, 245)):
    pontos = np.array([olhos[0], olhos[1], nariz, (300, 270), (340, 270)], dtype=float)
    return Rosto(caixa=(x, y, w, h), pontos=pontos, confianca=0.9)


def frame_cinza(valor=128, largura=640, altura=480):
    return np.full((altura, largura, 3), valor, dtype=np.uint8)


def test_rotacao_zero_com_olhos_nivelados():
    assert rotacao_graus(rosto()) == pytest.approx(0.0)


def test_rotacao_independe_da_ordem_dos_olhos():
    r1 = rosto(olhos=((295, 220), (345, 270)))
    r2 = rosto(olhos=((345, 270), (295, 220)))
    assert rotacao_graus(r1) == pytest.approx(45.0)
    assert rotacao_graus(r2) == pytest.approx(45.0)


def test_assimetria_detecta_metade_escura():
    frame = frame_cinza(200)
    frame[:, :320] = 50  # metade esquerda da imagem escura; o nariz está em x=320
    import cv2

    brilho, assimetria = brilho_e_assimetria(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), rosto())
    assert brilho == pytest.approx(125.0)
    assert assimetria == pytest.approx(150 / 125)


def test_frame_bom_passa():
    m = avaliar_frame(frame_cinza(), [rosto()], rosto(), centro_anterior=(320, 240))
    assert m.ok, m.problemas
    assert m.distancia == pytest.approx(100 / 640)
    assert m.deslocamento == pytest.approx(0.0)
    assert m.movimento == pytest.approx(0.0)


def test_sem_rosto():
    m = avaliar_frame(frame_cinza(), [], None, None)
    assert m.problemas == ["sem_rosto"]
    assert math.isnan(m.distancia)
    assert m.como_linha()["ok"] == 0


@pytest.mark.parametrize(
    ("r", "frame", "anterior", "problema"),
    [
        (rosto(x=300, w=40, h=40, olhos=((310, 205), (330, 205)), nariz=(320, 210)),
         frame_cinza(), None, "longe"),
        (rosto(x=10), frame_cinza(), None, "fora_do_centro"),
        (rosto(olhos=((295, 200), (345, 240))), frame_cinza(), None, "cabeca_inclinada"),
        (rosto(), frame_cinza(20), None, "escuro"),
    ],
)
def test_problemas(r, frame, anterior, problema):
    m = avaliar_frame(frame, [r], r, anterior)
    assert problema in m.problemas


def test_movimento_frame_a_frame_nao_gera_aviso_sozinho():
    m = avaliar_frame(frame_cinza(), [rosto()], rosto(), centro_anterior=(220, 240))
    assert m.movimento == pytest.approx(1.0)
    assert "movimento" not in m.problemas


def test_movimento_acumulado_na_janela():
    av = AvaliadorQualidade(LimitesQualidade(janela_movimento_ms=500, movimento_janela_max=0.3))
    frame = frame_cinza()
    # Passos de 0,12 largura de rosto (12 px) a cada 33 ms: o aviso dispara no
    # 3º passo, quando a soma (0,36) passa de 0,3.
    problemas = []
    for i in range(6):
        d = 12 * i
        r = rosto(x=270 + d, olhos=((295 + d, 220), (345 + d, 220)), nariz=(320 + d, 245))
        m = av.avaliar(frame, [r], r, t_ms=33.0 * i)
        problemas.append("movimento" in m.problemas)
    assert problemas == [False, False, False, True, True, True]
    assert m.movimento_janela == pytest.approx(0.6)


def test_movimento_antigo_sai_da_janela():
    av = AvaliadorQualidade(LimitesQualidade(janela_movimento_ms=500, movimento_janela_max=0.3))
    frame = frame_cinza()
    av.avaliar(frame, [rosto()], rosto(), t_ms=0)
    longe = rosto(x=320, olhos=((345, 220), (395, 220)), nariz=(370, 245))
    assert "movimento" in av.avaliar(frame, [longe], longe, t_ms=33).problemas
    # 600 ms depois, parado: o salto já saiu da janela.
    assert av.avaliar(frame, [longe], longe, t_ms=633).movimento_janela == pytest.approx(0.0)


def test_varios_rostos_configuravel():
    r = rosto()
    outro = rosto(y=10)
    assert avaliar_frame(frame_cinza(), [r, outro], r, None).ok
    limites = LimitesQualidade(permitir_varios_rostos=False)
    assert "varios_rostos" in avaliar_frame(frame_cinza(), [r, outro], r, None, limites).problemas


def test_rosto_principal_e_o_mais_baixo():
    adulto = rosto(y=20)
    crianca = rosto(y=300)
    assert selecionar_rosto_principal([adulto, crianca]) is crianca
    assert selecionar_rosto_principal([]) is None
