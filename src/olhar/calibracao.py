"""Alvos de calibração exibidos na tela do participante.

A calibração liga a imagem do rosto a posições conhecidas na tela. É ela que
permite converter a estimativa do olhar em coordenadas (x, y) (ver D2 em
``docs/decisoes.md``).
"""

from __future__ import annotations

import math
import random

import cv2
import numpy as np


def pontos_calibracao(
    n: int = 9, margem: float = 0.1, embaralhar: bool = True, semente: int | None = None
) -> list[tuple[float, float]]:
    """Gera os alvos de calibração em coordenadas normalizadas [0, 1].

    Args:
        n: Número de pontos: 5 (centro e cantos) ou 9 (grade 3×3).
        margem: Distância mínima entre um alvo e a borda da tela, em fração.
        embaralhar: Apresentar os pontos em ordem aleatória, para que a criança
            não antecipe o próximo alvo.
        semente: Semente do embaralhamento, para reproduzir uma ordem.
    """
    a, b = margem, 1 - margem
    if n == 5:
        pontos = [(0.5, 0.5), (a, a), (b, a), (a, b), (b, b)]
    elif n == 9:
        eixo = [a, 0.5, b]
        pontos = [(x, y) for y in eixo for x in eixo]
    else:
        raise ValueError("n deve ser 5 ou 9")
    if embaralhar:
        random.Random(semente).shuffle(pontos)
    return pontos


def desenhar_alvo(
    largura: int,
    altura: int,
    ponto: tuple[float, float],
    t_s: float,
    cor_fundo: tuple[int, int, int] = (40, 40, 40),
) -> np.ndarray:
    """Desenha um alvo animado (círculo que pulsa e gira) sobre fundo neutro.

    O movimento serve de chamariz visual, sem som (ver D5 em ``docs/decisoes.md``).

    Args:
        largura, altura: Tamanho da tela em pixels.
        ponto: Posição do alvo, normalizada em [0, 1].
        t_s: Tempo desde o início do alvo, em segundos, para a animação.
        cor_fundo: Cor BGR do fundo.
    """
    tela = np.full((altura, largura, 3), cor_fundo, dtype=np.uint8)
    cx, cy = int(ponto[0] * largura), int(ponto[1] * altura)
    base = max(min(largura, altura) // 25, 8)
    raio = int(base * (1.0 + 0.35 * math.sin(2 * math.pi * 1.5 * t_s)))
    cores = [(0, 200, 255), (255, 120, 0), (80, 220, 80), (200, 80, 255)]
    for i, cor in enumerate(cores):
        inicio = (t_s * 180 + i * 90) % 360
        cv2.ellipse(tela, (cx, cy), (raio, raio), 0, inicio, inicio + 90, cor, -1, cv2.LINE_AA)
    cv2.circle(tela, (cx, cy), max(raio // 4, 2), (255, 255, 255), -1, cv2.LINE_AA)
    return tela
