# Formato dos arquivos

Cada sessão gera uma pasta `sessoes/<participante>_<data-hora>/` com:

| Arquivo | Conteúdo | Identifica o rosto? |
|---|---|---|
| `video.mp4` | Vídeo da webcam. Pode ser apagado depois do processamento (ver D3 em `decisoes.md`). | **Sim** |
| `frames.csv` | Um registro por frame gravado: índice e timestamp. | Não |
| `eventos.csv` | Início e fim da calibração, dos alvos de calibração e dos estímulos. | Não |
| `qualidade.csv` | Métricas de qualidade por frame, calculadas ao vivo. | Não |
| `sessao.json` | Metadados: participante, versão do app, tela, câmera (resolução, fps nominal, modo de acesso) e som (ativo, volume). | Não |
| `olhar.parquet` | Resultado da estimativa do olhar (gerado offline). | Não |
| `exclusao_video.json` | Registro da exclusão do vídeo, se ela aconteceu. | Não |

Todos os tempos usam o mesmo relógio, em milissegundos desde o início da sessão,
para que frames e eventos fiquem sincronizados.

## `frames.csv`

| Coluna | Descrição |
|---|---|
| `frame` | Índice do frame no `video.mp4`, começando em 0 |
| `t_ms` | Instante em que o frame foi capturado |

## `eventos.csv`

| Coluna | Descrição |
|---|---|
| `t_ms` | Instante do evento |
| `evento` | Tipo do evento (ver a tabela abaixo) |
| `nome` | Detalhe do evento: nome do estímulo, identificador do alvo, resultado da verificação de som ou modo de acesso à câmera |
| `x`, `y` | Posição do alvo na tela, normalizada em [0, 1] (vazio quando não se aplica) |

| Evento | Quando acontece | `nome` |
|---|---|---|
| `sessao_inicio` / `sessao_fim` | Abertura e fechamento da sessão | |
| `camera_pronta` | Primeiro frame da webcam; mesmo instante do frame 0 | Modo de acesso (`DSHOW`, `MSMF`) |
| `verificacao_som_inicio` | O som de teste tocou | |
| `verificacao_som` | Resposta do aplicador | `ouviu`, `nao_ouviu` ou `prosseguiu_sem_som` |
| `calibracao_inicio` / `calibracao_fim` | Começo e fim de uma calibração | `calibracao_<n>` |
| `calibracao_interrompida` | A sessão foi encerrada no meio de uma calibração | `calibracao_<n>` |
| `alvo_inicio` / `alvo_fim` | Um alvo apareceu / saiu da tela; o som toca junto com `alvo_inicio` | `alvo_<i>` |
| `estimulo_inicio` / `estimulo_fim` | Reservado para os estímulos (ainda não implementados) | Nome do estímulo |

## `qualidade.csv`

Uma linha por frame analisado ao vivo. As métricas seguem os seis fatores de
Hagihara et al. (2026), calculadas a partir do detector de rosto em vez do
OpenFace.

| Coluna | Descrição |
|---|---|
| `frame`, `t_ms` | Frame e instante |
| `n_rostos` | Quantos rostos foram detectados (mais de 1 indica, por exemplo, um responsável no quadro) |
| `distancia` | Largura do rosto dividida pela largura da imagem. Valores maiores significam o rosto mais perto da câmera |
| `deslocamento` | Distância horizontal do centro do rosto ao centro da imagem, de 0 (centro) a 1 (borda) |
| `rotacao_graus` | Inclinação lateral da cabeça (roll), pela linha entre os olhos |
| `movimento` | Deslocamento do centro do rosto em relação ao frame anterior, em fração da largura do rosto |
| `movimento_janela` | Soma de `movimento` nos últimos 0,5 s. É essa métrica que gera o aviso de movimento |
| `brilho` | Brilho médio do rosto, de 0 a 255 |
| `assimetria_brilho` | Diferença de brilho entre as metades esquerda e direita do rosto, dividida pelo brilho médio |
| `ok` | 1 se todas as métricas estão dentro dos limites configurados |

## `olhar.parquet`

Uma linha por frame. As colunas são compatíveis com o `cilia_clean.parquet` do
repositório `ic-eye-tracking`, para que o pipeline dele possa ser usado
diretamente:

| Coluna | Descrição | Equivalente no `cilia_clean.parquet` |
|---|---|---|
| `Participant` | Identificador do participante | `Participant` |
| `Stimulus` | Estímulo apresentado no instante do frame | `Stimulus` |
| `RecordingTime [ms]` | Instante do frame | `RecordingTime [ms]` |
| `x_clean`, `y_clean` | Coordenada do olhar na tela, normalizada em [0, 1] | `x_clean`, `y_clean` |
| `valid_mask` | 1.0 se a amostra tem sinal válido | `valid_mask` |
| `gaze_class` | `left`, `right`, `away` ou `invalid` (no estilo do iCatcher+) | (não existe) |
| `confidence` | Confiança da classe, de 0 a 1 | (não existe) |

### Diferenças em relação ao Cilia

- **Taxa de amostragem:** o Cilia foi gravado a 50 Hz com um eye tracker SMI RED;
  a webcam grava em torno de 30 Hz. Se o pipeline exigir 50 Hz, as amostras
  precisam ser reamostradas.
- **Eventos oculares:** o Cilia traz a coluna `Category Right` (fixação, sacada,
  piscada) vinda do software do SMI. Aqui ela precisa ser calculada a partir das
  coordenadas, com um algoritmo como o I-VT. Isso ainda não está implementado.
- **Resolução da tela:** o Cilia usa uma tela de 1280×1024. As coordenadas daqui
  são normalizadas pela tela usada na sessão, registrada em `sessao.json`.
