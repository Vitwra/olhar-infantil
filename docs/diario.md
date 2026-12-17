# Diário de desenvolvimento

Registro cronológico do que foi feito, por quê, o que foi medido e o que ficou
pendente. As entradas mais novas ficam no topo. As decisões de arquitetura
estão detalhadas em [`decisoes.md`](decisoes.md) e são citadas aqui pelo código
(D1, D2...).

---

## 17/12/2026: Início do projeto e infraestrutura de captura (v0.1.0)

### Estudo dos trabalhos de referência

- **iCatcher+** (https://github.com/icatcherplus/icatcher_plus): o código está
  mais completo do que parecia. A pasta `reproduce/` tem o pré-processamento, o
  treino e o teste, e os pesos estão no OSF. O que não está disponível são os
  vídeos de treino (Lookit, California-BW e Senegal), que são restritos.
  - Arquitetura: detector de rosto (OpenCV) → classificador de rosto criança ×
    adulto (VGG16) → modelo de olhar (RegNet-Y-16GF ou ResNet18) que recebe 5
    frames do rosto recortado, em 100×100, mais a posição da caixa do rosto, e
    devolve 3 classes: esquerda, direita ou fora.
  - O treino levou de 2 a 3 dias numa RTX 2080Ti, segundo o README.
- **Hagihara et al. (2026)** (`Segunda reuniao referencias/`): comparou o iCatcher+, o
  OWLET e um modelo com o Amazon Rekognition em 47 bebês. O iCatcher+ teve a
  maior concordância com humanos (78,4–85,4%), mas caiu com iluminação desigual
  e movimento da cabeça. Código: https://github.com/hagi-hara/infant-gaze-classifier-eval
- **ic-eye-tracking** (Raphaell Arcanjo): classificação TEA × TD no dataset Cilia,
  com coordenadas `x`, `y` normalizadas em [0, 1] a 50 Hz e LOSO-CV. Resultado do
  baseline de Benabderrahmane et al.: 67,0% de acurácia por amostra. Ele precisa
  de coordenadas contínuas, que o iCatcher+ não produz.

### Decisões tomadas nesta etapa

- D1: captura ao vivo, estimativa do olhar offline.
- D2: saída híbrida (classe + coordenada na tela).
- D3: mecanismo de exclusão do vídeo, caso o comitê de ética não permita guardá-lo.
- D4 (dados) e D5 (estímulos): em aberto.
- D6: detector YuNet (provisório).

### Implementado

| Módulo | O que faz |
|---|---|
| `app_captura.py` | App da sessão em tela cheia: modo de posicionamento (webcam + avisos) e calibração com 9 alvos animados. |
| `captura.py` | Grava o vídeo numa thread separada, com timestamp de cada frame tomado logo após o `grab()`. |
| `deteccao.py` | Detector YuNet com 5 pontos do rosto; escolhe como rosto da criança o mais baixo na imagem. |
| `qualidade.py` | Os 6 fatores de Hagihara et al. (2026), adaptados para o detector: distância, deslocamento, rotação, movimento, brilho e assimetria de brilho. |
| `sessao.py` | Pasta e arquivos da sessão, todos com o mesmo relógio. |
| `privacidade.py` | Apaga o vídeo, registrando data, tamanho e hash; por padrão, só depois de o olhar ser estimado. |
| `formato.py` | Valida e grava `olhar.parquet` com colunas compatíveis com o `cilia_clean.parquet`. |

### Verificações

- 22 testes automatizados passando (`pytest`): métricas de qualidade, escolha do
  rosto, sessão, exclusão do vídeo, formato de saída e calibração.
- Detector testado nas imagens de teste do iCatcher+: acertou 0, 1 e 3 rostos.
- **Ainda não testado com webcam real**: o app de captura precisa de um teste
  manual (ver pendências).

### Limitações conhecidas

- Os limites de qualidade (`LimitesQualidade`) são valores provisórios, sem
  calibração com dados reais.
- O timestamp do frame inclui a latência da câmera, e o do alvo não inclui a
  latência do monitor. Nenhuma das duas foi medida.
- A escolha do rosto da criança é uma heurística (o rosto mais baixo), não o
  classificador treinado do iCatcher+.
- Os rostos de bebês podem ser detectados pior que os de adultos; isso precisa
  ser avaliado com dados próprios.

### Pendências

1. Teste manual do app de captura com a webcam (gravação de um adulto).
2. Medir a taxa real de frames e a variação dos intervalos em `frames.csv`.
3. Apresentação de estímulos, quando D5 for decidida.
4. Modelo de estimativa do olhar (classe + x, y), quando D4 for decidida.
5. Detecção de fixações e sacadas (I-VT) e reamostragem para 50 Hz, para
   integrar com o `ic-eye-tracking`.
