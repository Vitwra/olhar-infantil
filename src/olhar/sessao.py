"""Pasta e arquivos de uma sessão de gravação (ver ``docs/formato_saida.md``)."""

from __future__ import annotations

import csv
import json
import math
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from olhar.relogio import Relogio

COLUNAS_EVENTOS = ("t_ms", "evento", "nome", "x", "y")
COLUNAS_QUALIDADE = (
    "frame",
    "t_ms",
    "n_rostos",
    "distancia",
    "deslocamento",
    "rotacao_graus",
    "movimento",
    "movimento_janela",
    "brilho",
    "assimetria_brilho",
    "ok",
)


def _formatar(valor: Any) -> Any:
    if isinstance(valor, float):
        return "" if math.isnan(valor) else f"{valor:.4f}"
    return valor


class Sessao:
    """Cria a pasta da sessão e grava eventos, timestamps e métricas.

    Todos os arquivos usam o mesmo ``Relogio``. Os métodos podem ser chamados de
    threads diferentes (captura e interface).

    Args:
        raiz: Pasta onde as sessões são criadas.
        participante: Identificador do participante (não use o nome da criança).
        metadados: Informações extras para ``sessao.json``.
    """

    def __init__(self, raiz: Path, participante: str, metadados: dict[str, Any] | None = None):
        if not participante or any(c in participante for c in '\\/:*?"<>|'):
            raise ValueError("Identificador de participante inválido")
        self.participante = participante
        self.relogio = Relogio()
        carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.pasta = Path(raiz) / f"{participante}_{carimbo}"
        self.pasta.mkdir(parents=True, exist_ok=False)
        self._trava = threading.Lock()

        self._metadados: dict[str, Any] = {
            "participante": participante,
            "inicio": datetime.now().astimezone().isoformat(),
            **(metadados or {}),
        }
        self._salvar_metadados()

        self._arq_frames = (self.pasta / "frames.csv").open("w", newline="", encoding="utf-8")
        self._frames = csv.writer(self._arq_frames)
        self._frames.writerow(("frame", "t_ms"))

        self._arq_eventos = (self.pasta / "eventos.csv").open("w", newline="", encoding="utf-8")
        self._eventos = csv.writer(self._arq_eventos)
        self._eventos.writerow(COLUNAS_EVENTOS)

        self._arq_qualidade = (self.pasta / "qualidade.csv").open("w", newline="", encoding="utf-8")
        self._qualidade = csv.DictWriter(self._arq_qualidade, fieldnames=COLUNAS_QUALIDADE)
        self._qualidade.writeheader()

        self.evento("sessao_inicio")

    def _salvar_metadados(self) -> None:
        (self.pasta / "sessao.json").write_text(
            json.dumps(self._metadados, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def atualizar_metadados(self, **campos: Any) -> None:
        """Acrescenta campos a ``sessao.json``."""
        with self._trava:
            self._metadados.update(campos)
            self._salvar_metadados()

    def frame(self, indice: int, t_ms: float) -> None:
        """Registra o timestamp de um frame gravado no vídeo."""
        with self._trava:
            self._frames.writerow((indice, f"{t_ms:.3f}"))

    def evento(
        self,
        evento: str,
        nome: str = "",
        ponto: tuple[float, float] | None = None,
        t_ms: float | None = None,
    ) -> float:
        """Registra um evento e devolve o instante registrado."""
        t = self.relogio.agora_ms() if t_ms is None else t_ms
        x, y = ("", "") if ponto is None else (f"{ponto[0]:.4f}", f"{ponto[1]:.4f}")
        with self._trava:
            self._eventos.writerow((f"{t:.3f}", evento, nome, x, y))
            self._arq_eventos.flush()
        return t

    def qualidade(self, indice: int, t_ms: float, linha: dict[str, Any]) -> None:
        """Registra as métricas de qualidade de um frame."""
        registro = {"frame": indice, "t_ms": f"{t_ms:.3f}"}
        registro.update({k: _formatar(v) for k, v in linha.items() if k in COLUNAS_QUALIDADE})
        with self._trava:
            self._qualidade.writerow(registro)

    def fechar(self) -> None:
        """Registra o fim da sessão e fecha os arquivos."""
        self.evento("sessao_fim")
        self.atualizar_metadados(fim=datetime.now().astimezone().isoformat())
        with self._trava:
            for arquivo in (self._arq_frames, self._arq_eventos, self._arq_qualidade):
                arquivo.close()

    def __enter__(self) -> "Sessao":
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()
