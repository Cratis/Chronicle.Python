# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Regenerate the telemetry name table from the public constants without importing the SDK or client."""

from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parent.parent
START = "<!-- telemetry-reference:start -->"
END = "<!-- telemetry-reference:end -->"


def signal(constant: str, name: str) -> str:
    if constant == "SCOPE":
        return "Scope"
    if name.startswith("cratis.chronicle.client."):
        return "Span"
    if constant.endswith("_DURATION"):
        return "Histogram"
    if constant.endswith("_EVENT"):
        return "Span event"
    if name.startswith("cratis.chronicle.event_sequence.") and not constant.endswith("_OUTCOME"):
        return "Counter"
    return "Attribute"


def main() -> None:
    constants = run_path(str(ROOT / "src/cratis_chronicle/telemetry.py"))["WellKnownTelemetryNames"]
    rows = ["| Signal | Name |", "| --- | --- |"]
    rows.extend(f"| {signal(key, name)} | `{name}` |" for key, name in vars(constants).items() if key.isupper())
    page = ROOT / "Documentation/telemetry.md"
    content = page.read_text(encoding="utf-8")
    before, rest = content.split(START)
    _, after = rest.split(END)
    page.write_text("\n".join([before + START, "", *rows, "", END + after]), encoding="utf-8")


if __name__ == "__main__":
    main()
