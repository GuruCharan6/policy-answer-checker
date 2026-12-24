"""Compare ordered verdicts with fixed expectations, including known misses."""

from checker import check_answer

S, U, C = "SUPPORTED", "UNSUPPORTED", "CONTRADICTED"
CASES = [
    ("Greeting", "Pickup is free.", "Thanks for contacting us! Pickup is free.", [S]),
    ("Bullets", "Pickup is free.", "1. Pickup is free.\n2. Delivery is free.", [S, U]),
    ("Shared benefits", "Members receive free delivery.",
     "Members receive free delivery and cashback.", [S, U]),
    ("Compound policy", "Members receive points and cashback.", "Members receive cashback.", [S]),
    ("Contraction", "Fees are not refundable.", "Fees aren’t refundable.", [S]),
    ("Negative", "Pickup isn't free.", "Pickup is free.", [C]),
    ("Price", "Delivery costs $10.", "Delivery costs $20.", [C]),
    ("Percentage", "The discount is 10%.", "The discount is 20%.", [C]),
    ("Decimal", "The fee is ₹4.50.", "The fee is ₹4.5.", [S]),
    ("Currency", "Delivery costs $10.", "Delivery costs €10.", [U]),
    ("Limit", "Save up to 20%.", "Save up to 30%.", [U]),
    ("Condition", "Pickup is free for members.", "Pickup is free.", [U]),
    ("Duration", "Repairs take exactly 4 hours.", "Repairs take exactly 2 hours.", [C]),
    ("Conflict", "Shipping costs $5. Shipping costs $8.", "Shipping costs $5.", [U]),
    ("Off topic", "Returns require a receipt.", "Our office is in Pune.", [U]),
    ("List", "A receipt and packaging are required.", "A receipt and packaging are required.", [S]),
    ("Paraphrase", "Membership can be cancelled at any time.",
     "You may end your membership whenever you want.", [S]),
    ("Passive", "Customers can return items within 30 days.",
     "Items can be returned within 30 days.", [S]),
]


def evaluate():
    correct = splits = false_approvals = missed = 0
    for name, policy, answer, expected in CASES:
        actual = [item["verdict"] for item in check_answer(policy, answer)["claims"]]
        if actual == expected:
            correct += 1
            continue
        print(name, "expected", expected, "got", actual)
        if len(actual) != len(expected):
            splits += 1
            continue
        for wanted, found in zip(expected, actual):
            false_approvals += found == S and wanted != S
            missed += found != S and wanted == S
    print(f"{correct}/{len(CASES)} cases matched, {splits} claim-count mismatches")
    print(f"Equal-count cases: {false_approvals} false approvals, {missed} missed supports")


if __name__ == "__main__":
    evaluate()
