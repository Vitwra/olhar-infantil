"""Detecção de rostos com o YuNet do OpenCV (ver D6 em ``docs/decisoes.md``)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
MODELO_PADRAO = RAIZ_PROJETO / "modelos" / "face_detection_yunet_2023mar.onnx"
URL_MODELO = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)


@dataclass(frozen=True)
class Rosto:
    """Um rosto detectado em um frame.

    Attributes:
        caixa: ``(x, y, largura, altura)`` em pixels.
        pontos: Array ``(5, 2)`` com olho direito, olho esquerdo, nariz, canto
            direito e canto esquerdo da boca, em pixels. "Direito" e "esquerdo"
            são do ponto de vista da imagem, como o YuNet os devolve.
        confianca: Confiança da detecção, de 0 a 1.
    """

    caixa: tuple[float, float, float, float]
    pontos: np.ndarray
    confianca: float

    @property
    def centro(self) -> tuple[float, float]:
        """Centro da caixa do rosto, em pixels."""
        x, y, w, h = self.caixa
        return x + w / 2, y + h / 2


class DetectorRosto:
    """Detector de rostos YuNet.

    Args:
        caminho_modelo: Arquivo ``.onnx`` do YuNet.
        limiar_confianca: Detecções abaixo desse valor são descartadas.
    """

    def __init__(
        self,
        caminho_modelo: Path = MODELO_PADRAO,
        limiar_confianca: float = 0.7,
    ) -> None:
        if not Path(caminho_modelo).exists():
            raise FileNotFoundError(
                f"Modelo do detector não encontrado em {caminho_modelo}. "
                f"Baixe-o de {URL_MODELO}"
            )
        self._detector = cv2.FaceDetectorYN.create(
            str(caminho_modelo), "", (320, 320), limiar_confianca
        )
        self._tamanho: tuple[int, int] | None = None

    def detectar(self, frame: np.ndarray) -> list[Rosto]:
        """Detecta os rostos de um frame BGR."""
        altura, largura = frame.shape[:2]
        if self._tamanho != (largura, altura):
            self._detector.setInputSize((largura, altura))
            self._tamanho = (largura, altura)
        _, deteccoes = self._detector.detect(frame)
        if deteccoes is None:
            return []
        return [
            Rosto(
                caixa=tuple(float(v) for v in d[0:4]),
                pontos=d[4:14].reshape(5, 2).astype(np.float64),
                confianca=float(d[14]),
            )
            for d in deteccoes
        ]


def selecionar_rosto_principal(rostos: list[Rosto]) -> Rosto | None:
    """Escolhe o rosto da criança quando há mais de um no quadro.

    Heurística provisória: o rosto mais baixo na imagem, como no OWLET e na
    análise de Hagihara et al. (2026), já que a criança costuma estar no colo do
    responsável. O iCatcher+ usa um classificador treinado (criança × adulto);
    ele pode substituir esta função quando houver dados.
    """
    if not rostos:
        return None
    return max(rostos, key=lambda r: r.centro[1])
