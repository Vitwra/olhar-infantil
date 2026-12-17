"""Formato de ``olhar.parquet``, compatível com o ``cilia_clean.parquet``.

Ver ``docs/formato_saida.md``.
"""

from __future__ import annotations

import pandas as pd

CLASSES_OLHAR = ("left", "right", "away", "invalid")

COLUNAS_OLHAR = {
    "Participant": "string",
    "Stimulus": "string",
    "RecordingTime [ms]": "float64",
    "x_clean": "float64",
    "y_clean": "float64",
    "valid_mask": "float64",
    "gaze_class": "string",
    "confidence": "float64",
}


def validar_tabela_olhar(df: pd.DataFrame) -> pd.DataFrame:
    """Confere as colunas e os valores de uma tabela de olhar e padroniza os tipos.

    Raises:
        ValueError: Se faltar coluna ou algum valor estiver fora do esperado.
    """
    faltando = [c for c in COLUNAS_OLHAR if c not in df.columns]
    if faltando:
        raise ValueError(f"Colunas faltando: {faltando}")
    df = df[list(COLUNAS_OLHAR)].astype(COLUNAS_OLHAR)

    classes_invalidas = set(df["gaze_class"].dropna()) - set(CLASSES_OLHAR)
    if classes_invalidas:
        raise ValueError(f"Classes de olhar desconhecidas: {sorted(classes_invalidas)}")
    if not df["valid_mask"].isin([0.0, 1.0]).all():
        raise ValueError("valid_mask deve conter apenas 0.0 ou 1.0")
    for coluna in ("x_clean", "y_clean"):
        validos = df.loc[df["valid_mask"] == 1.0, coluna]
        if validos.isna().any():
            raise ValueError(f"{coluna} vazio em amostra marcada como válida")
    if not df["RecordingTime [ms]"].is_monotonic_increasing:
        raise ValueError("RecordingTime [ms] deve estar em ordem crescente")
    return df


def salvar_tabela_olhar(df: pd.DataFrame, caminho) -> None:
    """Valida e grava a tabela de olhar em Parquet."""
    validar_tabela_olhar(df).to_parquet(caminho, index=False)
