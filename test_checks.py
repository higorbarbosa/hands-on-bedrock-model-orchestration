"""Synthetic examples. No AWS calls or credentials."""
import unittest
from lambda_function import lambda_handler


def response(value):
    return {"Body": {"output": {"message": {"content": [{"text": value}]}}}}


class Checks(unittest.TestCase):
    def test_majority(self):
        self.assertEqual(self.vote("billing", "delivery", "BILLING"), "BILLING")

    def test_tie(self):
        self.assertEqual(self.vote("BILLING", "DELIVERY", "RETURNS"), "REVIEW")

    def test_invalid(self):
        self.assertEqual(self.vote("OTHER", "OTHER", "RETURNS"), "REVIEW")

    def vote(self, *labels):
        return lambda_handler({"mode": "ensemble", "results": list(map(response, labels))}, None)["queue"]

    def test_route(self):
        for label in ("SIMPLE", "COMPLEX", "UNKNOWN"):
            result = lambda_handler({"mode": "route", "result": response(label)}, None)
            self.assertEqual(result["simple"], label == "SIMPLE")

    def test_cascade(self):
        result = lambda_handler({"mode": "cascade", "result": response("Manual review"),
                                 "required": ["receipt", "manual review"]}, None)
        self.assertEqual(result["missing"], ["receipt"])
        self.assertFalse(result["passed"])
