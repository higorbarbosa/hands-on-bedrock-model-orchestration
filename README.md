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

Use **Copy raw file** for steps 1–7. Step 8 uses Git in AWS CloudShell to run the comparison. Nothing to install on your computer.

```text
📁 SupportFlow
├── 🐍 lambda_function.py    Lógica de decisão / Decision logic
├── 📄 workflow.json         Estados e prompts / States and prompts
├── 🐍 prompt_lab.py         Compare prompts in CloudShell
├── 📊 prompt_results.csv    Votes by ticket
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

A customer received a refund, but the replacement has not arrived. They want to know whether the return is complete. Should shipping or returns take the ticket?

Ask Micro, Lite and Pro separately. Record one vote per model and compare the labels before looking at the majority.

In **step 7**, Step Functions will run the three calls in parallel and Lambda will count the votes. The Playground is just a place to practice. The workflow makes fresh calls and never reads your chat history.

Open **Amazon Bedrock → Model catalog** and search for `Nova`. We’ll use existing models on demand. There is no endpoint to provision.

![The catalog in N. Virginia](images/01.png)

*The catalog in N. Virginia*

Open **Nova Lite** and locate **Open in playground**. In the chat model selector, start with **Nova Micro**. Open a fresh chat for each model so previous answers stay out of the comparison.

![Nova Lite model card](images/02.png)

*Nova Lite model card*

Open **Configurations**. Set **Temperature** to 0 and **Maximum output tokens** to 120. Paste the instruction below in **System prompts**.

~~~text
Classify this support request. Output exactly one label: BILLING for payments, DELIVERY for shipping or RETURNS for damaged items or returns. No explanation.
~~~

![The system prompt sets the three allowed labels.](images/40.png)

*The system prompt sets the three allowed labels.*

Close the panel. Paste only the customer message in the chat and choose **Run**.

~~~text
My refund was issued but I am still waiting for the replacement package. Is my return complete?
~~~

![Nova Micro chose DELIVERY.](images/03.png)

*Nova Micro chose DELIVERY.*

Start a fresh chat with Nova Lite. Check the settings and repeat both inputs exactly.

![Nova Lite also chose DELIVERY.](images/04.png)

*Nova Lite also chose DELIVERY.*

Select Nova Pro and repeat the test in a fresh chat.

![Nova Pro v1](images/05.png)

*Nova Pro v1*

The last question asks about a return. Would you still route this to shipping?

![Nova Pro chose RETURNS. Your votes may vary.](images/06.png)

*Nova Pro chose RETURNS. Your votes may vary.*

Micro and Lite focused on the missing package (**DELIVERY**). Pro chose **RETURNS**, which fits the final question. In step 7, look for these three labels in the execution output and check how Lambda resolves the split.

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

Start an execution with [6-ensemble](inputs/6-ensemble.json). Check that the message ends with **Is my return complete?** Open **Three votes** to see the parallel calls, then **Count votes → Output** to compare the individual labels with the queue. Lambda needs two matching valid votes. Otherwise it returns REVIEW.

![Micro and Lite voted DELIVERY. Pro voted RETURNS. DELIVERY won 2–1.](images/41.png)

*Micro and Lite voted DELIVERY. Pro voted RETURNS. DELIVERY won 2–1.*

Select the Nova Pro task and open its output. The final queue alone would hide this disagreement.

![Nova Pro returned RETURNS for the same request.](images/42.png)

*Nova Pro returned RETURNS for the same request.*

In **Events**, the calls started 69–73 ms into the run. The last completed at 336 ms and the workflow finished at 514 ms. Each call consumed 52 input tokens. All three calls count toward cost even though they overlap.

Compare the votes with the final queue. **DELIVERY** appears twice in the votes and once more as the result. The third vote was **RETURNS**. Lambda counts the labels, so the larger model has no extra weight.

## 8. Does giving each model a role help?

“My return is complete. When will the refund show up on my card?” The return is over. The customer wants to know when the money will arrive. Our fictional store routes the **last question** to the team that can answer it. That makes ticket 05 a **BILLING** case.

We set the answers for six tickets before running the test. The first three cover a double charge, a late parcel and a damaged item. Ticket 04 repeats the Playground question about return status. Ticket 06 asks where the replacement is. Can the models tell those two apart?

- **A · Same prompt.** All three models get the classification instruction from step 1.
- **B · Specialized prompts.** We add a short instruction before the same prompt. Micro looks for the main request, Lite identifies the pending step and Pro applies the store’s routing policy. Only Pro gets the explicit policy.

### Run both rounds in CloudShell

Open **CloudShell** in the AWS console in **us-east-1**. The commands download a copy into a temporary directory. [prompt_lab.py](prompt_lab.py) reads the model settings from workflow.json and calls Bedrock directly. It runs the same Lambda voting code locally. You don’t need to change Step Functions. Each run makes **36 billable calls** (6 tickets × 3 models × 2 rounds).

~~~bash
LAB=$(mktemp -d) && cd "$LAB" &&
git clone -q https://github.com/higorbarbosa/hands-on-bedrock-model-orchestration.git . &&
python3 prompt_lab.py
~~~

Read row **05** first. **Expected** is our answer key. Compare the three votes with **Majority**, then check **Match**. In A, all three voted RETURNS. They agreed and still got it wrong.

![Round A with one shared instruction](images/43.png)

In B, only Micro got 05 right. With three different votes, the code returned **REVIEW**. A person would need to decide. The lab flags the case without contacting anyone. We count it as a miss.

![Round B with a different role for each model](images/44.png)

**What changed?** Micro went from 3/6 to 5/6. Lite, Pro and the majority stayed at 4/6. Input tokens rose from 828 to 1,146. Output tokens fell from 61 to 58. For these six tickets, the extra instructions helped Micro but didn’t improve the group’s score.

Ticket 04 went to DELIVERY unanimously in both rounds, even though we expected RETURNS. In step 7, Pro voted RETURNS. These are fresh calls and results can vary even at temperature zero. [Compare the recorded votes](prompt_results.csv). Six tickets are a starting point, not enough to pick a winner for production.

When you finish, run `cd ~`. To remove the temporary copy, first check `echo "$LAB"` and then run `rm -ri -- "$LAB"` only if it points to this lab.

## Reading the results

[Measured runs](results.csv) · Total workflow duration, with tokens summed across calls. One run per input. Outputs and timings may vary.

| # | Mode | Models | ms | Tokens in / out |
|---|---|---|---:|---:|
| 1 | direct | Pro | 624 | 55 / 11 |
| 2 | route | Micro → Lite | 1143 | 81 / 15 |
| 3 | route | Micro → Pro | 1386 | 97 / 18 |
| 4 | cascade | Lite | 554 | 55 / 12 |
| 5 | cascade | Lite → Pro | 1356 | 145 / 41 |
| 6 | ensemble | Micro + Lite + Pro | 514 | 156 / 10 |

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
