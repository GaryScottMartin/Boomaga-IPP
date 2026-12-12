#!/usr/bin/env python3
"""Normalize absolute input paths in a SyncTeX version 1 database.

Preserve synchronization mappings and recalculate byte-offset records.
Replace the database atomically only when its content changes.
"""

import argparse
import gzip
import os
import re
import stat
import sys
import tempfile
from pathlib import Path


INPUT_RECORD = re.compile(rb"^(Input:\d+:)([^\r\n]+)$")
OFFSET_RECORD = re.compile(rb"^!(\d+)$")


def validate(data):
    """Validate the format version and byte-offset records."""

    if not data.startswith(b"SyncTeX Version:1\n"):
        raise ValueError("Unsupported SyncTeX format version")

    previous = 0
    position = 0
    count = 0

    for line in data.splitlines(keepends=True):
        record = line.rstrip(b"\r\n")

        if record.startswith(b"!"):
            match = OFFSET_RECORD.fullmatch(record)

            if match is None:
                raise ValueError(
                    f"Invalid offset record at byte {position}"
                )

            recorded = int(match.group(1))
            expected = position - previous

            if recorded != expected:
                raise ValueError(
                    f"Offset mismatch at byte {position}: "
                    f"recorded={recorded}, expected={expected}"
                )

            previous = position
            count += 1

        position += len(line)

    if count == 0:
        raise ValueError("No SyncTeX offset records found")

    if not data.endswith(b"Post scriptum:\n"):
        raise ValueError("Missing or unsupported SyncTeX postamble")

    return count


def normalize(data):
    """Normalize input paths and reconstruct byte offsets."""

    output = bytearray()
    previous = 0
    paths_changed = 0
    offsets_changed = 0

    for line in data.splitlines(keepends=True):
        record = line.rstrip(b"\r\n")
        ending = line[len(record):]

        input_match = INPUT_RECORD.fullmatch(record)
        offset_match = OFFSET_RECORD.fullmatch(record)

        if input_match:
            prefix, filename = input_match.groups()

            if os.path.isabs(filename):
                normalized = os.path.normpath(filename)

                if normalized != filename:
                    record = prefix + normalized
                    paths_changed += 1

        elif offset_match:
            position = len(output)
            distance = position - previous

            replacement = b"!" + str(distance).encode("ascii")

            if replacement != record:
                offsets_changed += 1

            record = replacement
            previous = position

        output.extend(record)
        output.extend(ending)

    return bytes(output), paths_changed, offsets_changed


def atomic_replace(path, data):
    """Write a compressed replacement in the same directory."""

    mode = stat.S_IMODE(path.stat().st_mode)
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as stream:
            temporary = Path(stream.name)

            with gzip.GzipFile(
                filename="",
                mode="wb",
                fileobj=stream,
                mtime=0,
            ) as compressed:
                compressed.write(data)

            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())

        os.replace(temporary, path)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def process(path):
    """Validate, normalize, and conditionally replace a database."""

    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular SyncTeX database file")

    with gzip.open(path, "rb") as stream:
        original = stream.read()

    original_count = validate(original)

    modified, paths_changed, offsets_changed = normalize(original)

    modified_count = validate(modified)

    if original_count != modified_count:
        raise ValueError("Offset record count changed")

    if modified == original:
        print(f"SyncTeX: already normalized: {path}")
        return

    atomic_replace(path, modified)

    print(
        f"SyncTeX: normalized {path}\n"
        f"  Input paths changed:    {paths_changed}\n"
        f"  Offset records changed: {offsets_changed}\n"
        f"  Offset records verified: {modified_count}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "database",
        type=Path,
        help="Path to a compressed .synctex.gz database",
    )

    args = parser.parse_args()

    try:
        process(args.database)
    except (OSError, ValueError, EOFError) as error:
        print(f"SyncTeX ERROR: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
