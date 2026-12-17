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

**Status:** Em aberto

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

Até a decisão, o app de captura trata os estímulos como uma lista configurável,
com o som opcional, e registra no log de eventos o que foi apresentado e quando.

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
