# Policy answer checker

Check a short English support reply against a supplied policy, one claim at a time.
The checker runs offline with Python 3.10+ and the standard library. It stores no inputs.

## Run from the repository root

Print the three examples as a JSON array with each input and its computed result.

```sh
python main.py
```

Check a custom reply by passing both flags together.

```sh
python main.py --reference "Pickup is free." --answer "Pickup is free."
```

```json
{
  "claims": [
    {
      "claim": "Pickup is free",
      "verdict": "SUPPORTED",
      "evidence": "Pickup is free.",
      "reason": "The complete claim matches the policy."
    }
  ],
  "total_claims": 1,
  "supported_claims": 1,
  "faithfulness_score": 1.0
}
```

Run the automated tests with

```sh
python -m unittest discover -s tests -v
```

Successful checks exit 0 even if every claim fails. Invalid arguments or empty
and punctuation-only inputs produce an error on stderr and exit 2.
Python callers can import `check_answer(reference, answer)` from `checker`.
It returns a dictionary and raises TypeError for non-strings or ValueError
for unusable text.

## Review the decisions

| Verdict | Meaning |
| --- | --- |
| SUPPORTED | The complete claim matches a policy statement. |
| CONTRADICTED | The same context has opposite polarity or an incompatible exact duration. |
| UNSUPPORTED | Manual review is needed because evidence is missing, uncertain or conflicting. The claim may still be true. |

The first two verdicts include a verbatim policy quote. Unsupported claims have
null evidence. In the mixed demo, the policy establishes the 30-day return
window but says nothing about free pickup. Only one of two claims is supported.

Following the [Ragas faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)
fraction, the checker divides supported occurrences by all occurrences, including
repeats, and rounds to four decimal places. It computes this locally. The score
does not measure confidence, accuracy or omitted information.

## Rules and limits

I chose deterministic rules so reviewers can run the checker immediately and
trace a decision to the supplied policy. When the wording is ambiguous, the
checker flags the claim for review. It uses no LLM or external service.

The checker removes common bullet markers, numbered list prefixes and a few
standalone greetings. It expands common negatives such as “aren’t” and “can't”.
For a short list of benefits it restores a shared subject and verb. For example,
“Members receive free delivery and cashback” becomes “Members receive free
delivery” and “Members receive cashback”. The second claim repeats the prefix
for clarity. Evidence still quotes the original policy verbatim.

The checker separates sentences and simple independent clauses joined by
“and” or “but” using a small verb list. It keeps noun lists, decimal numbers
and compounds with recognized shared conditions together. It compares entire
statements after normalizing case, spacing and terminal punctuation.

Simple negation such as “are refundable” versus “are not refundable” and
exact durations such as “exactly 7 days” versus “exactly 3 days” can establish
a conflict when the remaining wording matches. Equivalent decimal durations
compare equally. A shorter upper bound alone cannot be inferred from a longer
one. Conflicting policy statements with the same recognized context trigger review.

For simple prices and percentages after “costs”, “is” or “are”, the checker
compares decimal values with matching wording and currency symbols ($, £, €,
₹) or percent signs. “Delivery costs $10” contradicts “Delivery costs $20”.
Changing the currency instead triggers review. A policy listing two different
exact shipping prices in the same context also triggers review.

### Active and passive wording

For return, exchange, renew and cancel (including “canceled” and “cancelled”),
the checker compares simple passive clauses with their active forms. It reads
“Items can be returned within 30 days” as “Customers can return items within
30 days”. The original claim and evidence remain available in the output.

This assumes that an omitted actor means customers in these support policies.
That assumption could be wrong for a staff procedure. The rule accepts an
explicit “by customers”, keeps “can” and “may” distinct, and preserves
negation and simple “within” deadlines. It does not remove restrictions
such as “only members” or “if approved”.

## Observed results

All 16 automated test methods passed on Python 3.12.2, including 13
voice checks covering both directions, changed deadlines, eligibility,
negation and conflicting policy statements. The three demo scores
were 1.0, 0.0 and 0.5 in file order. Run the separate diagnostic set with

```sh
python evaluate.py
```

Four regression test methods cover two issues found outside the 18-case set.
Policy sentences ending in question marks are skipped before splitting clauses.
In “Pickup is free? No, it costs five dollars.” the question no longer supports
free pickup. The checker returns UNSUPPORTED because it cannot resolve “it”.
An explicit follow-up such as “Pickup is not free.” yields CONTRADICTED.

The clause rules now recognize “deliver” and “delivers”. With only free pickup
in the policy, “Pickup is free and we deliver on Sundays” yields SUPPORTED
and UNSUPPORTED in order (score 0.5). Unrecognized verbs can still leave
compound statements together.

The evaluation script prints differences against fixed expected verdicts, including
known misses. A case matches when its entire ordered verdict list matches.

| Measure | Original rules | Before voice rules | With voice rules |
| --- | ---: | ---: | ---: |
| Cases matched | 6/18 | 16/18 | 17/18 |
| Cases with different claim counts | 3 | 0 | 0 |
| False approvals in equal-count cases | 1 | 0 | 0 |
| Missed supported claims in equal-count cases | 5 | 2 | 1 |

The original rules approved a $5 shipping price even though the same policy
also specified $8. The updated rules flag the conflict. Claim-level counts
exclude cases where the number of claims differed because positions cannot
be reliably aligned. These examples guided development, so the results
describe this set only. The original column records the run before the changes.

The remaining miss received UNSUPPORTED despite expressing the policy.

| Policy | Answer |
| --- | --- |
| Membership can be cancelled at any time. | You may end your membership whenever you want. |

Next I would test contextual synonyms on fresh examples, including cases
where “end” refers to a date instead of a cancellation.
The checker does not assess omissions because the two inputs do not specify
which facts the customer needed.

## Development and verification

Codex wrote the fixtures, tests, checker, CLI and documentation from the
requirements. Expected labels and claim text were specified independently of
the checker. Tests compare those expectations with actual results, check
evidence against the original text, repeat inputs, vary subjects and amounts,
and run the CLI in subprocesses. No independent human review is claimed.
