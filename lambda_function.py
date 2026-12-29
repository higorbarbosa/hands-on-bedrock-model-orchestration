"""SupportFlow: deterministic checks only. No AWS API calls."""
from collections import Counter


def text(result):
    return result["Body"]["output"]["message"]["content"][0]["text"].strip()


def lambda_handler(event, context):
    mode = event["mode"]
    if mode == "ensemble":
        votes = [text(item).upper() for item in event["results"]]
        counts = Counter(v for v in votes if v in {"BILLING", "DELIVERY", "RETURNS"})
        winner = next((v for v, n in counts.items() if n >= 2), "REVIEW")
        return {"votes": votes, "queue": winner}
    draft = text(event["result"])
    if mode == "route":
        # Unexpected labels go to Pro.
        return {"label": draft, "simple": draft.upper() == "SIMPLE"}
    if mode != "cascade":
        raise ValueError("Unknown mode")
    # A narrow, testable policy check, not a confidence score.
    missing = [term for term in event["required"] if term.lower() not in draft.lower()]
    return {"draft": draft, "missing": missing, "passed": not missing}
