"""Som dos alvos de calibração (ver D5 em ``docs/decisoes.md``).

O som é gerado pelo próprio código (dois tons suaves, sem arquivos externos) e
sai mais forte do lado da tela onde o alvo está, para "sair" do alvo.

A reprodução usa o ``winsound``, que já vem com o Python no Windows. Em outros
sistemas o som fica indisponível e a calibração segue só com o estímulo visual.
"""

from __future__ import annotations

import io
import math
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

TAXA = 44100


def gerar_chamariz(
    volume: float = 0.5, posicao_x: float = 0.5, duracao_s: float = 0.6
) -> bytes:
    """Gera um WAV estéreo com dois tons ascendentes e decaimento suave.

    Args:
        volume: Amplitude de 0 a 1. O padrão é moderado, pensando em crianças
            com hipersensibilidade auditiva.
        posicao_x: Posição horizontal do alvo em [0, 1]: 0 só no alto-falante
            esquerdo, 1 só no direito, 0,5 igual nos dois.
        duracao_s: Duração total do som.

    Returns:
        O conteúdo de um arquivo WAV de 16 bits.
    """
    if not 0 <= volume <= 1:
        raise ValueError("volume deve estar entre 0 e 1")
    n = int(TAXA * duracao_s)
    t = np.arange(n) / TAXA
    metade = n // 2
    freq = np.where(np.arange(n) < metade, 660.0, 990.0)  # mi e si: intervalo de quinta
    fase = 2 * np.pi * np.cumsum(freq) / TAXA
    onda = np.sin(fase) + 0.3 * np.sin(2 * fase)  # um harmônico deixa o som menos "puro"
    # Cada tom começa com um ataque curto (sem estalo) e decai exponencialmente.
    t_tom = np.where(np.arange(n) < metade, t, t - t[metade])
    envelope = np.minimum(t_tom / 0.01, 1.0) * np.exp(-t_tom * 6)
    mono = onda * envelope / 1.3 * volume

    # Panorâmica de potência constante.
    angulo = min(max(posicao_x, 0.0), 1.0) * math.pi / 2
    estereo = np.stack([mono * math.cos(angulo), mono * math.sin(angulo)], axis=1)
    amostras = (estereo * 32767).astype("<i2")

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(TAXA)
        wav.writeframes(amostras.tobytes())
    return buffer.getvalue()


class Som:
    """Toca o chamariz sem bloquear a interface.

    Args:
        volume: Amplitude de 0 a 1.
        ativo: ``False`` desliga o som (por exemplo, para uma criança com
            hipersensibilidade auditiva).
    """

    def __init__(self, volume: float = 0.5, ativo: bool = True) -> None:
        self.volume = volume
        self.disponivel = sys.platform == "win32"
        self.ativo = ativo and self.disponivel
        self._pasta = Path(tempfile.mkdtemp(prefix="olhar_som_"))
        self._arquivos: dict[float, Path] = {}

    def _arquivo(self, posicao_x: float) -> Path:
        # O winsound não toca áudio da memória de forma assíncrona; por isso
        # cada som é gravado uma vez num arquivo temporário.
        chave = round(posicao_x, 3)
        if chave not in self._arquivos:
            caminho = self._pasta / f"chamariz_{chave:.3f}.wav"
            caminho.write_bytes(gerar_chamariz(self.volume, chave))
            self._arquivos[chave] = caminho
        return self._arquivos[chave]

    def tocar(self, posicao_x: float = 0.5) -> bool:
        """Toca o chamariz e devolve ``True`` se o som foi de fato disparado."""
        if not self.ativo:
            return False
        import winsound

        winsound.PlaySound(
            str(self._arquivo(posicao_x)), winsound.SND_FILENAME | winsound.SND_ASYNC
        )
        return True

    def fechar(self) -> None:
        """Para o som e apaga os arquivos temporários."""
        if self.disponivel:
            import winsound

            winsound.PlaySound(None, 0)
        for caminho in self._arquivos.values():
            caminho.unlink(missing_ok=True)
        self._pasta.rmdir()
