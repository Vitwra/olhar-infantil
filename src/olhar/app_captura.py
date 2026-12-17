"""App de captura de uma sessão.

Uso::

    python -m olhar.app_captura --participante P001

Teclas no posicionamento:
    C       inicia a calibração (na primeira vez, passa antes pela verificação de som)
    Q, Esc  encerra a sessão

Telas:

- **Posicionamento:** imagem da webcam com a caixa do rosto e os avisos de
  qualidade, para o aplicador ajustar a posição da criança e a iluminação.
- **Verificação de som:** toca o chamariz e pergunta se ele foi ouvido.
- **Calibração:** alvos animados em tela cheia, um por vez, cada um com o som
  saindo do lado da tela onde ele está.

A gravação e a checagem de qualidade continuam em todas as telas. A
apresentação de estímulos ainda não existe, porque eles não foram definidos (ver
D5 em ``docs/decisoes.md``).
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import unicodedata
from pathlib import Path

import cv2
import numpy as np

from olhar import __version__
from olhar.calibracao import desenhar_alvo, pontos_calibracao
from olhar.captura import GravadorWebcam
from olhar.deteccao import DetectorRosto, Rosto, selecionar_rosto_principal
from olhar.qualidade import MENSAGENS, AvaliadorQualidade, MetricasQualidade
from olhar.sessao import Sessao
from olhar.som import Som

JANELA = "olhar-infantil"
CINZA = (200, 200, 200)
VERDE = (0, 220, 0)
LARANJA = (0, 180, 255)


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


def escrever(
    tela: np.ndarray,
    linhas: list[tuple[str, tuple[int, int, int]]],
    x: int = 30,
    y: int = 50,
    escala: float = 1.0,
) -> None:
    """Escreve linhas de texto na tela, uma abaixo da outra."""
    for i, (texto, cor) in enumerate(linhas):
        # As fontes do OpenCV só desenham ASCII: os acentos são removidos.
        texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
        cv2.putText(tela, texto, (x, y + int(45 * escala) * i), cv2.FONT_HERSHEY_SIMPLEX,
                    escala, cor, 2, cv2.LINE_AA)


def tela_mensagem(largura: int, altura: int,
                  linhas: list[tuple[str, tuple[int, int, int]]]) -> np.ndarray:
    """Tela escura com uma mensagem centralizada na vertical."""
    tela = np.full((altura, largura, 3), 30, dtype=np.uint8)
    escrever(tela, linhas, x=largura // 10, y=altura // 2 - 45 * len(linhas) // 2, escala=1.2)
    return tela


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
        linhas = [("Analisando...", CINZA)]
    elif metricas.ok:
        linhas = [("Qualidade OK", VERDE)]
    else:
        linhas = [(MENSAGENS.get(p, p), LARANJA) for p in metricas.problemas]
    linhas.append(("C: calibrar   Q/Esc: encerrar", CINZA))
    escrever(tela, linhas)
    return tela


class App:
    """Estado e laço principal de uma sessão de captura."""

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.largura, self.altura = tamanho_tela()
        self.detector = DetectorRosto()
        self.avaliador = AvaliadorQualidade()
        self.som = Som(volume=args.volume, ativo=not args.sem_som)
        self.sessao = Sessao(
            Path(args.saida),
            args.participante,
            {"tela": {"largura": self.largura, "altura": self.altura},
             "versao_app": __version__},
        )
        self._registrar_som()
        self.gravador = GravadorWebcam(self.sessao, camera=args.camera)

        self.estado = "posicionamento"
        self.som_verificado = not self.som.ativo
        self.alvos: list[tuple[float, float]] = []
        self.alvo_atual = 0
        self.inicio_alvo_ms: float | None = None  # None: o alvo atual ainda não foi exibido
        self.n_calibracoes = 0

        self.ultimo_analisado = -1
        self.rostos: list[Rosto] = []
        self.principal: Rosto | None = None
        self.metricas: MetricasQualidade | None = None

    def _registrar_som(self) -> None:
        self.sessao.atualizar_metadados(
            som={"ativo": self.som.ativo, "disponivel": self.som.disponivel,
                 "volume": self.som.volume, "estereo": True}
        )

    # ----- transições -------------------------------------------------------

    def iniciar_verificacao_som(self) -> None:
        self.estado = "verificacao_som"
        self.sessao.evento("verificacao_som_inicio")
        self.som.tocar(0.5)

    def iniciar_calibracao(self) -> None:
        self.n_calibracoes += 1
        self.alvos = pontos_calibracao(self.args.pontos)
        self.sessao.evento("calibracao_inicio", f"calibracao_{self.n_calibracoes}")
        self.estado = "calibracao"
        self.alvo_atual = 0
        self.inicio_alvo_ms = None

    def avancar_alvo(self) -> None:
        self.sessao.evento("alvo_fim", f"alvo_{self.alvo_atual}", self.alvos[self.alvo_atual])
        self.alvo_atual += 1
        self.inicio_alvo_ms = None
        if self.alvo_atual >= len(self.alvos):
            self.sessao.evento("calibracao_fim", f"calibracao_{self.n_calibracoes}")
            self.estado = "posicionamento"

    # ----- teclas -----------------------------------------------------------

    def tratar_tecla(self, tecla: int) -> bool:
        """Trata uma tecla. Devolve ``False`` quando a sessão deve terminar."""
        letra = chr(tecla).lower() if 0 < tecla < 128 else ""
        esc = tecla == 27

        if self.estado in ("posicionamento", "calibracao") and (letra == "q" or esc):
            return False
        if self.estado == "posicionamento" and letra == "c" and self.gravador.pronta.is_set():
            if self.som_verificado:
                self.iniciar_calibracao()
            else:
                self.iniciar_verificacao_som()
        elif self.estado == "verificacao_som":
            if letra == "s":
                self.sessao.evento("verificacao_som", "ouviu")
                self.som_verificado = True
                self.iniciar_calibracao()
            elif letra == "r":
                self.som.tocar(0.5)
            elif letra == "n":
                self.sessao.evento("verificacao_som", "nao_ouviu")
                self.estado = "som_falhou"
            elif esc:
                self.estado = "posicionamento"
        elif self.estado == "som_falhou":
            if letra == "r":
                self.iniciar_verificacao_som()
            elif letra == "p":
                self.sessao.evento("verificacao_som", "prosseguiu_sem_som")
                self.som.ativo = False
                self.som_verificado = True
                self._registrar_som()
                self.iniciar_calibracao()
            elif esc:
                self.estado = "posicionamento"
        return True

    # ----- desenho ----------------------------------------------------------

    def desenhar(self, agora: float) -> np.ndarray:
        L, A = self.largura, self.altura
        if self.estado == "calibracao":
            t_s = 0.0 if self.inicio_alvo_ms is None else (agora - self.inicio_alvo_ms) / 1000
            return desenhar_alvo(L, A, self.alvos[self.alvo_atual], t_s)
        if self.estado == "verificacao_som":
            return tela_mensagem(L, A, [
                ("Verificação de som", VERDE),
                ("Um som acabou de tocar. Você ouviu?", CINZA),
                ("", CINZA),
                ("S: ouvi o som     R: tocar de novo     N: não ouvi", CINZA),
                ("Esc: voltar", CINZA),
            ])
        if self.estado == "som_falhou":
            return tela_mensagem(L, A, [
                ("O som não foi ouvido", LARANJA),
                ("Confira o volume e a saída de áudio do computador.", CINZA),
                ("", CINZA),
                ("R: testar de novo     P: prosseguir sem som     Esc: voltar", CINZA),
            ])
        ultimo = self.gravador.ultimo_frame()
        if ultimo is None:
            return tela_mensagem(L, A, [("Abrindo a câmera...", CINZA),
                                        ("Q/Esc: encerrar", CINZA)])
        return tela_posicionamento(ultimo[2], self.rostos, self.principal, self.metricas, L, A)

    # ----- laço principal ---------------------------------------------------

    def analisar_ultimo_frame(self) -> None:
        ultimo = self.gravador.ultimo_frame()
        if ultimo is None or ultimo[0] == self.ultimo_analisado:
            return
        indice, t_ms, frame = ultimo
        self.rostos = self.detector.detectar(frame)
        self.principal = selecionar_rosto_principal(self.rostos)
        self.metricas = self.avaliador.avaliar(frame, self.rostos, self.principal, t_ms)
        self.sessao.qualidade(indice, t_ms, self.metricas.como_linha())
        self.ultimo_analisado = indice

    def executar(self) -> Path:
        """Roda a sessão até o aplicador encerrar e devolve a pasta gravada."""
        self.gravador.iniciar()
        cv2.namedWindow(JANELA, cv2.WINDOW_NORMAL)
        cv2.setWindowProperty(JANELA, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        try:
            while True:
                if self.gravador.erro is not None:
                    raise self.gravador.erro
                self.analisar_ultimo_frame()

                agora = self.sessao.relogio.agora_ms()
                if (
                    self.estado == "calibracao"
                    and self.inicio_alvo_ms is not None
                    and agora - self.inicio_alvo_ms >= self.args.tempo_alvo * 1000
                ):
                    self.avancar_alvo()

                novo_alvo = self.estado == "calibracao" and self.inicio_alvo_ms is None
                cv2.imshow(JANELA, self.desenhar(agora))
                tecla = cv2.waitKey(1) & 0xFF
                if novo_alvo:
                    # Registrado depois de o alvo ir para a tela; a latência do
                    # monitor e da saída de áudio não é medida.
                    ponto = self.alvos[self.alvo_atual]
                    self.inicio_alvo_ms = self.sessao.evento(
                        "alvo_inicio", f"alvo_{self.alvo_atual}", ponto
                    )
                    self.som.tocar(ponto[0])
                if tecla != 255 and not self.tratar_tecla(tecla):
                    break
        finally:
            if self.estado == "calibracao":
                self.sessao.evento("calibracao_interrompida", f"calibracao_{self.n_calibracoes}")
            self.gravador.parar()
            self.som.fechar()
            self.sessao.fechar()
            cv2.destroyAllWindows()
        return self.sessao.pasta


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Grava uma sessão de captura do olhar.")
    parser.add_argument("--participante", required=True,
                        help="Identificador do participante (nunca o nome da criança)")
    parser.add_argument("--camera", type=int, default=0, help="Índice da webcam")
    parser.add_argument("--pontos", type=int, choices=(5, 9), default=9,
                        help="Número de alvos de calibração")
    parser.add_argument("--tempo-alvo", type=float, default=2.0,
                        help="Segundos que cada alvo fica na tela")
    parser.add_argument("--volume", type=float, default=0.5,
                        help="Volume do som dos alvos, de 0 a 1")
    parser.add_argument("--sem-som", action="store_true",
                        help="Desliga o som (por exemplo, para hipersensibilidade auditiva)")
    parser.add_argument("--saida", default="sessoes", help="Pasta onde as sessões são gravadas")
    args = parser.parse_args(argv)
    if not 0 <= args.volume <= 1:
        parser.error("--volume deve estar entre 0 e 1")
    pasta = App(args).executar()
    print(f"Sessão gravada em {pasta}")


if __name__ == "__main__":
    main()
