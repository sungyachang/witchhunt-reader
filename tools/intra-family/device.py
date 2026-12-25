"""Collect only benchmark events from an X3. Never send buttons, files or settings."""
import argparse
import csv
import re
import time
from pathlib import Path

EVENTS = {
    "version": "VERSION:version=", "probe": "probe styles=", "load": "load ok=", "fallback": "clusters regular=",
    "page": "Page summary:", "turn": "PageTurn stats:", "heap": "HEAP_OK:free=",
    "ttf": r"TTF:(?:families=|none)", "section": r"createSectionFile spine=-?\d+ done: total=",
    "install": r"famil(?:y|ies) installed:", "memory": r"famil(?:y|ies) loaded: \d+ B scratch",
    "failure": r"families do not fit the font partition|does not fit the flash area|TTF_ERROR:",
}


def event(line):
    for name, pattern in EVENTS.items():
        if re.search(pattern, line):
            return name


def export(path):
    rows = []
    for line in path.read_text().splitlines():
        kind = event(line)
        if not kind:
            continue
        fields = dict(re.findall(r"(\w+)=(-?\d+(?:/\d+)?)", line))
        if kind == "memory":
            for key, value in zip(("scratch_B", "sd_cache_B", "style_B"), re.findall(r"(\d+) B ", line)):
                fields[key] = value
        if kind == "version":
            fields.update(re.findall(r"(commit|board)=([\w-]+)", line))
        rows.append(dict(seconds=line.split()[0], event=kind, **fields))
    with path.with_suffix(".csv").open("w", newline="") as f:
        columns = sorted({key for row in rows for key in row} - {"seconds", "event"})
        writer = csv.DictWriter(f, fieldnames=["seconds", "event", *columns])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} events")


def capture(port, path):
    import serial
    with path.open("x") as f, serial.Serial(port, 115200, timeout=0.25) as dev:
        dev.write(b"\r\nCMD:VERSION\r\n")
        start = time.monotonic()
        next_query = 2
        pending = bytearray()
        try:
            while True:
                now = time.monotonic() - start
                if now >= next_query:
                    dev.write(b"CMD:HEAP\r\nCMD:TTF\r\n")
                    next_query = now + 5
                pending.extend(dev.readline())
                if len(pending) > 8192:
                    pending.clear()
                if not pending.endswith(b"\n"):
                    continue
                line = pending.decode(errors="replace").strip()
                pending.clear()
                if event(line):
                    print(f"{now:.3f}", line, file=f, flush=True)
                    print(line)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--port", help="Omit to reprocess a saved log")
    args = parser.parse_args()
    if args.log.suffix != ".log":
        parser.error("Use a .log file")
    if args.port:
        capture(args.port, args.log)
    export(args.log)
