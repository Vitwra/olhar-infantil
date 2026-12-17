"""Gravação da webcam em uma thread separada, com timestamp por frame."""

from __future__ import annotations

import threading

import cv2
import numpy as np

from olhar.sessao import Sessao


class GravadorWebcam:
    """Lê a webcam, grava ``video.mp4`` e registra o timestamp de cada frame.

    A leitura fica numa thread própria, para que a interface (alvos de
    calibração, estímulos) não atrase a captura. O timestamp é tomado logo
    depois de ``grab()``, antes da decodificação do frame, para ficar o mais
    perto possível do instante da captura. Ele ainda inclui a latência da
    câmera e do driver, que não é medida aqui.

    Args:
        sessao: Sessão onde os arquivos são gravados.
        camera: Índice da webcam.
        largura, altura: Resolução pedida à webcam (ela pode usar outra).
        fps: Taxa pedida à webcam.
    """

    def __init__(
        self,
        sessao: Sessao,
        camera: int = 0,
        largura: int = 640,
        altura: int = 480,
        fps: float = 30.0,
    ) -> None:
        self._sessao = sessao
        self._cap = cv2.VideoCapture(camera)
        if not self._cap.isOpened():
            raise RuntimeError(f"Não foi possível abrir a webcam {camera}")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, largura)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, altura)
        self._cap.set(cv2.CAP_PROP_FPS, fps)

        ok, frame = self._cap.read()
        if not ok:
            self._cap.release()
            raise RuntimeError("A webcam abriu, mas não devolveu nenhum frame")
        self.altura, self.largura = frame.shape[:2]
        fps_camera = self._cap.get(cv2.CAP_PROP_FPS) or fps
        # O fps do arquivo de vídeo é só nominal; os tempos reais estão em frames.csv.
        self._writer = cv2.VideoWriter(
            str(sessao.pasta / "video.mp4"),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps_camera,
            (self.largura, self.altura),
        )
        sessao.atualizar_metadados(
            camera={"indice": camera, "largura": self.largura, "altura": self.altura,
                    "fps_nominal": fps_camera}
        )

        self._trava = threading.Lock()
        self._ultimo: tuple[int, float, np.ndarray] | None = None
        self._parar = threading.Event()
        self._thread = threading.Thread(target=self._laco, daemon=True)
        self.erro: Exception | None = None

    def iniciar(self) -> None:
        """Começa a gravar."""
        self._thread.start()

    def _laco(self) -> None:
        indice = 0
        try:
            while not self._parar.is_set():
                if not self._cap.grab():
                    raise RuntimeError("A webcam parou de enviar frames")
                t_ms = self._sessao.relogio.agora_ms()
                ok, frame = self._cap.retrieve()
                if not ok:
                    continue
                self._writer.write(frame)
                self._sessao.frame(indice, t_ms)
                with self._trava:
                    self._ultimo = (indice, t_ms, frame)
                indice += 1
        except Exception as e:  # repassado à interface, que encerra a sessão
            self.erro = e

    def ultimo_frame(self) -> tuple[int, float, np.ndarray] | None:
        """Devolve ``(indice, t_ms, frame)`` do frame mais recente, ou ``None``."""
        with self._trava:
            return self._ultimo

    def parar(self) -> None:
        """Para a gravação e fecha o vídeo."""
        self._parar.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5)
        self._writer.release()
        self._cap.release()
