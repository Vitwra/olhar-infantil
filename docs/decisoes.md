# Registro de decisões do projeto

Este documento registra as decisões de arquitetura do projeto, o motivo de cada
uma e as decisões que ainda estão em aberto. Cada decisão tem um status:

- **Aceita**: decidida e em uso no código.
- **Provisória**: em uso, mas pode mudar quando houver mais informação.
- **Em aberto**: ainda não decidida; o código não depende dela, ou a deixa configurável.

---

## D1. Captura ao vivo e estimativa do olhar offline

**Status:** Aceita (17/12/2026)

### Contexto

O sistema precisa capturar e processar o olhar de crianças. A referência principal
é o iCatcher+ (Erel et al., 2023), que processa vídeos já gravados. Havia a dúvida
se seria melhor estimar o olhar em tempo real, durante a sessão, ou depois, a
partir do vídeo gravado.

### Comparação

A precisão não depende do modo em si: o modelo recebe os mesmos frames nos dois
casos. A diferença está no que cada modo permite fazer.

| Ponto | Offline (vídeo gravado) | Tempo real (webcam) |
|---|---|---|
| Contexto temporal | Usa frames antes e depois do frame analisado. O iCatcher+ classifica o frame do meio de uma janela de 5 frames. | Só usa os frames anteriores, ou espera alguns frames e ganha atraso. |
| Tamanho do modelo | Pode usar modelos pesados, porque não há limite de tempo. | Precisa rodar a ~30 fps. Numa RTX 2060 (6 GB), isso limita o tamanho do modelo. |
| Reprocessar depois | Sim. Se o modelo melhorar, dá para rodar de novo nas mesmas sessões. | Não. O resultado fica fixo no que o modelo fazia no dia da coleta. |
| Validar com codificação humana | Sim. É assim que o iCatcher+ e Hagihara et al. (2026) reportam 78–85% de concordância com codificadores humanos. | Não: sem vídeo, não há o que codificar. |
| Feedback durante a sessão | Não. Só se descobre depois se a iluminação estava ruim. | Sim. Dá para avisar na hora que o rosto saiu do quadro ou que a iluminação está desigual. |
| Privacidade | Exige armazenar o vídeo do rosto, o que depende do comitê de ética. | Dá para não guardar o vídeo. |

### Evidências dos trabalhos de referência

- Os resultados do iCatcher+ e de Hagihara et al. (2026) vêm todos de
  processamento offline. Não há evidência de que o tempo real seja mais preciso:
  no máximo empata, e em geral perde por usar menos contexto temporal e modelos
  menores.
- Hagihara et al. (2026) mostraram que o desempenho de todos os classificadores
  cai com iluminação desigual no rosto e com movimento grande da cabeça. Esses
  fatores só podem ser corrigidos **durante** a sessão, o que justifica uma
  checagem de qualidade ao vivo.
- O pipeline do repositório `ic-eye-tracking` (Raphaell Arcanjo, dataset Cilia)
  também é todo pós-processamento: scan-paths por estímulo e depois LOSO-CV. Ele
  não exige tempo real. O que ele exige é o timestamp preciso de cada amostra,
  sincronizado com o início de cada estímulo.

### Decisão

Um modelo híbrido entre os dois modos:

1. **Durante a sessão:** o app apresenta a calibração e os estímulos, grava o
   vídeo da webcam com o timestamp de cada frame e roda só uma **checagem leve
   de qualidade** (rosto detectado, distância, posição, rotação, movimento,
   brilho e assimetria de brilho), avisando o aplicador quando algo sai do ideal.
2. **Depois da sessão:** a estimativa do olhar roda offline, com o modelo
   completo e contexto temporal nos dois sentidos, como no iCatcher+.

A estimativa de olhar fica isolada da fonte dos frames, para que seja possível
rodar o mesmo modelo ao vivo no futuro, se for necessário (ver D3).

---

## D2. Saída híbrida: classe e coordenada na tela

**Status:** Aceita (17/12/2026)

### Contexto

O iCatcher+ classifica o olhar em 3 classes (esquerda, direita, fora da tela) e
não gera coordenadas. O pipeline do `ic-eye-tracking` usa coordenadas
contínuas `x`, `y` normalizadas em [0, 1] para montar scan-paths, fixações e
sacadas.

### Decisão

O sistema produz as duas saídas por frame:

- **Classe** no estilo do iCatcher+, que é mais robusta e serve para medir
  tempo de olhar e preferência de lado.
- **Coordenada (x, y) na tela**, obtida com uma calibração curta no começo da
  sessão. É ela que permite integrar com o pipeline do `ic-eye-tracking`.

O formato do arquivo de saída está descrito em [`formato_saida.md`](formato_saida.md).

---

## D3. Mecanismo de privacidade: apagar o vídeo e manter só o olhar

**Status:** Aceita (17/12/2026), com o modo de uso dependendo do comitê de ética

### Contexto

O processamento offline (D1) exige guardar o vídeo do rosto da criança, pelo
menos até o processamento terminar. O comitê de ética ainda não decidiu se o
armazenamento do vídeo será permitido.

### Decisão

O sistema tem um mecanismo de exclusão do vídeo: depois que a estimativa do olhar
é gerada, o vídeo pode ser apagado e só ficam os dados do olhar (timestamps,
classe, coordenadas e métricas de qualidade), sem nenhuma imagem ou informação
que identifique o rosto. A exclusão deixa um registro com a data e o hash
do arquivo apagado, para documentar que ela aconteceu.

- Se o comitê **permitir** guardar o vídeo: o vídeo é mantido e pode ser
  reprocessado e codificado por humanos.
- Se o comitê **não permitir**: o vídeo é processado logo após a sessão e
  apagado em seguida. Perde-se a possibilidade de reprocessar, mas o protocolo
  continua viável.
- Se o comitê não permitir **nem o armazenamento temporário**: será preciso
  estimar o olhar ao vivo, o que a separação descrita em D1 permite.

---

## D4. Dados de treino e validação

**Status:** Em aberto

Os datasets públicos avaliados compartilham imagens do rosto sem a descrição
adequada dos participantes e do consentimento. O orientador está consultando o
comitê de ética da faculdade para a coleta de dados próprios.

Até essa decisão:

- O desenvolvimento foca na infraestrutura, que não depende de treino: captura,
  detecção de rosto, checagem de qualidade, calibração, privacidade e formato de saída.
- Nenhum dado de criança é usado. Os testes de desenvolvimento usam apenas
  gravações dos próprios pesquisadores, adultos e com consentimento.

---

## D5. Estímulos

**Status:** Em aberto (o som dos alvos de calibração foi decidido em D5.1)

O iCatcher+ trabalha com paradigmas que usam estímulos audiovisuais: um som
chama a atenção da criança para o alvo do olhar. A dúvida é se isso também
funciona para crianças com TEA, já que os estudos do iCatcher+ foram feitos com
crianças típicas. Pontos a considerar:

- Crianças com TEA podem ter hipersensibilidade sensorial, em especial auditiva.
  Um som forte pode causar desconforto ou evitação, e não atenção.
- A orientação para estímulos sociais (rostos, vozes) costuma ser diferente em
  crianças com TEA. Usar a voz como chamariz pode mudar o próprio comportamento
  que queremos medir.
- Uma opção é um protocolo híbrido: chamarizes visuais (movimento, cor) como
  padrão, e o som como opção de volume baixo, que pode ser desligada por
  participante.

O orientador forneceu uma aplicação web que faz a calibração e depois mostra
propagandas, vídeos e fotos. Ela ainda não foi analisada; a forma de integrá-la
(substituir a apresentação de estímulos deste app, ou usá-la ao lado da gravação)
será decidida depois disso.

### D5.1. Som nos alvos de calibração

**Status:** Aceita (17/12/2026)

No primeiro teste não havia som nos alvos, por causa das dúvidas acima. Foi
decidido adicioná-lo, com estes cuidados:

- **Som suave e curto:** dois tons ascendentes (0,6 s) gerados pelo próprio
  código, sem arquivos externos, com volume moderado (0,5) por padrão.
- **O som sai do lado do alvo:** é mais forte no alto-falante do lado da tela
  onde o alvo está, como um chamariz espacial.
- **Pode ser ajustado ou desligado por participante** (`--volume`, `--sem-som`),
  por exemplo para uma criança com hipersensibilidade auditiva.
- **Verificação de som antes da primeira calibração:** o app toca o som e o
  aplicador confirma se ouviu. Se não ouviu, pode testar de novo ou seguir sem
  som. A resposta é registrada em `eventos.csv` e o estado do som em `sessao.json`.

Limitações:

- A reprodução usa o `winsound`, que só existe no Windows.
- O efeito de lado foi confirmado com fone de ouvido (teste de 17/12/2026). Com
  os alto-falantes de um notebook, próximos entre si, a diferença entre os lados
  tende a ser pequena. Fones não são adequados para crianças pequenas; se o
  efeito de lado for importante, convém usar dois alto-falantes externos, um de
  cada lado da tela, como nos laboratórios que usam o iCatcher+.

### D5.2. Estímulos de mudança de foco (distratores e regiões sociais)

**Status:** Aceita (17/12/2026): paradigma **lado a lado** como padrão;
**olhos × boca** guardado como opção futura

Foi levantada a ideia de incluir estímulos que explorem a forma como crianças
com TEA distribuem a atenção: olhar para a boca de quem fala em vez dos olhos,
ou para objetos que aparecem na cena. A literatura dá base para isso:

- **Olhos × boca:** crianças com TEA tendem a olhar menos para os olhos e mais
  para a boca ou para objetos ao assistir cenas sociais (Klin et al., 2002;
  Jones & Klin, 2013).
- **Social × geométrico:** parte das crianças com TEA prefere padrões geométricos
  em movimento a cenas sociais, e essa preferência é usada como marcador
  (Pierce et al., 2011, 2016).
- **Desengajamento da atenção:** paradigmas como o *gap-overlap* medem quanto tempo
  a criança leva para tirar o olhar de um estímulo quando outro aparece
  (Elsabbagh et al., 2013).

Implicações técnicas para este projeto:

- Comparar olhos × boca exige **precisão espacial**: as duas regiões ficam a
  poucos centímetros uma da outra. Com webcam, isso só é viável se o rosto no
  vídeo de estímulo ocupar boa parte da tela. A precisão real do sistema (D2)
  precisa ser medida antes de escolher estímulos assim.
- Comparações em lados opostos da tela (social à esquerda × geométrico à
  direita, ou distrator surgindo num canto) funcionam mesmo com pouca precisão,
  e combinam com a saída em classes do estilo iCatcher+.
- Cada estímulo precisa ter suas **regiões de interesse** e os **instantes** em que
  os distratores aparecem registrados em `eventos.csv`, para a análise depois.

#### Decisão

- **Padrão: estímulos lado a lado.** Conteúdo social de um lado e não social
  (por exemplo, geométrico) do outro, ou um objeto surgindo num canto da tela.
  Foi escolhido pela **consistência mesmo com pouca precisão**: basta saber de
  que lado a criança está olhando, o que a saída em classes do estilo iCatcher+
  (esquerda, direita, fora) já entrega, sem depender da coordenada (x, y).
  Isso também deixa o paradigma mais robusto às câmeras de qualidade inferior
  (ver "Limitações e riscos").
- **Opção futura: olhos × boca.** Guardada como opção, e não descartada. Só deve
  ser usada depois que a precisão espacial do sistema for medida e se mostrar
  suficiente, com vídeos em que o rosto ocupe boa parte da tela.
- **Som:** os estímulos seguem a mesma regra dos alvos de calibração (D5.1): o
  som pode ser desligado com `--sem-som` ou ter o volume reduzido com `--volume`,
  por participante.

---

## D6. Detector de rosto

**Status:** Provisória (17/12/2026)

O iCatcher+ usa o detector SSD ResNet-10 do OpenCV. Este projeto usa o **YuNet**
(também do OpenCV, `cv2.FaceDetectorYN`), porque:

- além da caixa do rosto, ele devolve 5 pontos (olhos, nariz e cantos da boca).
  Esses pontos são usados para medir a rotação do rosto, recortar os olhos e
  dividir o rosto em lados esquerdo e direito na medida de assimetria de brilho;
- ele é leve o bastante para a checagem de qualidade ao vivo.

Ele não foi treinado especificamente para rostos de bebês, assim como o detector
do iCatcher+. Isso deve ser avaliado quando houver dados próprios.

---

## D7. Ritmo da calibração (tempo fixo, aplicador, clique ou toque)

**Status:** Aceita (17/12/2026): **tempo fixo** por enquanto; calibração por
clique ou toque **adiada** (atividade futura)

Hoje cada alvo fica 2 s na tela, independentemente de a criança ter olhado.
Vários estudos relatam que crianças pequenas perdem pontos da calibração
por desatenção. Foi levantada a ideia de exigir que a criança clique no alvo
para ele contar. Alternativas:

| Opção | Vantagem | Problema para crianças pequenas e com TEA |
|---|---|---|
| Tempo fixo (atual) | Simples; o ritmo é igual para todos. | Pontos perdidos se a criança se distrair. |
| Clique com mouse | Confirma que a criança estava atenta no instante do clique. | Crianças com menos de ~4 anos não usam mouse com precisão; dificuldades motoras são comuns no TEA; no clique o olhar pode estar na mão ou no cursor, e não no alvo. |
| Toque na tela (touchscreen) | Mais natural que o mouse a partir de ~2–3 anos. | Exige tela sensível ao toque; o braço pode tapar o rosto na câmera; a criança se aproxima da tela e sai da posição. |
| Avanço pelo aplicador | O aplicador avança quando vê a criança olhando para o alvo; é o modo usado em eye trackers para bebês. | Depende do julgamento do aplicador; precisa de um aplicador treinado. |
| Repetir pontos ruins | Ao final, os pontos em que a qualidade ficou ruim (sem rosto, movimento) são repetidos. | Aumenta a duração da sessão. |

#### Decisão

- **Sem calibração por clique, por enquanto.** Para o público-alvo (crianças de
  poucos anos), os problemas da tabela pesam mais que a vantagem: pouca
  precisão no uso do mouse, dificuldades motoras comuns no TEA e o olhar que vai
  para a mão ou o cursor no instante do clique.
- **Não descartada: atividade futura.** Clique ou toque pode ser útil para
  **crianças mais velhas** e, talvez, com **menor nível de suporte no TEA**, que
  conseguem fazer a tarefa e para quem a confirmação de atenção vale mais. Se
  for implementada, deve ser um modo opcional, escolhido por participante, sem
  substituir o modo padrão.
- **Tempo fixo mantido por enquanto:** cada alvo fica 2 s na tela
  (`--tempo-alvo`). O avanço pelo aplicador e a repetição dos pontos ruins
  ficam como alternativas a reavaliar quando houver sessões com crianças e
  for possível medir quantos pontos se perdem.

---

## D8. Acesso à câmera no Windows

**Status:** Aceita (17/12/2026)

O OpenCV usa por padrão o Media Foundation (MSMF) no Windows. No teste de
17/12/2026, o DirectShow (DSHOW) foi melhor em tudo:

| | MSMF | DSHOW |
|---|---|---|
| Tempo até o primeiro frame | 5,8–6,2 s | 1,6–2,5 s |
| Taxa real | 30,2 fps | 30,0 fps |
| Frames duplicados em 4 s | 3 | 0 |
| Intervalo entre frames: p5 / mediana / p95 / máx | 15,9 / 31,0 / 46,9 / 62,9 ms | 30,3 / 32,1 / 47,2 / 48,9 ms |

O app usa o DirectShow e volta para o MSMF se ele falhar. Com o DirectShow,
`grab()` não espera um frame novo e devolveu o mesmo frame milhões de vezes
por segundo; por isso a leitura usa `read()`.

A câmera agora abre dentro da thread de gravação, sem travar a interface. Quando
o primeiro frame chega, o evento `camera_pronta` é registrado, e a calibração só
pode começar depois dele.

---

## Limitações e riscos para o objetivo do projeto

O objetivo do projeto é permitir um diagnóstico facilitado e confiável. Os
pontos abaixo podem afetar isso e devem ser acompanhados.

- **Câmeras de qualidade inferior.** A coleta poderá ser feita em dispositivos
  com câmeras piores que a usada nos testes (resolução menor, mais ruído, menos
  luz, compressão, taxa de frames menor ou irregular). Isso afeta a detecção do
  rosto, a checagem de qualidade e, principalmente, a estimativa do olhar, que
  depende dos olhos ocuparem pixels suficientes. Planejado:
  - registrar em `sessao.json` a resolução, a taxa e o modo de acesso de cada
    câmera (já feito), para que o desempenho possa ser analisado por dispositivo;
  - quando houver modelo, medir a queda de desempenho degradando os vídeos de
    propósito (menos resolução, mais compressão, menos fps, mais ruído);
  - definir requisitos mínimos de câmera a partir dessas medidas.
- **Limites de qualidade provisórios** (ver o diário): ajustados até agora só com
  um adulto.
- **Latências não medidas:** câmera, monitor e saída de áudio.

---

## Referências

- Erel, Y., et al. (2023). iCatcher+: Robust and automated annotation of infants'
  and young children's gaze behavior from videos collected in laboratory, field,
  and online studies. *Advances in Methods and Practices in Psychological
  Science*. Código: https://github.com/icatcherplus/icatcher_plus
- Hagihara, H., Kimura, N., Zaadnoordijk, L., Yasuda, R., Cusack, R., & Tsuji, S.
  (2026). Comparing automated gaze classifiers in infant looking studies:
  Accuracy and vulnerability to environmental factors. *Behavior Research
  Methods*, 58:160. https://doi.org/10.3758/s13428-026-03040-x
- Cilia, F., et al. (2022). Eye-Tracking Dataset to Support the Research on
  Autism Spectrum Disorder. SDAIH Workshop, IJCAI–ECAI 2022.
- Elsabbagh, M., et al. (2013). Disengagement of visual attention in infancy is
  associated with emerging autism in toddlerhood. *Biological Psychiatry*, 74(3), 189–194.
- Jones, W., & Klin, A. (2013). Attention to eyes is present but in decline in
  2–6-month-old infants later diagnosed with autism. *Nature*, 504, 427–431.
- Klin, A., Jones, W., Schultz, R., Volkmar, F., & Cohen, D. (2002). Visual fixation
  patterns during viewing of naturalistic social situations as predictors of
  social competence in individuals with autism. *Archives of General Psychiatry*, 59(9), 809–816.
- Pierce, K., Conant, D., Hazin, R., Stoner, R., & Desmond, J. (2011). Preference for
  geometric patterns early in life as a risk factor for autism. *Archives of
  General Psychiatry*, 68(1), 101–109.
- Pierce, K., et al. (2016). Eye tracking reveals abnormal visual preference for
  geometric images as an early biomarker of an autism spectrum disorder subtype
  associated with increased symptom severity. *Biological Psychiatry*, 79(8), 657–666.
