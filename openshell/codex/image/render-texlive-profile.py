#!/usr/bin/env python3
"""RI-I05a: render the authorized BIPP TeX Live 2026 profile, without installing.

The caller must supply an existing private (0700, effective-UID-owned)
directory for the output. No installation destination is opened or created.
Production destination validation is a separate RI-I05b obligation.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import secrets
import stat
import sys

AUTHORIZED_YEAR = "2026"
TEMPLATE_SHA256 = "7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff"
TOKEN = "@TEXLIVE_YEAR@"
MAX_PROFILE_BYTES = 16384
EXPECTED_TEMPLATE = {
    "selected_scheme": "scheme-full",
    "TEXDIR": "/usr/local/texlive/@TEXLIVE_YEAR@",
    "TEXMFLOCAL": "/usr/local/texlive/texmf-local",
    "TEXMFSYSCONFIG": "/usr/local/texlive/@TEXLIVE_YEAR@/texmf-config",
    "TEXMFSYSVAR": "/usr/local/texlive/@TEXLIVE_YEAR@/texmf-var",
    "TEXMFHOME": "~/texmf",
    "TEXMFCONFIG": "~/.texlive@TEXLIVE_YEAR@/texmf-config",
    "TEXMFVAR": "~/.texlive@TEXLIVE_YEAR@/texmf-var",
    "binary_x86_64-linux": "1",
    "instopt_adjustpath": "0",
    "instopt_adjustrepo": "0",
    "instopt_letter": "1",
    "instopt_portable": "0",
    "instopt_write18_restricted": "1",
    "tlpdbopt_install_docfiles": "0",
    "tlpdbopt_install_srcfiles": "0",
    "tlpdbopt_autobackup": "0",
    "tlpdbopt_create_formats": "1",
    "tlpdbopt_desktop_integration": "0",
    "tlpdbopt_file_assocs": "0",
    "tlpdbopt_post_code": "1",
}
RECORD = re.compile(r"([A-Za-z][A-Za-z0-9_-]*) ([!-~]+)", re.ASCII)


class PolicyError(Exception):
    """An explicit profile or output policy rejection."""


def read_template(path: str) -> bytes:
    # Reject a final-component symlink; O_NONBLOCK avoids waiting on a FIFO.
    # The approved content digest also covers files reached through ancestors.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise PolicyError("template is not a regular file")
        if not 0 < info.st_size <= MAX_PROFILE_BYTES:
            raise PolicyError("template size outside permitted bounds")
        # One bounded snapshot is used for all checks and rendering.
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read(MAX_PROFILE_BYTES + 1)
        if not 0 < len(data) <= MAX_PROFILE_BYTES:
            raise PolicyError("template size outside permitted bounds")
        return data
    finally:
        os.close(fd)


def text_profile(data: bytes) -> str:
    if not data or not data.endswith(b"\n"):
        raise PolicyError("profile must end with LF")
    if any(b != 10 and not 32 <= b <= 126 for b in data):
        raise PolicyError("profile must contain printable ASCII and LF only")
    return data.decode("ascii")


def validate_settings(profile: str, expected: dict[str, str]) -> None:
    actual: dict[str, str] = {}
    # Unlike the permissive installer parser, accept only the approved grammar.
    for lineno, line in enumerate(profile.split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        match = RECORD.fullmatch(line)
        if match is None:
            raise PolicyError(f"malformed profile record on line {lineno}")
        key, value = match.groups()
        if key not in expected:
            raise PolicyError(f"unauthorized profile key: {key}")
        if key in actual:
            raise PolicyError(f"duplicate profile key: {key}")
        if value != expected[key]:
            raise PolicyError(f"unauthorized profile value: {key}")
        actual[key] = value
    missing = sorted(expected.keys() - actual.keys())
    if missing:
        raise PolicyError("missing profile keys: " + ", ".join(missing))


def render(data: bytes, year: str) -> bytes:
    if year != AUTHORIZED_YEAR:
        raise PolicyError("unsupported TeX Live release (only 2026 is qualified)")
    original = text_profile(data)
    if "@" in original.replace(TOKEN, ""):
        raise PolicyError("unexpected template placeholder")
    validate_settings(original, EXPECTED_TEMPLATE)
    if original.count(TOKEN) != 6:
        raise PolicyError("unexpected template placeholder count")
    if hashlib.sha256(data).hexdigest() != TEMPLATE_SHA256:
        raise PolicyError("template SHA-256 differs from the approved template")

    # No shell expansion, environment substitution or generic template engine.
    result = data.replace(TOKEN.encode("ascii"), year.encode("ascii"))
    rendered = text_profile(result)
    if "@" in rendered:
        raise PolicyError("unresolved rendered placeholder")
    expected = {key: value.replace(TOKEN, year)
                for key, value in EXPECTED_TEMPLATE.items()}
    validate_settings(rendered, expected)
    return result


def open_private_parent(path: str) -> tuple[int, str]:
    """Open an existing absolute output directory without following symlinks."""
    if not path.startswith("/"):
        raise PolicyError("output path must be absolute")
    components = path.split("/")[1:]
    if any(part in ("", ".", "..") for part in components):
        raise PolicyError("output path contains empty or traversal component")
    directory_flags = (os.O_RDONLY | os.O_DIRECTORY |
                       os.O_NOFOLLOW | os.O_CLOEXEC)
    fd = os.open("/", directory_flags)
    try:
        for part in components[:-1]:
            next_fd = os.open(part, directory_flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PolicyError("output parent must be private (0700) and owned by effective UID")
        return fd, components[-1]
    except BaseException:
        os.close(fd)
        raise


def publish_profile(path: str, data: bytes) -> None:
    """Write a private temporary file, then publish with atomic no-replace link."""
    parent, name = open_private_parent(path)
    temporary = None
    try:
        # Reject all existing entries, including broken symlinks.
        try:
            os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise PolicyError("output already exists")
        candidate = ".bipp-profile-" + secrets.token_hex(16)
        fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent)
        temporary = candidate
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # link() fails if any entry appeared at the target in the meantime.
        os.link(temporary, name, src_dir_fd=parent, dst_dir_fd=parent,
                follow_symlinks=False)
    finally:
        try:
            if temporary is not None:
                os.unlink(temporary, dir_fd=parent)
        finally:
            os.close(parent)


class Once(argparse.Action):
    """Reject ambiguous duplicate command-line settings."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"duplicate argument: {option_string}")
        setattr(namespace, self.dest, values)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--year", required=True, action=Once)
    parser.add_argument("--template", required=True, action=Once)
    parser.add_argument("--output", required=True, action=Once)
    args = parser.parse_args()
    try:
        if args.year != AUTHORIZED_YEAR:
            raise PolicyError("unsupported TeX Live release (only 2026 is qualified)")
        data = render(read_template(args.template), args.year)
        publish_profile(args.output, data)
    except (PolicyError, OSError) as error:
        print(f"ERROR: BIPP profile: {error}", file=sys.stderr)
        return 1
    print(f"PASS: rendered authorized TeX Live {args.year} profile; "
          f"{len(EXPECTED_TEMPLATE)} settings validated; no installation attempted")
    print(f"SHA-256: {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
