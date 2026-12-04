from pathlib import Path

for path in sorted(Path("sample_messages").glob("*.hl7")):
    raw = path.read_text(encoding="utf-8")
    lines = [line for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line]
    
    segments = {line[:3]: line.split("|") for line in lines}
    print(segments.keys())
    msh, sch = segments["MSH"], segments["SCH"]
    print(
        path.name,
        len(lines),
        msh[8].split("^")[1],
        msh[9],
        sch[2].split("^")[0],
        sch[9],
        sch[25],
    )