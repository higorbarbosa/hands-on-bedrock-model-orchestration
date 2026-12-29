# Hands-on | Coordinating Amazon Bedrock models with AWS Step Functions

[Português do Brasil](README.pt-BR.md) · **SupportFlow** · AIP-C01 · Skill 2.1.4

A store can answer most delivery questions with a single sentence. A return after the deadline takes more care. How do you decide when a quick answer is enough and when to spend another model call?

Model orchestration is the logic that makes that decision. You can choose a model before generating an answer, inspect a draft before asking for another one, or ask several models the same question and combine their answers. You’ll build all three paths and compare them with a direct call.

## What is SupportFlow?

SupportFlow is a small support simulator you run in the Step Functions console. You play the agent. Paste a fictional customer message and choose a strategy with `mode`. The execution graph shows which models ran and what each returned. The last exercise suggests a team for the ticket. Nothing is sent to a customer or an actual queue.

## Architecture · three ways to make a decision

### Dynamic routing

![Dynamic routing](architecture/1-en.png)

*Dynamic routing*

**1** Step Functions asks Nova Micro to classify the message. **2** A Lambda function reads the label. **3** A `Choice` state sends simple delivery questions to Nova Lite. **4** Anything else, including an unexpected label, goes to Nova Pro. This rule belongs to our workflow.

### Model cascading

![Draft validation](architecture/2-en.png)

*Draft validation*

**1** Lite writes a draft. **2** Lambda looks for every phrase listed in `required`. **3** If all are present, a `Pass` state keeps the draft. **4** Otherwise Pro receives the original question with more detailed store instructions. It never sees the draft.

### Ensemble

![Majority vote](architecture/3-en.png)

*Majority vote*

**1** A `Parallel` state starts three branches. **2** Micro, Lite and Pro each pick a department. **3** Once all branches succeed, Lambda counts valid votes. Two matching votes win. Otherwise the result is `REVIEW`.

## Before you start

- [ ] Use a sandbox AWS account in **US East (N. Virginia) · us-east-1**.
- [ ] Check permissions to invoke Nova Micro, Lite and Pro v1, create Lambda and Step Functions resources, create and pass IAM roles, and clean up logs and policies.
- [ ] Use fictional data. Execution history stores inputs and outputs. Model calls, state transitions, Lambda and logs can incur charges.

### What will you use from GitHub?

Open each file and use **Copy raw file**. You can complete the lab in the browser without cloning anything, installing a CLI or deploying a stack.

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

### What will you create?

| Resource | AWS type | Purpose |
|---|---|---|
| `supportflow-check` | Lambda function | Reads labels, checks drafts and counts votes |
| `SupportFlow214` | Step Functions Standard state machine | Calls Bedrock and Lambda and selects the next state |
| Two execution roles and their policies | IAM | Lambda writes logs. Step Functions invokes the function and the models |
| `/aws/lambda/supportflow-check` | CloudWatch Logs group | Records Lambda runs starting with the first invocation |

## 1. Testing Amazon Nova models before orchestrating them

A customer says the store charged them twice for one order. Before anyone replies, the support team needs to decide who should handle the ticket. In the Playground, you’ll try that decision yourself by sending the same request to Nova Micro, Lite and Pro, one at a time.

Each model gets one vote. Look for a single label, **BILLING** for payments, **DELIVERY** for shipping or **RETURNS** for returns and damaged items. For this ticket, expect **BILLING**. Write down each answer, the response time and the input and output token counts. Three models can agree on the label and still take different amounts of time. One run won’t tell you which model is fastest.

In **step 7**, Step Functions will run the three calls in parallel and Lambda will count the votes. The Playground is just a place to practice. The workflow makes fresh calls and never reads your chat history.

Open **Amazon Bedrock → Model catalog** and search for `Nova`. We’ll use existing models on demand. There is no endpoint to provision.

![The catalog in N. Virginia](images/01.png)

*The catalog in N. Virginia*

Open **Nova Lite** and locate **Open in playground**. In the chat model selector, start with **Nova Micro**. Open a fresh chat for each model so previous answers stay out of the comparison.

![Nova Lite model card](images/02.png)

*Nova Lite model card*

Paste this prompt and choose **Run**. We’ll reuse the same categories in the vote.

```text
Classify this support request. Output exactly one label: BILLING for payments, DELIVERY for shipping or RETURNS for damaged items or returns. No explanation.

I was charged twice for the same order. What should I do?
```

![Micro returned BILLING](images/03.png)

*Micro returned BILLING*

Switch to **Nova Lite** and repeat. Check whether the response contains only the label. Extra commentary would make this vote invalid.

![Lite returned the same label](images/04.png)

*Lite returned the same label*

Return to the catalog and open **Nova Pro**. Check the model version before running the prompt again.

![Nova Pro v1](images/05.png)

*Nova Pro v1*

Compare the token counts under the answer. Agreement on one obvious example is only a first check.

![Pro also picked BILLING](images/06.png)

*Pro also picked BILLING*

### Four tickets, three models

Keep the classification instruction and replace only the customer message. Start a fresh chat for each model and ticket. Before you run the fourth, predict which team will get it.

1. I was charged twice for the same order.
2. My package has not arrived yet.
3. I received a damaged product and want to return it.
4. My package arrived damaged, and I was charged twice.

For comparison, we called Bedrock directly from AWS CloudShell in us-east-1 with the workflow’s system instruction and temperature 0. Each row shows three real model outputs. The script counted votes using the same rule as the Lambda function. You can stay in the console and use the [seven sample inputs](inputs/votes) in step 7.

![Four live cases](images/37.png)

*All three chose BILLING, DELIVERY, RETURNS and RETURNS respectively.*

The fourth ticket mentions two problems. All three chose RETURNS, so a billing issue could still slip through. A majority picks a destination. It cannot tell you whether that destination covers every issue.

## 2. Create the Lambda function

Open **Lambda → Functions → Create function**. If the welcome screen offers two options, choose **Create an Event Function**. Step Functions will send a JSON event to the handler.

![Lambda entry point](images/07.png)

*Lambda entry point*

Select **Author from scratch**, enter `supportflow-check` and choose **Python 3.13**. Keep the default architecture. The code uses only the standard library.

![Function name and runtime](images/08.png)

*Function name and runtime*

Let Lambda create a new role with basic logging permissions. Leave the function URL and VPC options off. The workflow uses the function ARN directly. Choose **Create**.

![Execution role and optional settings](images/09.png)

*Execution role and optional settings*

Under **Code → Code source**, open `lambda_function.py`. Replace the entire example with [the handler](lambda_function.py). Keep the file name so the default handler can find `lambda_handler`.

![The function branches on mode](images/11.png)

*The function branches on mode*

Choose **Deploy** and wait for confirmation. Saving the editor alone can leave the sample code running.

![Deployment confirmed](images/12.png)

*Deployment confirmed*

Open **Configuration → General configuration**. Copy the function ARN and note the 12 digits between the region and `function`. You’ll use them in the workflow.

![Function details](images/13.png)

*Function details*

Under **Permissions**, note the role name for cleanup. Bedrock permissions belong to the workflow because that is where all model calls originate.

![Lambda execution role](images/14.png)

*Lambda execution role*

## 3. Build the workflow in Workflow Studio

Open **Step Functions → State machines → Create state machine**. A state machine defines the steps. Each time you provide a new input, you start a separate execution.

![State machine list](images/15.png)

*State machine list*

Choose **Create from blank**, name it `SupportFlow214`, select **Standard** and continue. Standard lets you inspect each step’s input and output in the execution history.

![Standard workflow](images/16.png)

*Standard workflow*

Look at **Design** first. The canvas is empty. We’ll load the state definition into this editor, then inspect the decisions visually.

![Empty Workflow Studio canvas](images/17.png)

*Empty Workflow Studio canvas*

Copy [workflow.json](workflow.json) into a text editor. Replace all three occurrences of `ACCOUNT_ID` with your account’s 12 digits. Compare each resulting Lambda ARN with the one you copied. Leave the double colon in Bedrock foundation model ARNs intact. In **Code**, replace the entire sample with the edited JSON.

![The last Lambda reference counts votes](images/18.png)

*The last Lambda reference counts votes*

Return to **Design** and select **Classify**. Look for `bedrock:invokeModel`. The system instruction defines complexity, `text.$` reads `$.message` and `ResultPath` stores the response under `$.result` while preserving the question.

![Native Bedrock integration](images/20.png)

*Native Bedrock integration*

Zoom out and center the graph. Follow **Strategy** from the top. This first choice reads the mode you provide. Only the routing path asks Micro to classify complexity.

![Four paths including the direct baseline](images/21.png)

*Four paths including the direct baseline*

Open **Config** and select **Create new role**. This separates the state machine’s permissions from the function’s permissions.

![Step Functions execution role](images/22.png)

*Step Functions execution role*

Keep **Logging** off for this lab. Standard retains its own execution history. Lambda still writes its own logs.

![Logging configuration](images/23.png)

*Logging configuration*

Choose **Create**, review the generated permissions for `bedrock:InvokeModel` and `lambda:InvokeFunction`, note the role name and confirm. If a call fails with `AccessDenied`, check this role and the affected ARN before changing permissions.

![Permission review](images/24.png)

*Permission review*

## 4. Establish a baseline

Open **SupportFlow214 → Start execution**. For each example below, paste the linked file into **Input**, use a unique name such as `run-1-direct` and choose **Start execution**. Begin with [1-direct](inputs/1-direct.json).

![First execution details](images/26.png)

*First execution details*

Open **Execution input and output**. Under `Body.output.message.content[0].text`, Pro gave a delivery estimate of three to five business days. Record the duration and check `Body.usage` for tokens.

![Pro answered in one call](images/27.png)

*Pro answered in one call*

## 5. Watch the route change

Start [2-route](inputs/2-route.json) with the same question. In **Events**, locate **Classify** and **Read label**. Open their outputs to compare the model’s text with the Boolean that drives the choice.

![Event history](images/29.png)

*Event history*

Expand the graph. Micro returned `SIMPLE`, so `check.simple` became `true`. Follow the highlighted path to Lite.

![Simple delivery question](images/30.png)

*Simple delivery question*

Check the final answer. Lite gave the same delivery window. The extra classification added a second sequential call, which helps explain why this run took longer.

![Lite’s delivery estimate](images/31.png)

*Lite’s delivery estimate*

Now start [3-route](inputs/3-route.json). Keep `route` and change only the customer message to a duplicate charge.

![Duplicate charge input](images/32.png)

*Duplicate charge input*

Inspect **Simple request?**. The classifier treats everything outside delivery times as `COMPLEX` by design.

![The default branch leads to Pro](images/33.png)

*The default branch leads to Pro*

Read the reply. Pro asked for the order ID so the team could investigate the charge without promising a refund.

![Pro’s response](images/34.png)

*Pro’s response*

## 6. Decide whether to keep the draft

Run [4-cascade](inputs/4-cascade.json). Look at `required`. The store expects the answer to specify business days so a customer can plan around weekends.

![A single required phrase](images/35.png)

*A single required phrase*

Select **Check draft**. Lite included `business days`. With `missing` empty, the workflow ended at **Keep draft** after one model call.

![The accepted draft](images/36.png)

*The accepted draft*

Run [5-cascade](inputs/5-cascade.json). A customer wants to return an item after 45 days. Open **Check draft → Output** before reading the final answer. In our run, Lite mentioned the 30-day limit and manual review but omitted the receipt.

```json
{"missing":["receipt"],"passed":false}
```

Open **Revise with Pro**. The new instructions explicitly require a receipt. Pro included it. We deliberately gave Pro extra information, so this example tests the escalation rule. It cannot isolate model quality. There is no second validation. For a repeatable failure, add `CASE-XYZ` to the required list in run 4.

## 7. Combine three votes

Run [6-ensemble](inputs/6-ensemble.json). Remember the duplicate charge from the Playground? Step Functions now sends that same message to all three models in parallel. Compare each vote with your notes. Lambda selects a department when at least two valid labels match and returns REVIEW otherwise. Expand **Three votes** and select each branch. Compare their start times in **Events**, then open **Count votes → Output**.

```json
{"votes":["BILLING","BILLING","BILLING"],"queue":"BILLING"}
```

All three tasks started between 64 and 67 ms after the execution began. The last one finished at 389 ms. Parallelism overlaps the work, but you still pay for three calls. If a branch fails, the workflow fails before counting votes.

### When the models disagree

For a split vote, start a new execution with [case 07](inputs/votes/07.json). The shopper already received a refund and is waiting for a replacement. Open **Three votes** and compare each branch with **Count votes → Output**. Here is the first CloudShell run for comparison.

![First vote on the replacement](images/38.png)

*Micro and Lite chose DELIVERY. Pro chose RETURNS. DELIVERY won 2–1.*

We repeated cases 05–07 with the same settings. Look at Pro’s vote on the last line of case 07. It changed to DELIVERY. Even at temperature 0, your votes may differ. The final department stayed the same.

![Repeat run and invalid votes](images/39.png)

*Case 05 went to REVIEW. Case 07 was unanimous on the second run.*

Try [case 05](inputs/votes/05.json). We reversed the order of the complaints in case 04 and changed the wording slightly. Micro returned BILLING. Lite and Pro each returned multiple labels, so neither response counted. One valid vote cannot form a majority. That is different from three valid votes for three different teams.

[See all ten observations](vote_results.csv), including the repeats. To reproduce the direct calls from a repository checkout in AWS CloudShell, run `python3 compare_votes.py 01 02 03 04 05 06 07`. The [optional script](compare_votes.py) uses Boto3 and calls the three models once per case. It runs the Lambda handler locally. These 21 billable calls are separate from the six timed workflow runs below.

**Optional experiment** · Open the Lambda function, choose **Test → Create new event** and paste this synthetic tie. Choose **Test**. Expect `REVIEW`. This exercises the counting code without invoking Bedrock. [Five local tests](test_checks.py) also cover invalid votes and missing terms.

```json
{"mode":"ensemble","results":[
  {"Body":{"output":{"message":{"content":[{"text":"BILLING"}]}}}},
  {"Body":{"output":{"message":{"content":[{"text":"DELIVERY"}]}}}},
  {"Body":{"output":{"message":{"content":[{"text":"RETURNS"}]}}}}
]}
```

## Reading the results

[Measured runs](results.csv) · Total workflow duration, with tokens summed across calls. One run per input. Outputs and timings may vary.

| # | Mode | Models | ms | Tokens in / out |
|---|---|---|---:|---:|
| 1 | direct | Pro | 624 | 55 / 11 |
| 2 | route | Micro → Lite | 1143 | 81 / 15 |
| 3 | route | Micro → Pro | 1386 | 97 / 18 |
| 4 | cascade | Lite | 554 | 55 / 12 |
| 5 | cascade | Lite → Pro | 1356 | 145 / 41 |
| 6 | ensemble | Micro + Lite + Pro | 585 | 141 / 9 |

Compare 1, 2 and 4 first. They answer the same question. To estimate cost, apply each model’s [input and output rates](https://aws.amazon.com/bedrock/pricing/) separately to its usage, then include orchestration and Lambda. Run 6 only assigns a team, so its duration tells us little about generating replies.

## Clean up in the console

1. In **Step Functions → State machines**, select `SupportFlow214` and choose **Delete**. Wait for deletion.
2. In **Lambda → Functions**, select `supportflow-check` and choose **Actions → Delete**.
3. In **CloudWatch → Log groups**, delete `/aws/lambda/supportflow-check`.
4. In **IAM → Roles**, open both roles you noted. Record their dedicated policies and delete the two lab roles. In **Policies**, remove only customer-managed policies created for this lab with no remaining attachments. Leave shared policies intact.

## Exam tips

Ask when the decision happens. Choosing a model before drafting points to routing. Checking the first answer before escalating points to cascading. Combining several predictions points to an ensemble. A retry after a timeout solves a different problem.

## Summary and conclusion

For delivery questions, the first draft already contained the key detail. For late returns, the missing receipt gave us a concrete reason to try again. In a real store, start by giving both models the complete policy. A phrase check can accept “no receipt required” just as easily as “receipt required”.

Before choosing a strategy, repeat the test on labeled tickets and compare correctness, cost per correct answer and tail latency. Three models from the same family can share the same mistake, even when every vote agrees.
