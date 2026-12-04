from pathlib import Path

from pipeline.hl7_parser import first_segment, group_segments, split_segments

for path in sorted(Path("sample_messages").glob("*.hl7")):
    grouped = group_segments(split_segments(path.read_text(encoding="utf-8")))
    counts = {segment_id: len(occurrences) for segment_id, occurrences in grouped.items()}
    print(path.name, counts)

raw = Path("sample_messages/01_s12_new.hl7").read_text(encoding="utf-8")
for label, variant in [("LF", raw), ("CR", raw.replace("\n", "\r")), ("CRLF", raw.replace("\n", "\r\n"))]:
    print(label, len(split_segments(variant)))

grouped = group_segments(split_segments(raw))
print(first_segment(grouped, "PID")[3])
print(first_segment(grouped, "TQ1"))

two_providers = raw.rstrip("\n") + "\nAIP|2||DR014^Akter^Nusrat|CONSULTING\n"
grouped = group_segments(split_segments(two_providers))
print([aip[3] for aip in grouped["AIP"]])

for bad in ["", "   \n  ", "PID|1||P1\nMSH|^~\\&|X", "MSH|^~\\&|X\npid|1"]:
    try:
        group_segments(split_segments(bad))
    except ValueError as error:
        print(f"ValueError: {error}")