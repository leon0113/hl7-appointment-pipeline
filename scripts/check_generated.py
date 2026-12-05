import argparse
from collections import Counter
from pathlib import Path

from pipeline.hl7_parser import parse_message


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse generated messages and summarise the results.")
    parser.add_argument("--input", type=Path, default=Path("data/generated"))
    args = parser.parse_args()

    triggers: Counter[str] = Counter()
    errors: Counter[str] = Counter()
    missing: Counter[str] = Counter()
    control_ids: Counter[str] = Counter()

    for path in sorted(args.input.glob("*.hl7")):
        try:
            message = parse_message(path.read_text(encoding="utf-8"))
        except ValueError as error:
            errors[str(error).split(":")[0]] += 1
            continue

        triggers[message.trigger_event] += 1
        control_ids[message.message_id] += 1
        if message.patient is None:
            missing["patient"] += 1
        else:
            if message.patient.birth_date is None:
                missing["birth_date"] += 1
            if message.patient.family_name is None:
                missing["name"] += 1

    parsed = sum(triggers.values())
    rejected = sum(errors.values())
    print(f"files: {parsed + rejected}")
    print(f"parsed: {parsed}")
    print(f"rejected: {rejected}")
    print(f"triggers: {dict(sorted(triggers.items()))}")
    print(f"duplicate control ids: {sum(1 for count in control_ids.values() if count > 1)}")
    print(f"missing: {dict(sorted(missing.items()))}")
    print("rejection reasons:")
    for reason, count in errors.most_common():
        print(f"  {count:>3}  {reason}")


if __name__ == "__main__":
    main()
