"""Gravação da webcam em uma thread separada, com timestamp por frame."""

from __future__ import annotations

import sys
import threading

import cv2
import numpy as np

from olhar.sessao import Sessao


def backends_padrao() -> list[int]:
    """Ordem em que os modos de acesso à câmera são tentados.

    No Windows, o DirectShow abriu a câmera em 1,3–2,2 s, contra 5,3–5,7 s do
    Media Foundation (o padrão do OpenCV), e entregou frames mais regulares, sem
    duplicados (teste de 17/12/2026, ver o diário). O Media Foundation fica como
    alternativa.
    """
    if sys.platform == "win32":
        return [cv2.CAP_DSHOW, cv2.CAP_MSMF]
    return [cv2.CAP_ANY]


class GravadorWebcam:
    """Lê a webcam, grava ``video.mp4`` e registra o timestamp de cada frame.

    A câmera é aberta e lida numa thread própria, para que a interface não
    trave enquanto ela abre nem atrase a captura. Quando o primeiro frame chega,
    o evento ``camera_pronta`` é registrado e ``pronta`` é sinalizado.

    O timestamp é tomado logo depois de ``read()`` devolver o frame. Ele inclui a
    latência da câmera e do driver, que não é medida aqui. (O par ``grab()`` +
    ``retrieve()`` não é usado porque, com o DirectShow, ``grab()`` não espera
    um frame novo.)

    Args:
        sessao: Sessão onde os arquivos são gravados.
        camera: Índice da webcam (ou caminho de um vídeo, nos testes).
        largura, altura: Resolução pedida à webcam (ela pode usar outra).
        fps: Taxa pedida à webcam.
        backends: Modos de acesso à câmera, em ordem de preferência.
    """

    def __init__(
        self,
        sessao: Sessao,
        camera: int | str = 0,
        largura: int = 640,
        altura: int = 480,
        fps: float = 30.0,
        backends: list[int] | None = None,
    ) -> None:
        self._sessao = sessao
        self._camera = camera
        self._pedido = (largura, altura, fps)
        self._backends = backends if backends is not None else backends_padrao()

        self._trava = threading.Lock()
        self._ultimo: tuple[int, float, np.ndarray] | None = None
        self._parar = threading.Event()
        self.pronta = threading.Event()
        self._thread = threading.Thread(target=self._laco, daemon=True)
        self.erro: Exception | None = None

    def iniciar(self) -> None:
        """Começa a abrir a câmera e a gravar, sem bloquear."""
        self._thread.start()

    def _abrir(self) -> tuple[cv2.VideoCapture, int]:
        largura, altura, fps = self._pedido
        for backend in self._backends:
            cap = cv2.VideoCapture(self._camera, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, largura)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, altura)
                cap.set(cv2.CAP_PROP_FPS, fps)
                return cap, backend
            cap.release()
        raise RuntimeError(f"Não foi possível abrir a webcam {self._camera}")

    def _laco(self) -> None:
        cap = writer = None
        try:
            cap, _ = self._abrir()
            indice = 0
            while not self._parar.is_set():
                ok, frame = cap.read()
                t_ms = self._sessao.relogio.agora_ms()
                if not ok:
                    if indice == 0:
                        raise RuntimeError("A webcam abriu, mas não devolveu nenhum frame")
                    raise RuntimeError("A webcam parou de enviar frames")
                if writer is None:
                    altura, largura = frame.shape[:2]
                    fps_camera = cap.get(cv2.CAP_PROP_FPS) or self._pedido[2]
                    # O fps do arquivo é só nominal; os tempos reais estão em frames.csv.
                    writer = cv2.VideoWriter(
                        str(self._sessao.pasta / "video.mp4"),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        fps_camera,
                        (largura, altura),
                    )
                    self._sessao.atualizar_metadados(
                        camera={
                            "indice": self._camera,
                            "backend": cap.getBackendName(),
                            "largura": largura,
                            "altura": altura,
                            "fps_nominal": fps_camera,
                        }
                    )
                    self._sessao.evento("camera_pronta", cap.getBackendName(), t_ms=t_ms)
                    self.pronta.set()
                writer.write(frame)
                self._sessao.frame(indice, t_ms)
                with self._trava:
                    self._ultimo = (indice, t_ms, frame)
                indice += 1
        except Exception as e:  # repassado à interface, que encerra a sessão
            self.erro = e
        finally:
            if writer is not None:
                writer.release()
            if cap is not None:
                cap.release()

    def ultimo_frame(self) -> tuple[int, float, np.ndarray] | None:
        """Devolve ``(indice, t_ms, frame)`` do frame mais recente, ou ``None``."""
        with self._trava:
            return self._ultimo

    def parar(self) -> None:
        """Para a gravação e fecha o vídeo."""
        self._parar.set()
        if self._thread.is_alive():
            self._thread.join(timeout=10)
