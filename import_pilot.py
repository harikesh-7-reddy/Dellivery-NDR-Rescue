"""Prepare the two local, Git-ignored test fixtures from a permitted pilot ZIP."""

import argparse, json, zipfile
from pathlib import Path


def prepare(archive):
    def rows(file, count):
        source = next(m for m in z.infolist() if m.filename.split("/")[-1] == file)
        if source.file_size > 10_000_000:
            raise ValueError("Unexpected pilot size")
        records = [
            json.loads(line) for line in z.read(source).decode("utf-8-sig").splitlines()
        ]
        if len(records) != count:
            raise ValueError("Unexpected pilot row count")
        return records

    with zipfile.ZipFile(archive) as z:
        events = rows("ndr_events.jsonl", 2000)
        samples = rows("sample_conversations.jsonl", 300)
    for r in events:
        r["customer"] = {"preferred_language": r["customer"].get("preferred_language")}
        r["address"] = {k: r["address"][k] for k in ("city", "pincode")}
    data = Path(__file__).parent / "data"
    data.mkdir(exist_ok=True)
    for name, items in (("ndr_events", events), ("sample_conversations", samples)):
        path = data / (name + ".jsonl")
        if (
            path.exists()
            and list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
            != items
        ):
            raise ValueError(
                "Move older local fixtures before importing different data"
            )
        if not path.exists():
            path.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items),
                encoding="utf-8",
            )
    print(
        "Prepared 2,000 redacted events and 300 conversation samples for local testing."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    prepare(parser.parse_args().archive)
