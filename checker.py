"""Conservative claim checks for short English policies."""

from decimal import Decimal
import re

BOUNDARY = re.compile(r"(?:(?<!\d)\.|\.(?!\d)|[!?;])+|\n+")
JOIN = re.compile(r",?\s+(?:and|but)\s+", re.I)
PREDICATE = re.compile(
    r"\s+(?:is|are|was|were|can|may|must|will|do|does|has|have|"
    r"requires?|receives?|takes?|ships?|delivers?|expires?|costs?|appl(?:y|ies)|"
    r"includes?|offers?|gets?|needs?|pays?|qualif(?:y|ies))\b", re.I
)
CONDITION = re.compile(r"\b(if|unless|when|only|except|provided|for|before|after)\b", re.I)
EXACT = re.compile(r"\bexactly (\d+(?:\.\d+)?) (?:business |calendar )?"
                   r"(?:days?|hours?|weeks?|months?|minutes?)\b")
POLARITY = re.compile(r"^([\w -]+? (?:is|are|can|will|does|do)) (not )?([\w -]+)$")
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
GREETING = re.compile(r"(?:hello|hi|thanks|thank you)(?: for contacting us)?", re.I)
NEGATIVE = re.compile(r"\b(is|are|was|were|do|does|ca|wo)n['’]t\b")
AMOUNT = re.compile(
    r"[\w -]+ (?:costs?|is|are) (?:exactly )?"
    r"(?:[$€£₹] ?(?P<price>\d+(?:\.\d+)?)|(?P<rate>\d+(?:\.\d+)?) ?%)"
)
# Restrict shared objects to individually identifiable benefits.
BENEFIT = r"(?:free (?:delivery|shipping|pickup|returns)|cashback|points|priority support)"
BENEFITS = re.compile(
    rf"((?:premium |new )?(?:members|customers|subscribers) (?:receive|get) )"
    rf"({BENEFIT}) and ({BENEFIT})[.!?;]*", re.I
)


def usable(text):
    return any(char.isalnum() for char in text)


def normalize(text):
    text = " ".join(text.rstrip(".!?;,").casefold().split())
    stems = {"wo": "will", "ca": "can"}
    return NEGATIVE.sub(lambda m: stems.get(m[1], m[1]) + " not", text)


def clauses(sentence):
    # Keep a compound intact if a modifier could apply to both sides.
    parts = JOIN.split(sentence)
    if (len(parts) > 1 and not CONDITION.search(sentence)
            and all(PREDICATE.search(normalize(part)) for part in parts)):
        start = 0
        for join in JOIN.finditer(sentence):
            yield sentence[start:join.start()]
            start = join.end()
        yield sentence[start:]
    else:
        yield sentence


def sentences(text, *, policy):
    start = 0
    for boundary in BOUNDARY.finditer(text):
        end = boundary.end()
        # Drop the whole policy question before splitting off any clauses.
        if not (policy and "?" in boundary.group()) and usable(text[start:end]):
            yield from clauses(text[start:end].strip())
        start = end
    if usable(text[start:]):
        yield from clauses(text[start:].strip())


def segments(text, *, policy=False):
    """Keep the original quote alongside each independently checkable reading."""
    for line in text.splitlines():
        for span in sentences(BULLET.sub("", line), policy=policy):
            if GREETING.fullmatch(normalize(span)):
                continue
            benefits = BENEFITS.fullmatch(span)
            if benefits:
                prefix, first, second = benefits.groups()
                yield span, prefix + first
                yield span, prefix + second
            else:
                yield span, span


PARTICIPLES = {
    "returned": "return", "exchanged": "exchange", "renewed": "renew",
    "cancelled": "cancel", "canceled": "cancel",
}
PASSIVE = re.compile(
    r"(?P<object>[a-z-]+(?: [a-z-]+){0,3}) (?P<modal>can|may) "
    r"(?P<negative>not )?be (?P<verb>[a-z]+)(?: by customers)?"
    r"(?P<deadline> within \d+ (?:(?:business|calendar) )?(?:hour|day|week|month)s?)?"
)


def customer_voice(text):
    """Treat an omitted agent as generic customers only for narrow service actions."""
    text = re.sub(r"\bcannot\b", "can not", text)
    match = PASSIVE.fullmatch(text)
    if not match or match["verb"] not in PARTICIPLES:
        return text
    if re.search(r"\b(only|if|unless|and|or|not|never|except|no)\b", match["object"]):
        return text
    verb = PARTICIPLES[match["verb"]]
    return (f"customers {match['modal']} {match['negative'] or ''}{verb} "
            f"{match['object']}{match['deadline'] or ''}")


def signature(text):
    """Separate a comparable value from its entire surrounding context."""
    text = customer_voice(text)
    amount = AMOUNT.fullmatch(text)
    if amount and not re.search(r"\b(and|or|but|not|never|if|unless|between|to)\b", text):
        start, end = amount.span(amount.lastgroup)
        return ("quantity", text[:start], text[end:]), Decimal(text[start:end])
    quantities = list(EXACT.finditer(text))
    if len(quantities) == 1 and not re.search(r"\b(and|or|but|not|never)\b", text):
        match = quantities[0]
        start, end = match.span(1)
        return ("quantity", text[:start], text[end:]), Decimal(match[1])
    match = POLARITY.fullmatch(text)
    if match and not re.search(r"\b(and|or|but|never|only|unless|if|always)\b", text):
        subject, negative, predicate = match.groups()
        if "not" not in (subject + " " + predicate).split():
            return ("polarity", subject, predicate), bool(negative)
    return ("literal", text), None


def decide(claim, policy):
    text = normalize(claim)
    key, value = signature(text)
    matches = [(quote, other) for quote, (context, other) in policy if context == key]
    if not matches:
        return "UNSUPPORTED", None, "No rule matched the complete claim."
    if len({other for _, other in matches}) > 1:
        return "UNSUPPORTED", None, "Policy statements conflict about this claim."
    quote, other = matches[0]
    if other == value:
        return "SUPPORTED", quote, "The complete claim matches the policy."
    if key[0] == "quantity":
        return "CONTRADICTED", quote, "The policy specifies a different exact amount or duration."
    return "CONTRADICTED", quote, "The policy states the opposite."


def check_answer(reference: str, answer: str) -> dict:
    """Evaluate each answer claim using only the supplied policy."""
    if not isinstance(reference, str) or not isinstance(answer, str):
        raise TypeError("Reference and answer must be strings.")
    if not usable(reference) or not usable(answer):
        raise ValueError("Reference and answer must each contain letters or numbers.")

    policy = [(quote, signature(normalize(reading)))
              for quote, reading in segments(reference, policy=True)]
    claims = []
    for _, span in segments(answer):
        claim = span.rstrip(".!?;,").strip()
        if usable(claim):
            verdict, evidence, reason = decide(claim, policy)
            claims.append(dict(claim=claim, verdict=verdict, evidence=evidence, reason=reason))
    if not claims:
        raise ValueError("No usable claims in the answer.")
    supported = sum(item["verdict"] == "SUPPORTED" for item in claims)
    return {
        "claims": claims,
        "total_claims": len(claims),
        "supported_claims": supported,
        "faithfulness_score": round(supported / len(claims), 4),
    }
