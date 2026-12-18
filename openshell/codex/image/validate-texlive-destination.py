#!/usr/bin/env python3
"""RI-I05b: read-only destination and capacity guard for TeX Live 2026.

The production CLI checks only the real /usr/local/texlive prefix and requires
Linux x86-64 with effective UID 0. There is no alternate-root, skip-space-check,
or installation option. The selected-byte estimate must ultimately come from
the authenticated installer closure (RI-I05c); a standalone positive result
is an observation, not authority to start installation.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import sys

YEAR = "2026"
PREFIX = "/usr/local/texlive"
PROFILE_SHA256 = "a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd"
PROFILE_BYTES = 705
MIB = 1024**2
RESERVE_MIB = 1024
MAX_FILESYSTEM_BYTES = 2**63 - 1
MAX_SELECTED_BYTES = MAX_FILESYSTEM_BYTES - RESERVE_MIB * MIB - (MIB - 1)
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
NO_DISKCHECK_VARIABLES = ("TEXLIVE_INSTALL_NO_DISKCHECK", "TL_INSTALL_NO_DISKCHECK")


class PolicyError(Exception):
    """An explicit destination, profile or capacity policy rejection."""


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"duplicate argument: {option_string}")
        setattr(namespace, self.dest, values)


def validate_year(year: str) -> None:
    if year != YEAR:
        raise PolicyError("unsupported TeX Live release (only 2026 is qualified)")


def reject_diskcheck_bypass(environ) -> None:
    for name in NO_DISKCHECK_VARIABLES:
        if name in environ:
            raise PolicyError(f"disk-check bypass variable prohibited: {name}")


def parse_selected_bytes(value: str) -> int:
    # Limit the input before int conversion; reject noncanonical numeric forms.
    if not re.fullmatch(r"[1-9][0-9]{0,18}", value, flags=re.ASCII):
        raise PolicyError("selected bytes must be a canonical positive decimal integer")
    size = int(value)
    if size > MAX_SELECTED_BYTES:
        raise PolicyError("selected bytes exceed supported range")
    return size


def required_capacity(selected_bytes: int) -> int:
    if (type(selected_bytes) is not int or
            not 1 <= selected_bytes <= MAX_SELECTED_BYTES):
        raise PolicyError("selected bytes outside supported positive integer range")
    rounded_mib = (selected_bytes + MIB - 1) // MIB
    return (rounded_mib + RESERVE_MIB) * MIB


def validate_rendered_profile(path: str, owner_uid: int) -> None:
    """Read an exact, private rendered profile without following symlinks."""
    if not path.startswith("/"):
        raise PolicyError("rendered profile path must be absolute")
    parts = path.split("/")[1:]
    if any(part in ("", ".", "..") for part in parts):
        raise PolicyError("rendered profile path has empty or traversal component")
    parent = os.open("/", DIR_FLAGS)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, DIR_FLAGS, dir_fd=parent)
            os.close(parent)
            parent = next_fd
        pinfo = os.fstat(parent)
        if (pinfo.st_uid != owner_uid or
                stat.S_IMODE(pinfo.st_mode) != 0o700):
            raise PolicyError("profile parent must be owned by expected UID with mode 0700")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW |
                     os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise PolicyError("rendered profile is not a regular file")
            if (info.st_uid != owner_uid or
                    stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise PolicyError("rendered profile requires expected owner, mode 0600 and one link")
            if info.st_size != PROFILE_BYTES:
                raise PolicyError("rendered profile size differs from approved profile")
            with os.fdopen(os.dup(fd), "rb") as stream:
                data = stream.read(PROFILE_BYTES + 1)
            if (len(data) != PROFILE_BYTES or
                    hashlib.sha256(data).hexdigest() != PROFILE_SHA256):
                raise PolicyError("rendered profile SHA-256 differs from approved profile")
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def trusted_directory(fd: int, label: str, owner_uid: int) -> tuple[int, int]:
    info = os.fstat(fd)
    if not stat.S_ISDIR(info.st_mode):
        raise PolicyError(f"not a destination ancestor directory: {label}")
    if info.st_uid != owner_uid:
        raise PolicyError(f"destination ancestor has unexpected owner: {label}")
    if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PolicyError(f"destination ancestor is group/other writable: {label}")
    if not info.st_mode & stat.S_IXUSR:
        raise PolicyError(f"destination ancestor lacks owner search permission: {label}")
    if label == "/usr/local" and not info.st_mode & stat.S_IWUSR:
        raise PolicyError("destination parent lacks owner write permission: /usr/local")
    return info.st_dev, info.st_ino


def open_local(root_fd: int, owner_uid: int) -> tuple[int, tuple]:
    """Descriptor-anchored walk of the fixed path, shared with fixture tests.

    root_fd is supplied by trusted code only. The CLI always opens real '/'.
    """
    identities = [trusted_directory(root_fd, "/", owner_uid)]
    usr = os.open("usr", DIR_FLAGS, dir_fd=root_fd)
    try:
        identities.append(trusted_directory(usr, "/usr", owner_uid))
        local = os.open("local", DIR_FLAGS, dir_fd=usr)
        try:
            identities.append(trusted_directory(local, "/usr/local", owner_uid))
        except BaseException:
            os.close(local)
            raise
        return local, tuple(identities)
    finally:
        os.close(usr)


def require_absent_prefix(local_fd: int) -> None:
    # lstat semantics are essential: a dangling symlink is an existing entry.
    try:
        os.stat("texlive", dir_fd=local_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise PolicyError(f"fresh installation required; prefix already exists: {PREFIX}")


def available_capacity(local_fd: int) -> int:
    # f_bavail, not f_bfree, excludes reserved blocks. No df output parsing.
    info = os.fstatvfs(local_fd)
    values = (info.f_flag, info.f_frsize, info.f_blocks,
              info.f_bavail, info.f_bfree)
    if any(type(value) is not int for value in values) or info.f_flag < 0:
        raise PolicyError("destination filesystem capacity is indeterminate")
    if info.f_flag & os.ST_RDONLY:
        raise PolicyError("destination filesystem is read-only")
    if not (info.f_frsize > 0 and info.f_blocks > 0 and
            0 <= info.f_bavail <= info.f_bfree <= info.f_blocks and
            info.f_blocks * info.f_frsize <= MAX_FILESYSTEM_BYTES):
        raise PolicyError("destination filesystem capacity is indeterminate")
    return info.f_bavail * info.f_frsize


def validate_destination(root_fd: int, owner_uid: int, selected_bytes: int) -> tuple[int, int]:
    """Observe existing ancestors, absent prefix and capacity without mkdir.

    The two path observations detect some changes during checking. They are
    not a lock, reservation, mount namespace, or protection from a privileged
    concurrent writer. A production caller must integrate the final gate at the
    first write boundary and must not regard this result as durable authority.
    """
    required = required_capacity(selected_bytes)
    local, identities = open_local(root_fd, owner_uid)
    try:
        require_absent_prefix(local)
        available = available_capacity(local)
        if available < required:
            raise PolicyError(f"insufficient destination capacity: "
                              f"{available} bytes available; {required} bytes required")
        # Reopen the fixed hierarchy and confirm it still identifies the same
        # directories and the prefix is absent after the capacity observation.
        fresh_local, fresh_identities = open_local(root_fd, owner_uid)
        try:
            if fresh_identities != identities:
                raise PolicyError("destination ancestor identity changed during validation")
            require_absent_prefix(fresh_local)
        finally:
            os.close(fresh_local)
        return required, available
    finally:
        os.close(local)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--year", required=True, action=Once)
    parser.add_argument("--profile", required=True, action=Once)
    parser.add_argument("--selected-bytes", required=True, action=Once)
    args = parser.parse_args()
    try:
        validate_year(args.year)
        selected = parse_selected_bytes(args.selected_bytes)
        reject_diskcheck_bypass(os.environ)
        if sys.platform != "linux" or os.uname().machine != "x86_64":
            raise PolicyError("production destination guard requires Linux x86-64")
        if os.geteuid() != 0:
            raise PolicyError("production destination guard requires effective UID 0")
        validate_rendered_profile(args.profile, 0)
        root = os.open("/", DIR_FLAGS)
        try:
            required, available = validate_destination(root, 0, selected)
        finally:
            os.close(root)
    except (PolicyError, OSError) as error:
        print(f"ERROR: BIPP destination: {error}", file=sys.stderr)
        return 1

    print(f"Selected installed-size estimate: {selected} bytes")
    print(f"Minimum additional reserve: {RESERVE_MIB} MiB")
    print(f"Required capacity (rounded plus reserve): {required} bytes")
    print(f"Available capacity: {available} bytes")
    print(f"PASS: fresh destination {PREFIX}/{YEAR}; read-only observation; "
          "no installation authorized or attempted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
