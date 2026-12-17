"""App de captura de uma sessão.

Uso::

    python -m olhar.app_captura --participante P001

Teclas:
    C       inicia a calibração
    Q, Esc  encerra a sessão

A tela tem dois modos:

- **Posicionamento:** mostra a imagem da webcam com a caixa do rosto e os avisos
  de qualidade, para o aplicador ajustar a posição da criança e a iluminação.
- **Calibração:** alvos animados em tela cheia, um por vez.

A gravação e a checagem de qualidade continuam nos dois modos. A apresentação
de estímulos ainda não existe, porque eles não foram definidos (ver D5 em
``docs/decisoes.md``).
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import unicodedata
from pathlib import Path

import cv2
import numpy as np

from olhar.calibracao import desenhar_alvo, pontos_calibracao
from olhar.captura import GravadorWebcam
from olhar.deteccao import DetectorRosto, Rosto, selecionar_rosto_principal
from olhar.qualidade import MENSAGENS, LimitesQualidade, MetricasQualidade, avaliar_frame
from olhar.sessao import Sessao

JANELA = "olhar-infantil"


def tamanho_tela() -> tuple[int, int]:
    """Resolução da tela principal, em pixels físicos."""
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDPIAware()
        return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
    import tkinter

    raiz = tkinter.Tk()
    raiz.withdraw()
    tamanho = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
    raiz.destroy()
    return tamanho


def tela_posicionamento(
    frame: np.ndarray,
    rostos: list[Rosto],
    principal: Rosto | None,
    metricas: MetricasQualidade | None,
    largura: int,
    altura: int,
) -> np.ndarray:
    """Imagem da webcam espelhada, com o rosto marcado e os avisos de qualidade."""
    img = frame.copy()
    for rosto in rostos:
        x, y, w, h = (int(v) for v in rosto.caixa)
        cor = (0, 200, 0) if rosto is principal else (160, 160, 160)
        cv2.rectangle(img, (x, y), (x + w, y + h), cor, 2)
        for px, py in rosto.pontos.astype(int):
            cv2.circle(img, (px, py), 2, cor, -1)
    img = cv2.flip(img, 1)  # espelhado, como um espelho para quem está na frente

    escala = min(largura / img.shape[1], altura / img.shape[0])
    img = cv2.resize(img, (int(img.shape[1] * escala), int(img.shape[0] * escala)))
    tela = np.zeros((altura, largura, 3), dtype=np.uint8)
    y0, x0 = (altura - img.shape[0]) // 2, (largura - img.shape[1]) // 2
    tela[y0 : y0 + img.shape[0], x0 : x0 + img.shape[1]] = img

    if metricas is None:
        linhas, cor = ["Aguardando a webcam..."], (200, 200, 200)
    elif metricas.ok:
        linhas, cor = ["Qualidade OK"], (0, 220, 0)
    else:
        linhas, cor = [MENSAGENS.get(p, p) for p in metricas.problemas], (0, 180, 255)
    linhas.append("C: calibrar   Q/Esc: encerrar")
    for i, texto in enumerate(linhas):
        # As fontes do OpenCV só desenham ASCII: os acentos são removidos.
        texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
        cv2.putText(tela, texto, (30, 50 + 40 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                    cor if i < len(linhas) - 1 else (200, 200, 200), 2, cv2.LINE_AA)
    return tela


def executar(args: argparse.Namespace) -> Path:
    """Roda uma sessão completa e devolve a pasta onde ela foi gravada."""
    largura, altura = tamanho_tela()
    detector = DetectorRosto()
    limites = LimitesQualidade()
    sessao = Sessao(
        Path(args.saida),
        args.participante,
        {"tela": {"largura": largura, "altura": altura}, "versao_app": "0.1.0"},
    )
    gravador = GravadorWebcam(sessao, camera=args.camera)
    gravador.iniciar()

    cv2.namedWindow(JANELA, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(JANELA, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    alvos: list[tuple[float, float]] = []
    alvo_atual: int | None = None
    inicio_alvo_ms: float | None = None  # None: o alvo atual ainda não foi exibido
    ultimo_analisado = -1
    centro_anterior: tuple[float, float] | None = None
    rostos: list[Rosto] = []
    principal: Rosto | None = None
    metricas: MetricasQualidade | None = None
    n_calibracoes = 0

    try:
        while True:
            if gravador.erro is not None:
                raise gravador.erro

            ultimo = gravador.ultimo_frame()
            if ultimo is not None and ultimo[0] != ultimo_analisado:
                indice, t_ms, frame = ultimo
                rostos = detector.detectar(frame)
                principal = selecionar_rosto_principal(rostos)
                metricas = avaliar_frame(frame, rostos, principal, centro_anterior, limites)
                centro_anterior = principal.centro if principal else None
                sessao.qualidade(indice, t_ms, metricas.como_linha())
                ultimo_analisado = indice

            agora = sessao.relogio.agora_ms()
            if (
                alvo_atual is not None
                and inicio_alvo_ms is not None
                and agora - inicio_alvo_ms >= args.tempo_alvo * 1000
            ):
                sessao.evento("alvo_fim", f"alvo_{alvo_atual}", alvos[alvo_atual])
                alvo_atual += 1
                inicio_alvo_ms = None
                if alvo_atual >= len(alvos):
                    sessao.evento("calibracao_fim", f"calibracao_{n_calibracoes}")
                    alvo_atual = None

            if alvo_atual is None:
                if ultimo is None:
                    tela = np.zeros((altura, largura, 3), dtype=np.uint8)
                else:
                    tela = tela_posicionamento(ultimo[2], rostos, principal, metricas,
                                               largura, altura)
                cv2.imshow(JANELA, tela)
                tecla = cv2.waitKey(1) & 0xFF
            else:
                novo_alvo = inicio_alvo_ms is None
                t_s = 0.0 if novo_alvo else (agora - inicio_alvo_ms) / 1000
                cv2.imshow(JANELA, desenhar_alvo(largura, altura, alvos[alvo_atual], t_s))
                tecla = cv2.waitKey(1) & 0xFF
                if novo_alvo:
                    # Registrado depois de o alvo ir para a tela; a latência do
                    # monitor não é medida.
                    inicio_alvo_ms = sessao.evento(
                        "alvo_inicio", f"alvo_{alvo_atual}", alvos[alvo_atual]
                    )

            if tecla in (ord("q"), ord("Q"), 27):
                break
            if tecla in (ord("c"), ord("C")) and alvo_atual is None:
                n_calibracoes += 1
                alvos = pontos_calibracao(args.pontos)
                sessao.evento("calibracao_inicio", f"calibracao_{n_calibracoes}")
                alvo_atual = 0
                inicio_alvo_ms = None
    finally:
        if alvo_atual is not None:
            sessao.evento("calibracao_interrompida", f"calibracao_{n_calibracoes}")
        gravador.parar()
        sessao.fechar()
        cv2.destroyAllWindows()
    return sessao.pasta


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Grava uma sessão de captura do olhar.")
    parser.add_argument("--participante", required=True,
                        help="Identificador do participante (nunca o nome da criança)")
    parser.add_argument("--camera", type=int, default=0, help="Índice da webcam")
    parser.add_argument("--pontos", type=int, choices=(5, 9), default=9,
                        help="Número de alvos de calibração")
    parser.add_argument("--tempo-alvo", type=float, default=2.0,
                        help="Segundos que cada alvo fica na tela")
    parser.add_argument("--saida", default="sessoes", help="Pasta onde as sessões são gravadas")
    args = parser.parse_args(argv)
    pasta = executar(args)
    print(f"Sessão gravada em {pasta}")


if __name__ == "__main__":
    main()
