# Hands-on | Coordenando modelos do Amazon Bedrock com AWS Step Functions

[English](README.md) · **SupportFlow** · AIP-C01 · Skill 2.1.4

Uma loja costuma responder em uma frase quanto tempo leva a entrega. Já uma devolução fora do prazo exige um pouco mais de cuidado. Como decidir quando a primeira resposta basta e quando vale a pena consultar outro modelo?

A lógica que coordena essas chamadas é o que chamamos de **orquestração de modelos**. Podemos escolher quem vai responder antes de gerar o texto, conferir um rascunho antes de pedir uma nova resposta ou consultar vários modelos e combinar os resultados. Vamos montar os três caminhos e comparar o que acontece com uma chamada direta.

## O que é o SupportFlow?

O SupportFlow simula o atendimento de uma loja dentro do console do Step Functions. Você assume o papel de atendente, cola uma mensagem fictícia e escolhe a estratégia pelo campo `mode`. No gráfico da execução, dá para acompanhar quais modelos participaram e o que cada um respondeu. No último exercício, o fluxo sugere uma equipe para o chamado. Nenhuma mensagem chega a um cliente ou a uma fila real.

## Arquitetura · três formas de decidir

### Roteamento dinâmico

![Roteamento dinâmico](architecture/1-pt.png)

*Roteamento dinâmico*

**1** O Step Functions pede ao Nova Micro que classifique a mensagem. **2** Uma função Lambda interpreta o rótulo. **3** Um estado `Choice` direciona dúvidas simples sobre prazo ao Nova Lite. **4** Os demais casos, inclusive rótulos inesperados, seguem para o Nova Pro. Essa regra é nossa e fica no fluxo.

### Cascata de modelos

![Validação do rascunho](architecture/2-pt.png)

*Validação do rascunho*

**1** O Lite escreve um rascunho. **2** A Lambda procura cada expressão da lista `required`. **3** Se encontrar todas, um estado `Pass` mantém o rascunho. **4** Se faltar alguma, o Pro recebe a pergunta original com instruções mais detalhadas da loja. Ele não recebe o rascunho.

### Ensemble

![Votação por maioria](architecture/3-pt.png)

*Votação por maioria*

**1** Um estado `Parallel` inicia três caminhos. **2** Micro, Lite e Pro escolhem um departamento, cada um por conta própria. **3** Quando os três terminam com sucesso, a Lambda conta os votos válidos. Dois votos iguais definem o destino. Sem maioria, o resultado é `REVIEW`.

## Antes de começar

- [ ] Use uma conta AWS de testes em **Leste dos EUA (Norte da Virgínia) · us-east-1**.
- [ ] Confira se pode invocar Nova Micro, Lite e Pro v1, criar recursos no Lambda e Step Functions, criar e passar papéis IAM e excluir logs e políticas.
- [ ] Use dados fictícios. O histórico guarda entradas e saídas. Chamadas aos modelos, transições, Lambda e logs podem gerar cobranças.

### O que vamos usar do GitHub?

Abra cada arquivo e use **Copy raw file** para copiar o conteúdo. Você pode fazer todo o laboratório no navegador, sem clonar o repositório, instalar a CLI ou criar uma stack.

```text
📁 SupportFlow
├── 🐍 lambda_function.py    Lógica de decisão / Decision logic
├── 📄 workflow.json         Estados e prompts / States and prompts
├── 📂 inputs/               6 + 7 casos / 6 + 7 cases
├── 🧪 test_checks.py        Testes locais / Local tests
├── 📊 results.csv           Medições / Measurements
├── 📂 architecture/         Diagramas / Diagrams
└── 📂 images/               Console AWS / AWS console
```

### O que você vai criar?

| Recurso | Tipo na AWS | Para que serve |
|---|---|---|
| `supportflow-check` | Função Lambda | Interpreta rótulos, confere rascunhos e conta votos |
| `SupportFlow214` | Máquina de estados Standard do Step Functions | Chama o Bedrock e a Lambda e escolhe a próxima etapa |
| Dois papéis de execução e suas políticas | IAM | A Lambda grava logs. O Step Functions invoca a função e os modelos |
| `/aws/lambda/supportflow-check` | Grupo do CloudWatch Logs | Registra as execuções da Lambda a partir da primeira chamada |

## 1. Teste os modelos Amazon Nova antes de orquestrar as chamadas

Um cliente conta que a loja cobrou duas vezes pelo mesmo pedido. Antes de responder, a equipe precisa decidir quem vai cuidar do chamado. No Playground, você vai experimentar essa triagem enviando a mesma mensagem ao Nova Micro, ao Lite e ao Pro, um de cada vez.

Cada modelo tem direito a um voto. Confira se ele devolve apenas um rótulo, **BILLING** para pagamentos, **DELIVERY** para entregas ou **RETURNS** para devoluções e produtos danificados. Para a cobrança duplicada, esperamos **BILLING**. Anote a resposta de cada modelo, o tempo que levou e os tokens de entrada e saída. Os três podem concordar e ainda assim levar tempos diferentes. Uma rodada só não basta para dizer qual é o mais rápido.

Na **etapa 7**, o Step Functions vai fazer as três chamadas em paralelo e a Lambda vai contar os votos. O Playground serve apenas para experimentar. O fluxo faz novas chamadas e não lê o histórico do chat.

Abra **Amazon Bedrock → Model catalog** e pesquise `Nova`. Vamos usar modelos já disponíveis sob demanda. Você não precisa provisionar um endpoint.

![Catálogo no Norte da Virgínia](images/01.png)

*Catálogo no Norte da Virgínia*

Abra **Nova Lite** e localize **Open in playground**. No seletor de modelos do chat, comece pelo **Nova Micro**. Abra uma conversa nova para cada modelo para que as respostas anteriores não influenciem a comparação.

![Página do Nova Lite](images/02.png)

*Página do Nova Lite*

Cole o texto abaixo e clique em **Run**. Vamos usar essas mesmas categorias na votação. Mantivemos os exemplos em inglês para que os termos coincidam com as verificações do código.

```text
Classify this support request. Output exactly one label: BILLING for payments, DELIVERY for shipping or RETURNS for damaged items or returns. No explanation.

I was charged twice for the same order. What should I do?
```

![O Micro classificou a cobrança duplicada como BILLING](images/03.png)

*O Micro classificou a cobrança duplicada como BILLING*

Troque para **Nova Lite** e repita. Confira se a resposta contém apenas o rótulo. Uma explicação adicional invalidaria esse voto.

![O Lite retornou o mesmo rótulo](images/04.png)

*O Lite retornou o mesmo rótulo*

Volte ao catálogo e abra **Nova Pro**. Confira a versão antes de repetir o teste.

![Identificação do Nova Pro v1](images/05.png)

*Identificação do Nova Pro v1*

Compare a contagem de tokens abaixo da resposta. O consenso em um exemplo simples é só uma primeira verificação.

![O Pro também escolheu BILLING](images/06.png)

*O Pro também escolheu BILLING*

### Quatro chamados, três modelos

Mantenha a instrução de classificação e troque apenas a mensagem do cliente. Abra uma conversa nova para cada combinação de modelo e chamado. Antes de testar a quarta mensagem, tente prever para qual equipe ela vai.

1. I was charged twice for the same order.
2. My package has not arrived yet.
3. I received a damaged product and want to return it.
4. My package arrived damaged, and I was charged twice.

Para comparar os votos, chamamos o Bedrock diretamente pelo AWS CloudShell em us-east-1, com a instrução de sistema do fluxo e temperatura 0. Cada linha mostra três respostas reais. O script contou os votos com a mesma regra da função Lambda. Você pode continuar pelo console e usar os [sete exemplos de entrada](inputs/votes) na etapa 7.

![Quatro chamados fictícios testados no Bedrock](images/37.png)

*Os três modelos escolheram, na ordem, BILLING, DELIVERY, RETURNS e RETURNS.*

No quarto chamado, o produto chegou danificado e houve uma cobrança duplicada. Os três escolheram RETURNS. Quem vai verificar a cobrança? A votação escolhe um destino, mas não garante que todos os problemas do cliente sejam resolvidos.

## 2. Crie a função Lambda

Abra **Lambda → Functions → Create function**. Se a tela inicial oferecer duas opções, escolha **Create an Event Function**. O Step Functions vai passar um evento JSON para a função.

![Opção de criação no Lambda](images/07.png)

*Opção de criação no Lambda*

Marque **Author from scratch**, digite `supportflow-check` e selecione **Python 3.13**. Mantenha a arquitetura padrão. O código usa apenas a biblioteca padrão do Python.

![Nome e ambiente de execução](images/08.png)

*Nome e ambiente de execução*

Deixe o Lambda criar um papel com permissões básicas de logs. Mantenha a URL da função e a VPC desativadas. O fluxo chama a função diretamente pelo ARN, o identificador do recurso na AWS. Confirme a criação.

![Papel de execução e opções adicionais](images/09.png)

*Papel de execução e opções adicionais*

Em **Code → Code source**, abra `lambda_function.py`. Substitua todo o exemplo pelo [código da função](lambda_function.py). Mantenha o nome do arquivo para que o Lambda encontre `lambda_handler`.

![O campo mode determina qual verificação executar](images/11.png)

*O campo mode determina qual verificação executar*

Clique em **Deploy** e aguarde a confirmação. Se você só salvar o arquivo no editor, o exemplo inicial pode continuar em execução.

![Código implantado](images/12.png)

*Código implantado*

Abra **Configuration → General configuration**. Copie o ARN da função e identifique os 12 dígitos entre a região e `function`. Você vai usá-los na definição do fluxo.

![Detalhes da função](images/13.png)

*Detalhes da função*

Em **Permissions**, anote o nome do papel para a limpeza. Quem chama os modelos é o Step Functions. Por isso, a permissão para invocar o Bedrock fica no papel do fluxo.

![Papel de execução da função Lambda](images/14.png)

*Papel de execução da função Lambda*

## 3. Monte o fluxo no Workflow Studio

Abra **Step Functions → State machines → Create state machine**. A máquina de estados define as etapas. A cada teste, você inicia uma execução separada da mesma máquina.

![Lista de máquinas de estados](images/15.png)

*Lista de máquinas de estados*

Escolha **Create from blank**, dê o nome `SupportFlow214`, marque **Standard** e avance. Assim, você poderá abrir o histórico para comparar a entrada e a saída de cada etapa.

![Fluxo Standard](images/16.png)

*Fluxo Standard*

Comece pela aba **Design**. O espaço de trabalho está vazio. Vamos carregar a definição nesse editor e depois conferir as decisões no gráfico.

![Área inicial do Workflow Studio](images/17.png)

*Área inicial do Workflow Studio*

Copie [workflow.json](workflow.json) para um editor de texto. Substitua as três ocorrências de `ACCOUNT_ID` pelos 12 dígitos da sua conta. Compare cada ARN da Lambda com o que você copiou. Preserve os dois pontos consecutivos nos ARNs dos modelos do Bedrock. Em **Code**, substitua todo o exemplo pelo JSON ajustado.

![A última referência à Lambda faz a contagem dos votos](images/18.png)

*A última referência à Lambda faz a contagem dos votos*

Volte a **Design** e selecione **Classify**. Procure `bedrock:invokeModel`. A instrução do sistema define o que é simples, `text.$` lê `$.message` e `ResultPath` guarda a resposta em `$.result` sem perder a pergunta.

![Integração nativa com o Bedrock](images/20.png)

*Integração nativa com o Bedrock*

Diminua o zoom e centralize o gráfico. Siga as setas a partir de **Strategy**. Essa primeira escolha lê o modo que você informou. Só o caminho de roteamento pede ao Micro que avalie a complexidade.

![Quatro caminhos, incluindo a chamada direta para comparação](images/21.png)

*Quatro caminhos, incluindo a chamada direta para comparação*

Abra **Config** e selecione **Create new role**. Assim, as permissões da máquina ficam separadas das permissões da função.

![Papel de execução do Step Functions](images/22.png)

*Papel de execução do Step Functions*

Mantenha **Logging** desativado neste exercício. O fluxo Standard guarda o próprio histórico. A Lambda continua gravando seus logs.

![Configuração de logs](images/23.png)

*Configuração de logs*

Clique em **Create**, confira as permissões geradas para `bedrock:InvokeModel` e `lambda:InvokeFunction`, anote o nome do papel e confirme. Se aparecer `AccessDenied`, confira esse papel e o ARN que falhou antes de alterar permissões.

![Revisão das permissões](images/24.png)

*Revisão das permissões*

## 4. Obtenha uma referência

Abra **SupportFlow214 → Start execution**. Em cada teste abaixo, cole o conteúdo do arquivo indicado em **Input**, escolha um nome único como `run-1-direct` e clique em **Start execution**. Comece com [1-direct](inputs/1-direct.json).

![Detalhes da primeira execução](images/26.png)

*Detalhes da primeira execução*

Abra **Execution input and output**. Em `Body.output.message.content[0].text`, o Pro informou o prazo de três a cinco dias úteis. Anote a duração e veja os tokens em `Body.usage`.

![O Pro respondeu em uma chamada](images/27.png)

*O Pro respondeu em uma chamada*

## 5. Acompanhe a mudança de rota

Execute [2-route](inputs/2-route.json) com a mesma pergunta. Em **Events**, localize **Classify** e **Read label**. Abra as saídas e compare o texto do modelo com o valor booleano que determina a escolha.

![Histórico de eventos](images/29.png)

*Histórico de eventos*

Expanda o gráfico. Como o Micro retornou `SIMPLE`, o campo `check.simple` ficou com o valor `true`. Siga o caminho destacado até o Lite.

![Rota da pergunta sobre entrega](images/30.png)

*Rota da pergunta sobre entrega*

Confira a resposta final. O Lite deu o mesmo prazo. Antes de responder, o fluxo precisou esperar a classificação, o que ajuda a explicar por que essa execução demorou mais.

![Prazo informado pelo Lite](images/31.png)

*Prazo informado pelo Lite*

Agora inicie [3-route](inputs/3-route.json). Mantenha `route` e troque apenas a mensagem por um relato de cobrança duplicada.

![Entrada sobre cobrança duplicada](images/32.png)

*Entrada sobre cobrança duplicada*

Abra **Simple request?**. Pela regra do prompt, tudo que foge de uma pergunta sobre prazo de entrega recebe o rótulo `COMPLEX`.

![O caminho padrão leva ao Pro](images/33.png)

*O caminho padrão leva ao Pro*

Leia a resposta. O Pro pediu o número do pedido para investigar a cobrança sem prometer um estorno.

![Resposta do Pro](images/34.png)

*Resposta do Pro*

## 6. Decida quando aproveitar o rascunho

Execute [4-cascade](inputs/4-cascade.json). Repare em `required`. A loja exige que a resposta mencione dias úteis para que o cliente saiba como considerar o fim de semana.

![Uma expressão obrigatória](images/35.png)

*Uma expressão obrigatória*

Selecione **Check draft**. O Lite incluiu `business days`. Com a lista `missing` vazia, o fluxo terminou em **Keep draft** após uma única chamada ao Bedrock.

![Caminho do rascunho aceito](images/36.png)

*Caminho do rascunho aceito*

Execute [5-cascade](inputs/5-cascade.json). O cliente quer devolver uma compra após 45 dias. Antes de ler a resposta final, abra **Check draft → Output**. No teste, o Lite mencionou o limite de 30 dias e a análise manual, mas esqueceu o comprovante.

```json
{"missing":["receipt"],"passed":false}
```

Abra **Revise with Pro**. A nova instrução pede explicitamente o comprovante e o Pro o incluiu. Como demos ao Pro uma informação extra, o teste demonstra a regra de escalonamento. Não dá para atribuir a melhoria apenas ao modelo. O fluxo termina sem validar a segunda resposta. Para provocar uma falha previsível, acrescente `CASE-XYZ` à lista obrigatória do teste 4.

## 7. Combine três votos

Execute [6-ensemble](inputs/6-ensemble.json). Lembra da cobrança duplicada que você testou no Playground? Agora o Step Functions envia a mesma mensagem aos três modelos em paralelo. Compare cada voto com as suas anotações. A Lambda escolhe o departamento quando pelo menos dois rótulos válidos coincidem. Sem maioria, ela devolve REVIEW. Expanda **Three votes** e selecione cada ramo. Compare os horários de início em **Events** e abra **Count votes → Output**.

```json
{"votes":["BILLING","BILLING","BILLING"],"queue":"BILLING"}
```

As três tarefas começaram entre 64 e 67 ms após o início da execução. A última terminou aos 389 ms. O trabalho acontece em paralelo, mas as três chamadas entram no custo. Se um ramo falhar, a execução falha antes da votação.

### Quando os modelos discordam

Para investigar uma votação dividida, inicie outra execução com o [caso 07](inputs/votes/07.json). O cliente já recebeu o reembolso e aguarda o produto de reposição. Abra **Three votes** e compare cada ramo com **Count votes → Output**. Veja o que aconteceu na primeira rodada pelo CloudShell.

![Primeira votação sobre a reposição](images/38.png)

*Micro e Lite escolheram DELIVERY. O Pro votou em RETURNS. DELIVERY venceu por 2 a 1.*

Repetimos os casos 05 a 07 com a mesma configuração. Repare no voto do Pro no caso 07. Ele mudou para DELIVERY. Mesmo com temperatura 0, os votos podem variar. O departamento escolhido continuou o mesmo.

![Segunda rodada e votos inválidos](images/39.png)

*O caso 05 foi para REVIEW. No caso 07, houve unanimidade na segunda rodada.*

Teste o [caso 05](inputs/votes/05.json). Invertemos a ordem das reclamações do caso 04 e mudamos um pouco a frase. O Micro devolveu BILLING. O Lite e o Pro retornaram mais de um rótulo cada, então esses votos foram descartados. Um voto válido não forma maioria. É uma situação diferente de receber três votos válidos para três equipes distintas.

[Confira as dez observações](vote_results.csv), incluindo as repetições. Se quiser reproduzir as chamadas diretas, abra a pasta do repositório no AWS CloudShell e execute `python3 compare_votes.py 01 02 03 04 05 06 07`. O [script opcional](compare_votes.py) usa Boto3 e chama os três modelos uma vez por caso. A lógica da Lambda roda localmente. Essas 21 chamadas faturáveis são independentes das seis execuções cronometradas do fluxo abaixo.

**Experimento opcional** · Abra a função Lambda, escolha **Test → Create new event** e cole este empate simulado. Clique em **Test**. O resultado esperado é `REVIEW`. Assim você testa a contagem sem chamar o Bedrock. Os [cinco testes locais](test_checks.py) também cobrem votos inválidos e termos ausentes.

```json
{"mode":"ensemble","results":[
  {"Body":{"output":{"message":{"content":[{"text":"BILLING"}]}}}},
  {"Body":{"output":{"message":{"content":[{"text":"DELIVERY"}]}}}},
  {"Body":{"output":{"message":{"content":[{"text":"RETURNS"}]}}}}
]}
```

## Como interpretar os resultados

[Medições reais](results.csv) · Duração total do fluxo e soma dos tokens das chamadas. Executamos cada entrada uma vez. Tempos e respostas podem variar.

| # | Modo | Modelos | ms | Tokens de entrada / saída |
|---|---|---|---:|---:|
| 1 | direct | Pro | 624 | 55 / 11 |
| 2 | route | Micro → Lite | 1143 | 81 / 15 |
| 3 | route | Micro → Pro | 1386 | 97 / 18 |
| 4 | cascade | Lite | 554 | 55 / 12 |
| 5 | cascade | Lite → Pro | 1356 | 145 / 41 |
| 6 | ensemble | Micro + Lite + Pro | 585 | 141 / 9 |

Compare primeiro os testes 1, 2 e 4. Eles respondem à mesma pergunta. Para estimar o custo, aplique os [preços de entrada e saída](https://aws.amazon.com/bedrock/pricing/) ao consumo de cada modelo separadamente e inclua a orquestração e a Lambda. O teste 6 só escolhe uma equipe, por isso seu tempo diz pouco sobre a geração de respostas.

## Limpeza pelo console

1. Em **Step Functions → State machines**, selecione `SupportFlow214` e clique em **Delete**. Aguarde a exclusão.
2. Em **Lambda → Functions**, selecione `supportflow-check` e escolha **Actions → Delete**.
3. Em **CloudWatch → Log groups**, exclua `/aws/lambda/supportflow-check`.
4. Em **IAM → Roles**, abra os dois papéis anotados. Anote as políticas exclusivas e apague os dois papéis do lab. Em **Policies**, remova apenas as políticas gerenciadas pelo cliente criadas para o exercício e sem vínculos restantes. Preserve as compartilhadas.

## Dicas para o exame

Observe quando a decisão acontece. Escolher um modelo antes de escrever indica roteamento. Avaliar a primeira resposta antes de recorrer a outro modelo indica cascata. Combinar previsões indica ensemble. Repetir uma chamada após um timeout resolve outro problema.

## Resumo e conclusão

Para a entrega, o primeiro rascunho já trazia a informação essencial. Na devolução, a ausência do comprovante deu um motivo concreto para tentar de novo. Em uma loja real, comece fornecendo a política completa aos dois modelos. Uma busca pela palavra “comprovante” aceita tanto “exigimos comprovante” quanto “dispensamos o comprovante”.

Antes de escolher uma estratégia, repita o teste com chamados já classificados e compare acertos, custo por resposta correta e o tempo dos casos mais lentos. Três modelos da mesma família podem cometer o mesmo erro, mesmo quando a votação é unânime.
