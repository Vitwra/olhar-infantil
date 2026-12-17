# olhar-infantil

Sistema de captura e estimativa do olhar de crianças por webcam, desenvolvido
como Iniciação Científica, com base no iCatcher+ (Erel et al., 2023).

> **Status:** infraestrutura de captura (v0.2.0). O modelo de estimativa do olhar
> ainda não foi treinado: os dados dependem da decisão do comitê de ética.

## Documentação

- [`docs/decisoes.md`](docs/decisoes.md): decisões de arquitetura, com o motivo e o status de cada uma.
- [`docs/diario.md`](docs/diario.md): diário de desenvolvimento, com entradas datadas.
- [`docs/formato_saida.md`](docs/formato_saida.md): arquivos gerados por sessão e compatibilidade com o repositório `ic-eye-tracking`.

## Visão geral

```text
Durante a sessão (ao vivo)                 Depois da sessão (offline)
───────────────────────────                ─────────────────────────────
webcam ─► video.mp4 + frames.csv ────────► estimativa do olhar ─► olhar.parquet
   │                                          (classe + x, y)        │
   └─► detecção de rosto ─► qualidade.csv                            ▼
          └─► avisos para o aplicador        exclusão do vídeo (opcional)
tela ─► calibração / estímulos ─► eventos.csv
```

## Instalação

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
```

Baixe o modelo do detector de rosto (não versionado) para `modelos/`:

```bash
mkdir modelos
curl -L -o modelos/face_detection_yunet_2023mar.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
```

## Uso

```bash
python -m olhar.app_captura --participante P001
```

- A tela abre em modo de **posicionamento**: imagem da webcam com o rosto marcado
  e avisos de qualidade (distância, posição, inclinação, movimento, iluminação).
- **C** inicia a calibração: 9 alvos animados, 2 s cada, com um som que sai do lado
  do alvo. Na primeira vez, o app antes toca um som de teste e pergunta se ele foi
  ouvido (**S** sim, **N** não, **R** repetir). **Q** ou **Esc** encerra.
- A sessão é gravada em `sessoes/<participante>_<data-hora>/`.

Opções úteis:

| Opção | Efeito |
|---|---|
| `--volume 0.3` | Volume do som dos alvos, de 0 a 1 (padrão 0,5) |
| `--sem-som` | Calibração sem som (por exemplo, hipersensibilidade auditiva) |
| `--pontos 5` | 5 alvos em vez de 9 |
| `--tempo-alvo 3` | Segundos que cada alvo fica na tela |
| `--camera 1` | Outra webcam |

Use um identificador como `P001`, nunca o nome da criança.

## Testes

```bash
pytest
```

## Estrutura

```text
src/olhar/
├── app_captura.py   # App da sessão: posicionamento, calibração, gravação
├── captura.py       # Gravação da webcam em thread, com timestamp por frame
├── calibracao.py    # Pontos e desenho dos alvos de calibração
├── deteccao.py      # Detector de rosto YuNet e escolha do rosto da criança
├── qualidade.py     # Métricas de qualidade (fatores de Hagihara et al., 2026)
├── sessao.py        # Pasta e arquivos da sessão
├── privacidade.py   # Exclusão do vídeo mantendo só os dados do olhar
├── formato.py       # Formato de olhar.parquet (compatível com o Cilia)
├── relogio.py       # Relógio único da sessão
└── som.py           # Som dos alvos (estéreo, volume configurável)
```

## Dados e privacidade

Vídeos, CSVs, Parquets e pesos de modelos **não são versionados** (ver `.gitignore`).
Os vídeos mostram o rosto dos participantes e só podem ser guardados conforme a
aprovação do comitê de ética (ver D3 em `docs/decisoes.md`).
