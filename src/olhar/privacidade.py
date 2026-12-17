"""Exclusão do vídeo da sessão, mantendo só os dados do olhar (ver D3)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ARQUIVOS_COM_ROSTO = ("video.mp4",)
REGISTRO_EXCLUSAO = "exclusao_video.json"


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def apagar_video(pasta_sessao: Path, forcar: bool = False) -> Path:
    """Apaga os arquivos da sessão que mostram o rosto e registra a exclusão.

    Por padrão, só apaga se o olhar já foi estimado (``olhar.parquet`` existe),
    para não perder a sessão inteira por engano.

    Args:
        pasta_sessao: Pasta da sessão.
        forcar: Apagar mesmo sem ``olhar.parquet``.

    Returns:
        O caminho do registro de exclusão (``exclusao_video.json``).
    """
    pasta_sessao = Path(pasta_sessao)
    if not forcar and not (pasta_sessao / "olhar.parquet").exists():
        raise RuntimeError(
            "O olhar ainda não foi estimado nesta sessão (falta olhar.parquet). "
            "Use forcar=True para apagar mesmo assim."
        )
    apagados = []
    for nome in ARQUIVOS_COM_ROSTO:
        caminho = pasta_sessao / nome
        if caminho.exists():
            apagados.append(
                {"arquivo": nome, "sha256": _sha256(caminho), "bytes": caminho.stat().st_size}
            )
            caminho.unlink()
    registro = pasta_sessao / REGISTRO_EXCLUSAO
    registro.write_text(
        json.dumps(
            {
                "apagado_em": datetime.now(timezone.utc).isoformat(),
                "forcado": forcar,
                "arquivos": apagados,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return registro
