# Diário de desenvolvimento

Registro cronológico do que foi feito, por quê, o que foi medido e o que ficou
pendente. As entradas mais novas ficam no topo. As decisões de arquitetura
estão detalhadas em [`decisoes.md`](decisoes.md) e são citadas aqui pelo código
(D1, D2...).

---

## 17/12/2026: Teste da v0.2.0 com som (sessão TESTE02)

Uma sessão de 84 s com um adulto (o próprio pesquisador), uma calibração com
som, volume 0,5.

| | v0.1.0 (sessões 1 e 2) | v0.2.0 (TESTE02) |
|---|---|---|
| Modo de acesso à câmera | MSMF | DSHOW |
| Primeiro frame após o início da sessão | 7,3 s e 3,7 s | **2,1 s** |
| Frames no `frames.csv` / no vídeo | iguais | 2515 / 2515 (iguais) |
| Taxa real | 30,00 fps | 29,89 fps |
| Intervalo entre frames: p5 / mediana / p95 / máx | 24,2 / 32,0 / 49,9 / 82,6 ms (sessão 1) | **30,0** / 32,1 / 48,0 / **54,1** ms |
| Intervalos acima de 50 ms | 79 e 178 | **13** |
| Frames analisados pela checagem de qualidade | 97,2% e 97,7% | **99,9%** |
| Frames OK durante os alvos de calibração | 100% e 100% | 97,8% |
| Duração real de cada alvo (pedido: 2000 ms) | 2002–2029 ms | 2001–2020 ms |

- **Som:** a verificação foi respondida com "ouviu", 4,8 s depois de o som de
  teste tocar. Os 9 alvos tocaram o som ao aparecer.
- **Câmera:** o DirectShow confirmou na sessão real o que o teste isolado tinha
  mostrado: abre 2 a 3 vezes mais rápido e com intervalos mais regulares.
- **Aviso de movimento:** agora dispara (27% dos frames da sessão), concentrado
  no posicionamento antes da calibração (3,9–9,9 s) e entre 35 s e 49 s. Durante
  os alvos, 97,8% dos frames ficaram OK; parte dos 2,2% restantes pode ser a
  cabeça acompanhando os alvos, algo que também deve acontecer com crianças.
- Outros avisos: iluminação desigual em 9,4% dos frames, sem rosto em 2,6%
  (61,1–63,2 s), longe em 1,8%, cabeça inclinada em 0,7%, escuro em 0,2%.

Confirmado pelo pesquisador depois do teste:

- **O som saiu do lado de cada alvo.** O teste foi feito com fone de ouvido, que
  deixa a diferença entre os lados bem clara. Em sessões reais, com alto-falantes
  de notebook, a diferença tende a ser menor; fones não são adequados para
  crianças pequenas. Ver a nota em D5.1.
- **Os avisos de movimento batem com o que foi feito:** o pesquisador se mexeu
  de propósito perto de 4–10 s e de 35–49 s, exatamente os trechos em que o
  aviso disparou.
- O volume (0,5) não foi avaliado; fica para um próximo teste.

Decisão: **manter o tempo fixo de 2 s por alvo na calibração**, por enquanto (D7).

---

## 17/12/2026: Decisões sobre estímulos e calibração por clique

Só documentação; nenhum código mudou.

- **Estímulos (D5.2): paradigma lado a lado como padrão.** Conteúdo social de um
  lado e não social do outro, ou objeto surgindo num canto. Escolhido pela
  consistência mesmo com pouca precisão: depende só de saber o lado do olhar,
  que a saída em classes do estilo iCatcher+ já entrega. A literatura que
  sustenta a ideia de mudança de foco (Klin, 2002; Jones & Klin, 2013; Pierce,
  2011 e 2016; Elsabbagh, 2013) ficou registrada em D5.2.
- **Olhos × boca: guardado como opção futura**, a ser usado só depois de
  medir a precisão espacial do sistema.
- **Som:** registrado que ele pode ser desligado com `--sem-som` (e o volume
  ajustado com `--volume`) por participante, também nos estímulos.
- **Calibração por clique (D7): adiada, não descartada.** Fica como atividade
  futura, em modo opcional, para crianças mais velhas e talvez com menor nível
  de suporte no TEA.

### Pendências

1. ~~Decidir o ritmo da calibração~~: decidido em seguida (tempo fixo, D7).
2. Analisar a aplicação web do orientador (D5).
3. Teste do app v0.2.0 com webcam (som, verificação de som, aviso de movimento,
   abertura da câmera).

---

## 17/12/2026: Som nos alvos, movimento em janela e câmera mais rápida (v0.2.0)

### Pedidos e dúvidas desta etapa

- No primeiro teste não havia som nos alvos (ele tinha ficado de fora por causa
  da dúvida sobre crianças com TEA, D5). Foi pedido adicioná-lo, com uma
  verificação de som antes da calibração.
- O orientador forneceu uma aplicação web que calibra e depois mostra
  propagandas, vídeos e fotos. Ainda não analisada.
- Foi levantada a ideia de estímulos que explorem a mudança de foco da atenção
  em crianças com TEA (boca de quem fala, objetos que aparecem). Registrada
  como D5.2, com a base na literatura e as implicações técnicas.
- Foi levantada a ideia de exigir clique no alvo para a calibração contar.
  Registrada como D7, com as alternativas comparadas. Ainda não decidida.
- Câmeras de qualidade inferior foram registradas como limitação a acompanhar,
  já que a coleta pode acontecer em dispositivos mais simples.

### Implementado

- **Som dos alvos (D5.1):** dois tons suaves gerados pelo código, mais fortes do
  lado do alvo (estéreo), volume ajustável (`--volume`) e opção `--sem-som`.
- **Verificação de som:** antes da primeira calibração o app toca o som e o
  aplicador responde se ouviu (S/N/R). Se não ouviu, pode testar de novo ou
  seguir sem som. A resposta vai para `eventos.csv`.
- **Movimento em janela:** o aviso de movimento agora usa a soma dos
  deslocamentos nos últimos 0,5 s (`movimento_janela`), com limite de 0,3.
- **Câmera (D8):** abre com o DirectShow, dentro da thread de gravação. A
  interface mostra "Abrindo a câmera..." e a calibração só pode começar depois
  do evento `camera_pronta`. O primeiro frame, que antes era descartado, agora
  também é gravado.

### Medições que basearam as mudanças

Movimento acumulado em 0,5 s, recalculado nas sessões do primeiro teste:

| | Sessão 1 (parado) | Sessão 2 (se mexendo) |
|---|---|---|
| Mediana | 0,056 | 0,176 |
| p95 | 0,274 | 0,494 |
| Frames acima de 0,25 | 5,9% | 33,8% |
| Frames acima de 0,30 | 3,8% | 24,3% |
| Frames acima de 0,40 | 1,5% | 10,5% |

O limite de 0,3 separa bem as duas situações. Mesmo parado, a soma não é zero,
porque a caixa do detector oscila alguns pixels de um frame para o outro.

Modos de acesso à câmera (4 s de leitura cada, mesma webcam):

| | MSMF (padrão anterior) | DSHOW (novo) |
|---|---|---|
| Tempo até o primeiro frame | 5,8–6,2 s | 1,6–2,5 s |
| Taxa real | 30,2 fps | 30,0 fps |
| Frames duplicados | 3 | 0 |
| Intervalo p5 / mediana / p95 / máx | 15,9 / 31,0 / 46,9 / 62,9 ms | 30,3 / 32,1 / 47,2 / 48,9 ms |

Com o DirectShow, `grab()` não espera um frame novo (devolveu o mesmo frame
mais de um milhão de vezes por segundo). Por isso a leitura passou a usar
`read()`.

### Verificações

- 30 testes automatizados passando. Novos testes: movimento em janela, som
  (lado, volume, arquivos temporários) e gravador (com um vídeo sintético no lugar
  da webcam, conferindo o `camera_pronta` e a contagem de frames).
- O som foi disparado nas três posições (esquerda, centro, direita) sem erro.
  Falta confirmar, num teste com o app, se ele é ouvido e se o lado está certo.

### Pendências

1. Teste do app v0.2.0 com webcam: som, verificação de som, aviso de movimento e
   tempo de abertura da câmera.
2. Decidir o ritmo da calibração (D7).
3. Analisar a aplicação web do orientador e decidir a integração (D5).

---

## 17/12/2026: Primeiro teste com webcam real (v0.1.0)

Duas sessões gravadas com um adulto (o próprio pesquisador), webcam em
640×480 e tela de 1920×1080. Os vídeos não estão no repositório.

| | Sessão 1 | Sessão 2 |
|---|---|---|
| Duração gravada | 55,8 s | 110,0 s |
| Calibrações | 1 | 2 |
| Frames no `frames.csv` / no vídeo | 1675 / 1675 | 3300 / 3300 |
| Taxa real | 30,00 fps | 30,00 fps |
| Intervalo entre frames: mediana (p5–p95) | 32,0 ms (24,2–49,9) | 32,0 ms (24,3–50,2) |
| Maior intervalo | 82,6 ms | 83,3 ms |
| Frames analisados pela checagem de qualidade | 97,2% | 97,7% |
| Frames com qualidade OK | 100% | 79,3% |
| Frames OK durante os alvos de calibração | 100% | 100% |
| Frames por alvo de calibração | 59–61 | 59–61 |
| Duração real de cada alvo (pedido: 2000 ms) | 2006–2029 ms | 2002–2027 ms |

Na sessão 2, as condições foram variadas de propósito (posição, distância,
iluminação). Os avisos apareceram assim: iluminação desigual em 9,9% dos frames,
fora do centro em 8,3%, longe em 4,0%, sem rosto em 1,5%, escuro em 0,3% e
cabeça inclinada em 0,1%.

### Conclusões

- **Nenhum frame foi perdido**: o vídeo e o `frames.csv` têm o mesmo número de
  frames, e a taxa média é exatamente 30 fps.
- **Os timestamps têm uma variação de ±10 ms** em torno de 33,3 ms. Como a média é
  exata e há intervalos de 4 ms seguidos de outros de 50 ms, a variação vem do
  momento em que o driver entrega os frames, não da câmera. É menor que um frame,
  mas deve ser levada em conta na sincronização com os estímulos e na reamostragem
  para 50 Hz.
- **A checagem de qualidade roda praticamente em tempo real** (97% dos frames
  analisados, nunca mais de 2 frames pulados).
- **A webcam demorou para abrir**: o primeiro frame chegou 7,3 s (sessão 1) e
  3,7 s (sessão 2) depois do início da sessão. Isso não prejudicou os dados,
  mas o `sessao_inicio` acontece antes de a câmera estar pronta.
- **O aviso de movimento nunca disparou** (maior valor: 0,115; limite: 0,15). Medido
  frame a frame, a 30 fps, o deslocamento é pequeno demais para esse limite.
  Somado em janelas de 0,5 s, o movimento chega a 0,49 (p95) e 0,98 (máximo).
- Os limites de qualidade ainda não foram ajustados; os valores medidos aqui
  (por exemplo, distância de 0,25 com o rosto bem posicionado) servem de
  referência inicial.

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
