"""Checagem de qualidade da gravação, frame a frame.

As métricas seguem os seis fatores de Hagihara et al. (2026), que reduziram o
desempenho de todos os classificadores de olhar avaliados: distância até a
câmera, deslocamento lateral, rotação do rosto, movimento do rosto, brilho e
assimetria de brilho. Aqui elas são calculadas a partir do detector de rosto,
para poderem rodar ao vivo.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import cv2
import numpy as np

from olhar.deteccao import Rosto


@dataclass(frozen=True)
class LimitesQualidade:
    """Faixas aceitáveis para cada métrica.

    Os valores padrão são provisórios, escolhidos para uma webcam de 640×480 com
    a criança a cerca de 60 cm. Devem ser ajustados com dados reais.
    """

    distancia_min: float = 0.12
    distancia_max: float = 0.50
    deslocamento_max: float = 0.35
    rotacao_max_graus: float = 20.0
    movimento_max: float = 0.15
    brilho_min: float = 60.0
    brilho_max: float = 220.0
    assimetria_max: float = 0.35
    permitir_varios_rostos: bool = True


@dataclass
class MetricasQualidade:
    """Métricas de um frame. Os campos são ``nan`` quando não há rosto."""

    n_rostos: int
    distancia: float = math.nan
    deslocamento: float = math.nan
    rotacao_graus: float = math.nan
    movimento: float = math.nan
    brilho: float = math.nan
    assimetria_brilho: float = math.nan
    problemas: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """``True`` se nenhuma métrica saiu dos limites."""
        return not self.problemas

    def como_linha(self) -> dict[str, float | int]:
        """Converte para uma linha de ``qualidade.csv`` (sem a lista de problemas)."""
        linha = asdict(self)
        linha.pop("problemas")
        linha["ok"] = int(self.ok)
        return linha


def rotacao_graus(rosto: Rosto) -> float:
    """Inclinação lateral da cabeça (roll), pelo ângulo da linha entre os olhos."""
    (x1, y1), (x2, y2) = rosto.pontos[0], rosto.pontos[1]
    # Os dois olhos podem vir em qualquer ordem horizontal; o ângulo é medido
    # sempre do olho mais à esquerda da imagem para o mais à direita.
    if x2 < x1:
        x1, y1, x2, y2 = x2, y2, x1, y1
    return math.degrees(math.atan2(y2 - y1, x2 - x1))


def brilho_e_assimetria(cinza: np.ndarray, rosto: Rosto) -> tuple[float, float]:
    """Brilho médio do rosto e assimetria de brilho entre suas duas metades.

    O rosto é dividido na vertical pela posição do nariz. A assimetria é a
    diferença absoluta entre o brilho das metades, dividida pelo brilho médio.
    """
    altura, largura = cinza.shape[:2]
    x, y, w, h = rosto.caixa
    x0, y0 = max(int(x), 0), max(int(y), 0)
    x1, y1 = min(int(x + w), largura), min(int(y + h), altura)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return math.nan, math.nan
    regiao = cinza[y0:y1, x0:x1].astype(np.float64)
    corte = int(round(rosto.pontos[2][0])) - x0
    corte = min(max(corte, 1), regiao.shape[1] - 1)
    brilho = float(regiao.mean())
    esquerda = float(regiao[:, :corte].mean())
    direita = float(regiao[:, corte:].mean())
    assimetria = abs(esquerda - direita) / brilho if brilho > 0 else math.nan
    return brilho, assimetria


def avaliar_frame(
    frame: np.ndarray,
    rostos: list[Rosto],
    principal: Rosto | None,
    centro_anterior: tuple[float, float] | None,
    limites: LimitesQualidade = LimitesQualidade(),
) -> MetricasQualidade:
    """Calcula as métricas de qualidade de um frame BGR.

    Args:
        frame: Frame da webcam.
        rostos: Todos os rostos detectados no frame.
        principal: O rosto da criança (ver ``selecionar_rosto_principal``).
        centro_anterior: Centro do rosto principal no frame analisado antes,
            para medir o movimento; ``None`` se não havia rosto.
        limites: Faixas aceitáveis de cada métrica.
    """
    metricas = MetricasQualidade(n_rostos=len(rostos))
    if principal is None:
        metricas.problemas.append("sem_rosto")
        return metricas

    largura_img = frame.shape[1]
    x, _, w, _ = principal.caixa
    cx, cy = principal.centro

    metricas.distancia = w / largura_img
    metricas.deslocamento = abs(cx - largura_img / 2) / (largura_img / 2)
    metricas.rotacao_graus = rotacao_graus(principal)
    if centro_anterior is not None and w > 0:
        dx, dy = cx - centro_anterior[0], cy - centro_anterior[1]
        metricas.movimento = math.hypot(dx, dy) / w
    cinza = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    metricas.brilho, metricas.assimetria_brilho = brilho_e_assimetria(cinza, principal)

    p = metricas.problemas
    if len(rostos) > 1 and not limites.permitir_varios_rostos:
        p.append("varios_rostos")
    if metricas.distancia < limites.distancia_min:
        p.append("longe")
    elif metricas.distancia > limites.distancia_max:
        p.append("perto")
    if metricas.deslocamento > limites.deslocamento_max:
        p.append("fora_do_centro")
    if abs(metricas.rotacao_graus) > limites.rotacao_max_graus:
        p.append("cabeca_inclinada")
    if not math.isnan(metricas.movimento) and metricas.movimento > limites.movimento_max:
        p.append("movimento")
    if not math.isnan(metricas.brilho):
        if metricas.brilho < limites.brilho_min:
            p.append("escuro")
        elif metricas.brilho > limites.brilho_max:
            p.append("claro_demais")
    if (
        not math.isnan(metricas.assimetria_brilho)
        and metricas.assimetria_brilho > limites.assimetria_max
    ):
        p.append("luz_desigual")
    return metricas


MENSAGENS = {
    "sem_rosto": "Rosto não detectado",
    "varios_rostos": "Mais de um rosto no quadro",
    "longe": "Criança longe da câmera",
    "perto": "Criança perto demais da câmera",
    "fora_do_centro": "Criança fora do centro",
    "cabeca_inclinada": "Cabeça muito inclinada",
    "movimento": "Muito movimento",
    "escuro": "Rosto escuro",
    "claro_demais": "Rosto claro demais",
    "luz_desigual": "Iluminação desigual no rosto",
}
