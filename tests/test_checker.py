import json
from pathlib import Path
import subprocess
import sys
import unittest

from checker import check_answer

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "examples.json").read_text(encoding="utf-8"))
S, U, C = "SUPPORTED", "UNSUPPORTED", "CONTRADICTED"


class CheckerTests(unittest.TestCase):
    def evaluate(self, policy, answer):
        result = check_answer(policy, answer)
        self.assertEqual(result, check_answer(policy, answer))
        for item in result["claims"]:
            self.assertTrue(item["reason"])
            if item["verdict"] == U:
                self.assertIsNone(item["evidence"])
            else:
                self.assertTrue(item["evidence"])
                self.assertIn(item["evidence"], policy)
        return result

    def test_examples(self):
        expected = {
            "supported": (["Exchanges require a receipt", "Gift cards never expire"], [S, S], 1.0),
            "unsupported": (["Weekend delivery is free", "Members receive cashback"], [U, U], 0.0),
            "mixed": (["Returns are allowed within 30 days", "pickup is free"], [S, U], 0.5),
        }
        self.assertEqual([case["id"] for case in CASES], list(expected))
        for case in CASES:
            with self.subTest(case=case["id"]):
                texts, labels, score = expected[case["id"]]
                result = self.evaluate(case["reference"], case["answer"])
                self.assertEqual(result["total_claims"], len(texts))
                self.assertEqual(result["supported_claims"], labels.count(S))
                self.assertEqual(result["faithfulness_score"], score)
                self.assertEqual([x["claim"] for x in result["claims"]], texts)
                self.assertEqual([x["verdict"] for x in result["claims"]], labels)

    def test_decisions(self):
        refund = "Refunds take exactly 7 days."
        for policy, answer, label, quote in [
            ("Fees are not refundable.", "Fees are refundable.", C, "Fees are not refundable."),
            ("Returns take exactly 30 days. " + refund, "Refunds take exactly 30 days.", C, refund),
            ("Delivery takes up to 7 days.", "Delivery takes up to 3 days.", U, None),
            ("Only members receive free delivery.", "Customers receive free delivery.", U, None),
            ("Receipts are required.", "Our office is in Pune.", U, None),
            ("A receipt and packaging are required.", "A receipt and packaging are required.", S,
             "A receipt and packaging are required."),
            ("Pickup is free.", "PICKUP   is free!", S, "Pickup is free."),
            ("Repairs take exactly 12 hours.", "Repairs take exactly 4 hours.", C,
             "Repairs take exactly 12 hours."),
            (refund, "Refunds take exactly 7 business days.", U, None),
            ("Pickup is free for members.", "Pickup is free.", U, None),
            ("Fees are $2.50.", "Fees are $2.50.", S, "Fees are $2.50."),
            ("Orders ship between 3 and 5 days.", "Orders ship between 3 and 5 days.", S,
             "Orders ship between 3 and 5 days."),
            ("Repairs take exactly 2.5 hours.", "Repairs take exactly 2.50 hours.", S,
             "Repairs take exactly 2.5 hours."),
            ("Pickup is free and fees apply if approved.", "Pickup is free.", U, None),
            ("Returns are allowed within 7 days.", "Returns are allowed within 3 days.", U, None),
        ]:
            with self.subTest(answer=answer):
                item, = self.evaluate(policy, answer)["claims"]
                self.assertEqual((item["verdict"], item["evidence"]), (label, quote))

    def test_conflict(self):
        item, = self.evaluate("Pickup is free. Pickup is not free.", "Pickup is free.")["claims"]
        self.assertEqual(item["verdict"], U)
        self.assertIn("conflict", item["reason"].lower())

    def test_repetition(self):
        result = self.evaluate("Pickup is free.", "Pickup is free but fees apply. Pickup is free.")
        self.assertEqual(result["faithfulness_score"], 0.6667)
        self.assertEqual(result["total_claims"], 3)

    def test_shared_benefits(self):
        policy = "Members receive free delivery and points."
        result = self.evaluate(policy, "Members receive free delivery and cashback.")
        first, second = result["claims"]
        self.assertEqual(first["claim"], "Members receive free delivery")
        self.assertEqual(first["evidence"], policy)
        self.assertEqual(second["claim"], "Members receive cashback")
        self.assertEqual([first["verdict"], second["verdict"]], [S, U])
        self.assertEqual(result["faithfulness_score"], 0.5)
        self.assertEqual(self.evaluate(policy, "Members receive points.")["supported_claims"], 1)

    def test_formatted_reply(self):
        policy = "Pickup is free. Fees aren't refundable. Delivery costs £3.50."
        answer = ("Thank you for contacting us!\n1. Pickup is free but fees aren’t refundable.\n"
                  "• Delivery costs £4.50.\n- Customers receive points.")
        result = self.evaluate(policy, answer)
        self.assertEqual([x["verdict"] for x in result["claims"]], [S, S, C, U])
        self.assertEqual(result["claims"][2]["evidence"], "Delivery costs £3.50.")
        with self.assertRaises(ValueError):
            check_answer(policy, "Hello! Thanks.")

    def test_price_conflict(self):
        policy = "Shipping costs $5. Shipping costs $8."
        item, = self.evaluate(policy, "Shipping costs $5.")["claims"]
        self.assertEqual(item["verdict"], U)
        self.assertIn("conflict", item["reason"].lower())

    def test_scope_and_amounts(self):
        for policy, answer, label in [
            ("The discount is 10%.", "The discount is 20%.", C),
            ("The fee is ₹4.50.", "The fee is ₹4.5.", S),
            ("The fee is $10.", "The fee is €10.", U),
            ("Save up to 10%.", "Save up to 20%.", U),
            ("Delivery costs $5 for members.", "Delivery costs $6.", U),
            ("Customers can't cancel.", "Customers can cancel.", C),
            ("Refunds are not available.", "Refunds aren’t available.", S),
            ("Members receive points and cashback if approved.", "Members receive points.", U),
        ]:
            with self.subTest(answer=answer):
                item, = self.evaluate(policy, answer)["claims"]
                self.assertEqual(item["verdict"], label)

    def test_voice(self):
        for policy, answer, expected in [
            ("Customers can exchange shoes within 14 days.", "Shoes can be exchanged within 14 days.", S),
            ("Orders may be canceled within 2 hours.", "Customers may cancel orders within 2 hours.", S),
            ("Customers can cancel bookings.", "Bookings can be cancelled.", S),
            ("Customers can renew passes.", "Passes can be renewed by customers.", S),
            ("Customers can't return tickets.", "Tickets can be returned.", C),
            ("Customers can return tickets.", "Tickets cannot be returned.", C),
            ("Customers can exchange shoes within 14 days.", "Shoes can be exchanged within 7 days.", U),
            ("Only members can return tickets.", "Tickets can be returned.", U),
            ("Customers can return unopened boxes.", "Boxes can be returned.", U),
            ("Customers may cancel orders.", "Orders must be cancelled.", U),
            ("Customers can renew passes if approved.", "Passes can be renewed.", U),
            ("Customers can renew passes.", "Passes can be renewed by staff.", U),
        ]:
            with self.subTest(policy=policy, answer=answer):
                item, = self.evaluate(policy, answer)["claims"]
                self.assertEqual(item["claim"], answer[:-1])
                self.assertEqual(item["verdict"], expected)
                self.assertEqual(item["evidence"], None if expected == U else policy)

    def test_voice_conflict(self):
        policy = "Customers can return tickets. Tickets cannot be returned."
        item, = self.evaluate(policy, "Customers can return tickets.")["claims"]
        self.assertEqual(item["verdict"], U)
        self.assertIn("conflict", item["reason"].lower())

    def test_question_is_not_policy_evidence(self):
        for policy in ("Pickup is free? No, it costs five dollars.",
                       "Pickup is free and shipping is included?!"):
            with self.subTest(policy=policy):
                item, = self.evaluate(policy, "Pickup is free.")["claims"]
                self.assertEqual(item["verdict"], U)
                self.assertIsNone(item["evidence"])

    def test_statement_after_question(self):
        for statement, expected in [("Pickup is not free.", C), ("Pickup is free.", S)]:
            result = self.evaluate("Pickup is free? " + statement, "Pickup is free.")
            item, = result["claims"]
            self.assertEqual((item["verdict"], item["evidence"]), (expected, statement))

    def test_independent_delivery_promise(self):
        result = self.evaluate("Pickup is free.", "Pickup is free and we deliver on Sundays.")
        self.assertEqual([(x["claim"], x["verdict"]) for x in result["claims"]],
                         [("Pickup is free", S), ("we deliver on Sundays", U)])
        self.assertEqual(result["faithfulness_score"], 0.5)

    def test_delivery_scope(self):
        policy = "Our courier delivers on Saturdays but fees apply."
        self.assertEqual(self.evaluate(policy, "Fees apply.")["supported_claims"], 1)
        restricted = "Pickup is free and we deliver on Sundays if approved."
        self.assertEqual(self.evaluate(restricted, "Pickup is free.")["supported_claims"], 0)

    def test_invalid(self):
        for value, error in [(None, TypeError), (1, TypeError), ("   ", ValueError), ("?!", ValueError)]:
            for args in [(value, "Valid"), ("Valid", value)]:
                with self.assertRaises(error):
                    check_answer(*args)

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "main.py", *args], cwd=ROOT,
                                  capture_output=True, encoding="utf-8")

        demo = run()
        self.assertEqual(demo.returncode, 0)
        self.assertEqual(json.loads(demo.stdout), [
            dict(case, result=check_answer(case["reference"], case["answer"])) for case in CASES
        ])
        custom = run("--reference", "Free.", "--answer", "Costs ₹50.")
        self.assertEqual(custom.returncode, 0)
        self.assertIn("₹50", custom.stdout)
        self.assertEqual(json.loads(custom.stdout)["faithfulness_score"], 0)
        for args in [("--reference", "Valid"), ("--answer", "Valid"),
                     ("--reference", "Valid", "--answer", " ")]:
            bad = run(*args)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, "")
            self.assertTrue(bad.stderr)
            self.assertNotIn("Traceback", bad.stderr)
