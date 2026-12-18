#!/usr/bin/env python3
"""RI-I05b qualification: private destination fixtures and read-only CLI checks.

No privileges, mounts, package downloads or installation are needed. Capacity
and alternate ownership simulations are explicit in-process test doubles; no
test-root or fake-capacity option exists in the production validator.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import importlib.util
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

RENDERER_SHA = "0bdd7610cf231882a59331ee7ca985760e7b9a45f31e6779640d569cd73e2c58"
TEMPLATE_SHA = "7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff"
PROFILE_SHA = "a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd"
MIB = 1024**2
RESERVE = 1024 * MIB
UID = os.geteuid()
SELECTED = 4798 * MIB + 1    # synthetic, not a statement about the live database
REQUIRED = 4799 * MIB + RESERVE
REAL_FSTAT = os.fstat
REAL_STATVFS = os.fstatvfs


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root):
    result = {}
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISREG(info.st_mode):
            payload = path.read_bytes()
        elif stat.S_ISLNK(info.st_mode):
            payload = os.readlink(path)
        else:
            payload = None
        result[str(path.relative_to(root))] = (
            info.st_mode, info.st_uid, info.st_gid, info.st_nlink, payload)
    return result


def filesystem(available=REQUIRED, *, frsize=1, total=None, free=None, flags=0):
    """Build synthetic, internally consistent statvfs values unless overridden."""
    blocks = available // frsize if frsize > 0 else 0
    return SimpleNamespace(
        f_frsize=frsize, f_blocks=blocks if total is None else total,
        f_bavail=blocks, f_bfree=blocks if free is None else free,
        f_flag=flags, f_bsize=4096)


def directory(path, mode=0o700):
    path.mkdir(mode=mode)
    path.chmod(mode)
    return path


class Suite:
    def __init__(self, guard, validator, root, profile):
        self.guard = guard
        self.validator = validator
        self.root = root
        self.profile = profile
        self.count = 0

    def run(self, title, action, *, diagnostic=None, setup=None):
        self.count += 1
        case = directory(self.root / f"case-{self.count:03d}")
        fake_root = directory(case / "root")
        directory(fake_root / "usr", 0o755)
        local = directory(fake_root / "usr" / "local", 0o755)
        private = directory(case / "private")
        profile = private / "profile"
        profile.write_bytes(self.profile)
        profile.chmod(0o600)
        fixture = SimpleNamespace(case=case, root=fake_root, local=local, profile=profile,
                                  prefix=local / "texlive")
        if setup is not None:
            setup(fixture)
        before = inventory(case)
        try:
            if diagnostic is None:
                action(fixture)
            else:
                try:
                    action(fixture)
                except (self.guard.PolicyError, OSError) as error:
                    require(diagnostic in str(error), f"unexpected rejection: {error}")
                else:
                    raise RuntimeError("unexpected acceptance")
            require(inventory(case) == before, "fixture bytes/entries/modes changed")
        except Exception as error:
            print(f"not ok {self.count} - {title}", flush=True)
            print(f"# {error}", flush=True)
            raise
        print(f"ok {self.count} - {title}", flush=True)

    def validate(self, f, *, selected=SELECTED, capacity=None, expected=REQUIRED,
                 uid=UID, check_profile=True):
        if check_profile:
            self.guard.validate_rendered_profile(str(f.profile), UID)
        root_fd = os.open(f.root, self.guard.DIR_FLAGS)
        try:
            if capacity is None:
                capacity = filesystem()
            with patch.object(self.guard.os, "fstatvfs", return_value=capacity) as fake:
                result = self.guard.validate_destination(root_fd, uid, selected)
                require(fake.call_count == 1, "capacity query not exactly once")
            require(result == (expected, capacity.f_bavail * capacity.f_frsize),
                    f"unexpected capacity result: {result}")
        finally:
            os.close(root_fd)

    def cli(self, f, *, year="2026", selected=str(SELECTED), extra=(), omit=(),
            env_extra=None, diagnostic):
        args = [sys.executable, "-I", str(self.validator)]
        for key, value in (("--year", year), ("--profile", str(f.profile)),
                           ("--selected-bytes", selected)):
            if key not in omit:
                args.append(key + "=" + value)
        args.extend(extra)
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
               "HOME": str(f.case), "TMPDIR": str(f.case)}
        if env_extra:
            env.update(env_extra)
        result = subprocess.run(args, env=env, cwd=f.case, capture_output=True,
                                text=True, timeout=10)
        combined = result.stdout + result.stderr
        require(result.returncode in (1, 2) and diagnostic in combined and
                "Traceback" not in combined,
                f"unexpected CLI result: exit={result.returncode}, {combined}")


def load_guard(path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("bipp_destination", path)
    require(spec is not None and spec.loader is not None, "cannot import validator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def qualify(s):
    run, guard, valid = s.run, s.guard, s.validate

    run("DV-01: fresh hierarchy; exact capacity threshold", valid)
    run("DV-01: fresh hierarchy; capacity above threshold",
        lambda f: valid(f, capacity=filesystem(REQUIRED + 4096, frsize=4096)))
    run("DV-01: owner read-only root is allowed when /usr/local is writable",
        valid, setup=lambda f: f.root.chmod(0o500))

    # Every possible existing prefix entry is rejected, regardless of content.
    def existing_file(f):
        f.prefix.write_bytes(b"do not overwrite\n")
    def empty_prefix(f):
        directory(f.prefix)
    def populated_prefix(f):
        directory(f.prefix)
        directory(f.prefix / "2026")
        (f.prefix / "2026" / "marker").write_bytes(b"existing installation")
    def shared_prefix(f):
        directory(f.prefix)
        directory(f.prefix / "texmf-local")
    def old_year(f):
        directory(f.prefix)
        directory(f.prefix / "2025")

    for label, setup in (
        ("empty prefix", empty_prefix),
        ("target-year installation", populated_prefix),
        ("shared local tree", shared_prefix),
        ("old release", old_year),
        ("existing regular file", existing_file),
        ("FIFO", lambda f: os.mkfifo(f.prefix, 0o600)),
        ("symlink to actual directory", lambda f: f.prefix.symlink_to(f.root / "usr")),
        ("dangling symlink", lambda f: f.prefix.symlink_to(f.case / "nonexistent")),
    ):
        run("DV-02: reject " + label, valid, setup=setup,
            diagnostic="fresh installation required; prefix already exists")

    def replace_directory(f, which, kind):
        path = f.root / which
        # Move the original subtree within the private fixture only.
        original = f.case / "original"
        path.rename(original)
        if kind == "symlink":
            path.symlink_to(original, target_is_directory=True)
        elif kind == "file":
            path.write_bytes(b"not directory")
        elif kind == "fifo":
            os.mkfifo(path, 0o600)
        # otherwise leave missing

    for which in ("usr", "usr/local"):
        for kind in ("symlink", "file", "fifo", "missing"):
            run(f"DV-03: reject {kind} ancestor {which}", valid,
                setup=lambda f, w=which, k=kind: replace_directory(f,w,k),
                diagnostic=("No such file" if kind == "missing" else "Not a directory"))

    for relative, label in ((".", "/"), ("usr", "/usr"), ("usr/local", "/usr/local")):
        for mode in (0o775, 0o757, 0o777, 0o1777):
            run(f"DV-04: reject writable ancestor {label} mode {mode:o}", valid,
                setup=lambda f,r=relative,m=mode: (f.root / r).chmod(m),
                diagnostic="destination ancestor is group/other writable: " + label)
        # Simulate a wrong owner for each descriptor; no chown/root required.
        def foreign(f, r=relative):
            target = (f.root / r).stat()
            def wrong_owner(fd):
                info = REAL_FSTAT(fd)
                if (info.st_dev, info.st_ino) == (target.st_dev, target.st_ino):
                    return SimpleNamespace(st_mode=info.st_mode,
                                           st_uid=UID+1, st_dev=info.st_dev,
                                           st_ino=info.st_ino)
                return info
            with patch.object(guard.os, "fstat", side_effect=wrong_owner):
                valid(f)
        run(f"DV-04: simulated foreign owner {label}", foreign,
            diagnostic="destination ancestor has unexpected owner: " + label)
    run("DV-04: reject non-searchable local parent", valid,
        setup=lambda f: f.local.chmod(0o600),
        diagnostic="destination ancestor lacks owner search permission: /usr/local")
    run("DV-04: reject non-writable local parent", valid,
        setup=lambda f: f.local.chmod(0o555),
        diagnostic="destination parent lacks owner write permission")

    # Exact upward rounding, minimal byte, aligned and partial-MiB cases.
    for selected, expected in (
        (1, MIB + RESERVE), (MIB - 1, MIB + RESERVE),
        (MIB, MIB + RESERVE), (MIB + 1, 2*MIB + RESERVE),
        (SELECTED, REQUIRED), (guard.MAX_SELECTED_BYTES,
                              ((guard.MAX_SELECTED_BYTES+MIB-1)//MIB)*MIB+RESERVE),
    ):
        run(f"DV-05: capacity boundary selected={selected}",
            lambda f,n=selected,e=expected: valid(f,selected=n,expected=e,
                                                   capacity=filesystem(e)))
    for selected in (0, -1, 1.0, True, "1024", None, guard.MAX_SELECTED_BYTES+1):
        run(f"DV-05: invalid internal estimate {selected!r}",
            lambda f,n=selected: valid(f,selected=n),
            diagnostic="selected bytes outside supported positive integer range")

    run("DV-06: one byte below rounded requirement",
        lambda f: valid(f,capacity=filesystem(REQUIRED-1)),
        diagnostic="insufficient destination capacity")
    run("DV-06: reserve cannot be skipped",
        lambda f: valid(f,capacity=filesystem(REQUIRED-RESERVE)),
        diagnostic="insufficient destination capacity")
    run("DV-06: reserved filesystem blocks are excluded",
        lambda f: valid(f,capacity=filesystem(REQUIRED-1,free=REQUIRED+RESERVE,
                                               total=REQUIRED+RESERVE)),
        diagnostic="insufficient destination capacity")
    run("DV-06: zero available blocks on otherwise valid filesystem",
        lambda f: valid(f,capacity=filesystem(0,total=100,free=10)),
        diagnostic="insufficient destination capacity")
    run("DV-06: read-only filesystem",
        lambda f: valid(f,capacity=filesystem(flags=os.ST_RDONLY)),
        diagnostic="destination filesystem is read-only")
    for label, capacity in (
        ("zero fragment size", filesystem(frsize=0)),
        ("negative fragment size", filesystem(frsize=-1)),
        ("zero total blocks", filesystem(total=0)),
        ("negative available blocks", filesystem(-1,total=100,free=50)),
        ("available exceeds free", filesystem(free=REQUIRED-1)),
        ("free exceeds total", filesystem(total=REQUIRED-1)),
        ("unknown all-ones block count", filesystem(2**64-1)),
        ("unknown flags", filesystem(flags=-1)),
        ("unrepresentable filesystem size", filesystem(2**63, frsize=4096)),
    ):
        run("DV-06: indeterminate " + label, lambda f,c=capacity: valid(f,capacity=c),
            diagnostic="destination filesystem capacity is indeterminate")
    def capacity_error(f):
        fd = os.open(f.root, guard.DIR_FLAGS)
        try:
            with patch.object(guard.os, "fstatvfs", side_effect=OSError(errno.EIO, "test capacity error")):
                guard.validate_destination(fd, UID, SELECTED)
        finally:
            os.close(fd)
    run("DV-06: unavailable filesystem statistics", capacity_error,
        diagnostic="test capacity error")

    def real_capacity(f):
        fd = os.open(f.local, guard.DIR_FLAGS)
        try:
            # Real read-only observation, not a minimum-space claim for /tmp.
            info = REAL_STATVFS(fd)
            with patch.object(guard.os, "fstatvfs", return_value=info):
                available = guard.available_capacity(fd)
            require(available == info.f_bavail*info.f_frsize, "statvfs conversion")
            print(f"# actual fixture filesystem available bytes: {available}", flush=True)
        finally:
            os.close(fd)
    run("DV-06: actual fixture filesystem statistics", real_capacity)

    # Test both rechecks with injected observations, no mutation during validation.
    def prefix_reappears(f):
        original = guard.require_absent_prefix
        calls = 0
        def observation(fd):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise guard.PolicyError("fresh installation required; prefix already exists")
            return original(fd)
        with patch.object(guard, "require_absent_prefix", side_effect=observation):
            valid(f)
    run("DV-07: simulated prefix appearance during validation", prefix_reappears,
        diagnostic="fresh installation required; prefix already exists")
    def identity_changes(f):
        original = guard.open_local
        calls = 0
        def observation(fd, uid):
            nonlocal calls
            calls += 1
            local_fd, identities = original(fd,uid)
            if calls == 2:
                device, inode = identities[-1]
                identities = (*identities[:-1], (device,inode+1))
            return local_fd, identities
        with patch.object(guard, "open_local", side_effect=observation):
            valid(f)
    run("DV-07: simulated changed ancestor identity", identity_changes,
        diagnostic="destination ancestor identity changed")

    # Actual RI-I05a renderer output, plus altered-profile rejection cases.
    run("DV-08: exact private rendered profile", valid)
    def modify_profile(f):
        f.profile.write_bytes(f.profile.read_bytes().replace(b"scheme-full",b"scheme-fake"))
    def profile_link(f):
        other = f.profile.with_name("other")
        f.profile.rename(other)
        f.profile.symlink_to(other)
    def parent_link(f):
        old = f.profile.parent
        original = f.case/"original-private"
        old.rename(original)
        old.symlink_to(original, target_is_directory=True)
    for label, setup, diag in (
        ("changed same-size profile", modify_profile, "rendered profile SHA-256 differs"),
        ("changed profile length", lambda f: f.profile.write_bytes(b"invalid"), "profile size differs"),
        ("profile mode 0644", lambda f: f.profile.chmod(0o644), "requires expected owner, mode 0600"),
        ("profile hardlink", lambda f: os.link(f.profile,f.profile.with_name("alias")), "one link"),
        ("profile symlink", profile_link, "Too many levels of symbolic links"),
        ("profile parent symlink", parent_link, "Not a directory"),
        ("nonprivate profile parent", lambda f: f.profile.parent.chmod(0o755), "profile parent must be owned"),
        ("absent profile", lambda f: f.profile.unlink(), "No such file"),
        ("directory instead of profile", lambda f: (f.profile.unlink(),directory(f.profile)), "not a regular file"),
        ("FIFO instead of profile", lambda f: (f.profile.unlink(),os.mkfifo(f.profile,0o600)), "not a regular file"),
    ):
        run("DV-08: reject " + label, valid, setup=setup, diagnostic=diag)
    for variant, diag in (
        ("relative", "must be absolute"), ("dotdot", "traversal component"),
        ("double slash", "traversal component"),
    ):
        def bad_profile(f,v=variant):
            target = {"relative":"profile",
                      "dotdot":str(f.profile.parent)+"/../private/profile",
                      "double slash":str(f.profile.parent)+"//profile"}[v]
            guard.validate_rendered_profile(target, UID)
        run("DV-08: reject " + variant + " profile path", bad_profile, diagnostic=diag)
    run("DV-08: unexpected profile parent owner",
        lambda f: guard.validate_rendered_profile(str(f.profile),UID+1),
        diagnostic="profile parent must be owned by expected UID")
    def wrong_profile_owner(f):
        target = f.profile.stat()
        def wrong_owner(fd):
            info = REAL_FSTAT(fd)
            if (info.st_dev,info.st_ino)==(target.st_dev,target.st_ino):
                return SimpleNamespace(st_mode=info.st_mode,st_uid=UID+1,
                                       st_nlink=info.st_nlink,st_size=info.st_size)
            return info
        with patch.object(guard.os,"fstat",side_effect=wrong_owner):
            valid(f)
    run("DV-08: simulated foreign profile owner",wrong_profile_owner,
        diagnostic="rendered profile requires expected owner")

    for year in ("2025", "2027", "20260", "２０２６", " 2026", ""):
        run(f"DV-09: reject release {year!r}",
            lambda f,y=year:s.cli(f,year=y,diagnostic="unsupported TeX Live release"))
    for value in ("0","-1","01","+1","1.0","1e9"," 1","1 ","١","",
                  str(guard.MAX_SELECTED_BYTES+1),"9"*20):
        run(f"DV-09: reject byte estimate {value!r}",
            lambda f,v=value:s.cli(f,selected=v,diagnostic="selected bytes"))
    for option in ("--year","--profile","--selected-bytes"):
        run("DV-09: missing argument "+option,
            lambda f,o=option:s.cli(f,omit=(o,),diagnostic="required"))
        run("DV-09: duplicate argument "+option,
            lambda f,o=option:s.cli(f,extra=(o+"=1",),diagnostic="duplicate argument"))
    for flags in (("--root=/tmp",),("--dest=/tmp",),("--no-diskcheck",),("--install",),
                  ("--reserve-mib=0",),("--fake-capacity=99999999999",),("--test-mode",),
                  ("--selected=1",)):
        run("DV-09: reject alternate or abbreviated option "+flags[0],
            lambda f,a=flags:s.cli(f,extra=a,diagnostic="unrecognized"))
    for variable in guard.NO_DISKCHECK_VARIABLES:
        for value in ("", "0", "1"):
            run(f"DV-09: reject bypass environment {variable}={value!r}",
                lambda f,n=variable,v=value:s.cli(f,env_extra={n:v},
                                                    diagnostic="disk-check bypass variable prohibited"))
    run("DV-09: production CLI refuses non-root qualification user",
        lambda f:s.cli(f,diagnostic="requires effective UID 0"))
    run("DV-10: repeat positive fixture; no persistent writes", valid)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--validator", required=True, type=Path)
    parser.add_argument("--renderer", required=True, type=Path)
    parser.add_argument("--template", required=True, type=Path)
    args = parser.parse_args()
    require(UID != 0, "run fixture qualification without root")
    validator,renderer,template = (p.resolve(strict=True) for p in
                                    (args.validator,args.renderer,args.template))
    require(sha(renderer)==RENDERER_SHA, "unqualified renderer")
    require(sha(template)==TEMPLATE_SHA, "unqualified template")
    guard = load_guard(validator)
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i05b-",dir="/tmp") as temporary:
        root = Path(temporary)
        private = directory(root/"rendered")
        profile = private/"profile"
        rendered = subprocess.run([sys.executable,"-I",str(renderer),"--year","2026",
                                   "--template",str(template),"--output",str(profile)],
                                  capture_output=True,text=True,timeout=15)
        require(rendered.returncode==0,rendered.stdout+rendered.stderr)
        require(sha(profile)==PROFILE_SHA,"profile differs from the qualified rendered profile")
        suite = Suite(guard,validator,root,profile.read_bytes())
        qualify(suite)
        require(sha(template)==TEMPLATE_SHA,"reference template changed")
        require(sha(renderer)==RENDERER_SHA,"reference renderer changed")
        require(sha(profile)==PROFILE_SHA,"rendered reference changed")
        print(f"1..{suite.count}")
        print(f"# {suite.count}/{suite.count} passed; private fixtures only; no installation")
        count = suite.count
    require(not Path(temporary).exists(),"qualification directory remains")
    print(f"PASS: RI-I05b destination safeguards qualification; {count} assertions; "
          "private qualification directory removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
