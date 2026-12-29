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

Use **Copy raw file** nas etapas 1 a 7. Na etapa 8, vamos baixar o repositório no AWS CloudShell. Você não precisa instalar nada no computador.

```text
📁 SupportFlow
├── 🐍 lambda_function.py    Lógica de decisão / Decision logic
├── 📄 workflow.json         Estados e prompts / States and prompts
├── 🐍 prompt_lab.py         Comparação no CloudShell
├── 📊 prompt_results.csv    Votos por chamado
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

O cliente já recebeu o reembolso, mas o produto de reposição ainda não chegou. Ele quer saber se a devolução foi concluída. Quem deveria atender esse chamado, a equipe de entregas ou a de devoluções?

Consulte o Micro, o Lite e o Pro separadamente. Anote o voto de cada modelo para comparar as respostas antes de conferir a maioria.

Na **etapa 7**, o Step Functions vai fazer as três chamadas em paralelo e a Lambda vai contar os votos. O Playground serve apenas para experimentar. O fluxo faz novas chamadas e não lê o histórico do chat.

Abra **Amazon Bedrock → Model catalog** e pesquise `Nova`. Vamos usar modelos já disponíveis sob demanda. Você não precisa provisionar um endpoint.

![Catálogo no Norte da Virgínia](images/01.png)

*Catálogo no Norte da Virgínia*

Abra **Nova Lite** e localize **Open in playground**. No seletor de modelos do chat, comece pelo **Nova Micro**. Abra uma conversa nova para cada modelo para que as respostas anteriores não influenciem a comparação.

![Página do Nova Lite](images/02.png)

*Página do Nova Lite*

Abra **Configurations**. Defina **Temperature** como 0 e **Maximum output tokens** como 120. Em **System prompts**, cole a instrução abaixo.

~~~text
Classify this support request. Output exactly one label: BILLING for payments, DELIVERY for shipping or RETURNS for damaged items or returns. No explanation.
~~~

![A instrução define os três rótulos aceitos.](images/40.png)

*A instrução define os três rótulos aceitos.*

Feche o painel. Cole apenas a mensagem do cliente no chat e clique em **Run**.

~~~text
My refund was issued but I am still waiting for the replacement package. Is my return complete?
~~~

![O Nova Micro escolheu DELIVERY.](images/03.png)

*O Nova Micro escolheu DELIVERY.*

Abra uma conversa nova com o Nova Lite. Confira os parâmetros e repita os dois textos sem alterações.

![O Nova Lite também escolheu DELIVERY.](images/04.png)

*O Nova Lite também escolheu DELIVERY.*

Selecione o Nova Pro e repita o teste em uma conversa nova.

![Identificação do Nova Pro v1](images/05.png)

*Identificação do Nova Pro v1*

A pergunta final é sobre a devolução. Você ainda encaminharia o chamado para a equipe de entregas?

![O Nova Pro escolheu RETURNS. Os votos podem variar na sua execução.](images/06.png)

*O Nova Pro escolheu RETURNS. Os votos podem variar na sua execução.*

O pacote que ainda não chegou ajuda a entender os votos do Micro e do Lite (**DELIVERY**). Já a pergunta sobre a devolução ajuda a entender o voto do Pro (**RETURNS**). Na etapa 7, vamos conferir como a Lambda resolve esse placar de 2 a 1.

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

Inicie uma execução com [6-ensemble](inputs/6-ensemble.json). Confira se a mensagem termina com **Is my return complete?** Abra **Three votes** para ver as chamadas paralelas e **Count votes → Output** para comparar os votos com a fila escolhida. A Lambda precisa de dois votos válidos iguais. Sem maioria, devolve REVIEW.

![Com os votos do Micro e do Lite, DELIVERY venceu por 2 a 1.](images/41.png)

*Com os votos do Micro e do Lite, DELIVERY venceu por 2 a 1.*

Selecione a tarefa do Nova Pro e abra a saída. Se você olhasse só a fila final, perderia a divergência.

![O Nova Pro escolheu RETURNS para o mesmo chamado.](images/42.png)

*O Nova Pro escolheu RETURNS para o mesmo chamado.*

Em **Events**, as chamadas começaram entre 69 e 73 ms após o início. A última terminou aos 336 ms e o fluxo aos 514 ms. Cada chamada consumiu 52 tokens de entrada. Mesmo em paralelo, as três entram no custo.

Compare os votos com a fila escolhida. **DELIVERY** aparece duas vezes nos votos e mais uma vez no resultado. O terceiro voto foi **RETURNS**. A Lambda dá o mesmo peso a cada modelo.

## 8. Dar uma função a cada modelo ajuda?

“Já concluí a devolução. Quando o estorno vai aparecer no meu cartão?” A dúvida agora é sobre o dinheiro. Na nossa loja fictícia, quem responde à **última pergunta** fica com o chamado. Por isso, o gabarito do chamado 05 é **BILLING**.

Definimos o gabarito de seis chamados antes do teste. Os três primeiros tratam de cobrança duplicada, atraso na entrega e produto danificado. O 04 repete a pergunta do Playground sobre o andamento da devolução. O 06 pergunta onde está o produto de reposição. Será que os modelos percebem a diferença?

- **A · Instrução comum.** Os três modelos recebem a instrução de classificação da etapa 1.
- **B · Instruções especializadas.** Acrescentamos uma orientação antes da instrução original. O Micro identifica o pedido principal, o Lite procura a etapa pendente e o Pro aplica a regra da loja. Só o Pro recebe a regra explícita.

### Execute as duas rodadas no CloudShell

No console AWS, abra o **CloudShell** em **us-east-1**. Os comandos baixam uma cópia em uma pasta temporária. O [prompt_lab.py](prompt_lab.py) lê as configurações do workflow.json e chama o Bedrock diretamente. Ele usa o código da Lambda no próprio terminal para contar os votos. Você pode deixar o Step Functions como está. Cada execução faz **36 chamadas faturáveis** (6 chamados × 3 modelos × 2 rodadas).

~~~bash
LAB=$(mktemp -d) && cd "$LAB" &&
git clone -q https://github.com/higorbarbosa/hands-on-bedrock-model-orchestration.git . &&
python3 prompt_lab.py
~~~

Comece pela linha **05**. **Expected** é o gabarito. Compare os três votos com a decisão em **Majority**. A coluna **Match** indica se a decisão acertou. Em A, os três votaram em RETURNS. Houve unanimidade e, mesmo assim, a equipe escolhida estava errada.

![Rodada A com a mesma instrução para todos](images/43.png)

Em B, só o Micro acertou o chamado 05. Como cada modelo escolheu uma equipe, o código devolveu **REVIEW**. Alguém precisaria decidir. O laboratório apenas sinaliza a revisão, sem avisar ninguém. Contamos esse caso como erro.

![Rodada B com uma orientação diferente para cada modelo](images/44.png)

**O que mudou?** O Micro passou de 3 para 5 acertos em 6. Lite, Pro e a maioria continuaram com 4 de 6. O consumo passou de 828 para 1.146 tokens de entrada e de 61 para 58 de saída. Nestes seis exemplos, as instruções extras ajudaram o Micro, mas a votação não melhorou.

No chamado 04, esperávamos RETURNS. Nas duas rodadas, os três votaram em DELIVERY. Na etapa 7, o Pro tinha votado em RETURNS. São chamadas novas e o resultado pode variar mesmo com temperatura zero. [Confira os votos registrados](prompt_results.csv). Seis exemplos ajudam a entender a votação, mas são poucos para escolher uma estratégia de produção.

Ao terminar, execute `cd ~`. Para excluir a cópia temporária, confira o caminho com `echo "$LAB"` e use `rm -ri -- "$LAB"` somente se ele apontar para a pasta deste teste.

## Como interpretar os resultados

[Medições reais](results.csv) · Duração total do fluxo e soma dos tokens das chamadas. Executamos cada entrada uma vez. Tempos e respostas podem variar.

| # | Modo | Modelos | ms | Tokens de entrada / saída |
|---|---|---|---:|---:|
| 1 | direct | Pro | 624 | 55 / 11 |
| 2 | route | Micro → Lite | 1143 | 81 / 15 |
| 3 | route | Micro → Pro | 1386 | 97 / 18 |
| 4 | cascade | Lite | 554 | 55 / 12 |
| 5 | cascade | Lite → Pro | 1356 | 145 / 41 |
| 6 | ensemble | Micro + Lite + Pro | 514 | 156 / 10 |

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
