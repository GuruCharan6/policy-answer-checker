"""Run the examples or evaluate a single policy and reply."""

import argparse
import json
from pathlib import Path
import sys

from checker import check_answer


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--reference")
    parser.add_argument("--answer")
    args = parser.parse_args()
    if (args.reference is None) != (args.answer is None):
        parser.error("Supply --reference and --answer together.")
    try:
        if args.reference is None:
            path = Path(__file__).with_name("examples.json")
            cases = json.loads(path.read_text(encoding="utf-8"))
            output = [dict(case, result=check_answer(case["reference"], case["answer"]))
                      for case in cases]
        else:
            output = check_answer(args.reference, args.answer)
    except (ValueError, TypeError) as error:
        parser.error(str(error))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
