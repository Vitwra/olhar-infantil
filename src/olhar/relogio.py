"""Relógio único da sessão, compartilhado por frames e eventos."""

from __future__ import annotations

import time


class Relogio:
    """Mede o tempo em milissegundos desde o início da sessão.

    Usa ``time.perf_counter_ns``, que é monotônico: não volta no tempo se o
    relógio do sistema for ajustado durante a sessão.
    """

    def __init__(self) -> None:
        self._inicio_ns = time.perf_counter_ns()

    def agora_ms(self) -> float:
        """Retorna os milissegundos decorridos desde a criação do relógio."""
        return (time.perf_counter_ns() - self._inicio_ns) / 1e6
