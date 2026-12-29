"""Run from the repository root in AWS CloudShell. 36 paid Bedrock calls."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from lambda_function import lambda_handler

# The last question determines the responsible team in this fictional store.
cases = [
    ("BILLING", "I was charged twice. Can you reverse the extra charge?"),
    ("DELIVERY", "My parcel is late. Where is it?"),
    ("RETURNS", "This item is broken. How do I return it?"),
    ("RETURNS", "My refund was issued but I am still waiting for the replacement package. Is my return complete?"),
    ("BILLING", "My return is complete. When will the refund show up on my card?"),
    ("DELIVERY", "I returned the broken item. Where is the replacement parcel?")
]
roles = {
    "micro": "Focus on the customer's main request. What are they asking for now?",
    "lite": "Identify the operational step still pending. Which team handles that step?",
    "pro": "Apply store policy. Route the final question. Refund posting is billing, parcel tracking is delivery and return status is returns."
}
branches = json.loads(Path("workflow.json").read_text())["States"]["Three votes"]["Branches"]


def request(branch, message, specialized):
    name = branch["StartAt"]
    params = branch["States"][name]["Parameters"]
    body = dict(params["Body"], messages=[{"role": "user", "content": [{"text": message}]}])
    if specialized:
        body["system"] = [{"text": roles[name] + " " + body["system"][0]["text"]}]
    return params["ModelId"], body


def main():
    import boto3
    client = boto3.client("bedrock-runtime", region_name="us-east-1")

    def invoke(branch, message, specialized):
        model, body = request(branch, message, specialized)
        response = client.invoke_model(modelId=model, body=json.dumps(body),
                                       contentType="application/json", accept="application/json")
        return {"Body": json.load(response["body"])}

    with ThreadPoolExecutor(max_workers=3) as pool:
        for specialized in (False, True):
            print("\n", "B | Specialized prompts" if specialized else "A | Same prompt", flush=True)
            print("Ticket  Expected    Micro       Lite        Pro         Majority    Match")
            hits = [0] * 4
            tokens = [0, 0]
            for i, (expected, message) in enumerate(cases, 1):
                jobs = [pool.submit(invoke, b, message, specialized) for b in branches]
                results = [j.result() for j in jobs]
                for r in results:
                    for k, key in enumerate(["inputTokens", "outputTokens"]):
                        tokens[k] += r["Body"]["usage"][key]
                decision = lambda_handler({"mode": "ensemble", "results": results}, None)
                labels = decision["votes"] + [decision["queue"]]
                hits = [n + (v == expected) for n, v in zip(hits, labels)]
                print(f"{i:02}      {expected:<12}" + "".join(f"{v:<12}" for v in labels)
                      + ("yes" if labels[-1] == expected else "no"), flush=True)
            print("Correct             " + "".join(f"{n}/6         " for n in hits))
            print(f"18 calls | {tokens[0]} input tokens | {tokens[1]} output tokens", flush=True)


if __name__ == "__main__":
    main()
