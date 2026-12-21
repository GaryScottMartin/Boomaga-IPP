#!/usr/bin/python3
"""Source-only bridge tests; no Docker, production checkpoint, or live requests."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace

IMAGE = Path(__file__).resolve().parents[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
m = load("build", IMAGE/"production/build-production-image.py")
checkpoint = load("checkpoint", IMAGE/"production/repository-checkpoint.py")
p = checkpoint.p
repo = m.v.REPOSITORY
auth = p.authorization((IMAGE/"repository-authorization.json").read_bytes())
identity = p.INITIAL
obs = p.check_observation(auth, repo,
    {"identity":identity, "expiration":0, "checksum_sha256":"1"*64, "signature_sha256":"2"*64},
    identity, identity["signature_epoch"]+120)
raw = p.canonical(obs)
n = 0
def test(label, fn, error=None):
    global n
    try:
        fn()
    except (ValueError, OSError) as exc:
        assert error is not None and error in str(exc), (label, repr(exc), error)
    else:
        assert error is None, label
    n += 1
    print(f"ok {n} - {label}", flush=True)

def bridge(mode):
    with tempfile.TemporaryDirectory(prefix=".bipp-bridge-", dir=Path.home()) as td:
        root = Path(td); root.chmod(0o700)
        run = root/"run"; run.mkdir(mode=0o700)
        context = root/"context"; context.mkdir(mode=0o700)
        controlled=context/"controlled"; controlled.mkdir(mode=0o700)
        manifest=context/"CONTROLLED.sha256"
        original=b"0000000000000000000000000000000000000000000000000000000000000000  static\n"
        manifest.write_bytes(original)
        dest=controlled/"repository-observation.json"
        target=root/"fixture-checkpoint"
        calls=[]
        def observe(directory, capture, repository):
            calls.append((directory,repository))
            assert directory == target and repository == repo
            assert capture.parent == run and capture.stat().st_mode & 0o7777 == 0o700
            assert not list(capture.iterdir())
            (capture/"texlive.tlpdb.sha512").write_bytes(b"fixture signed metadata")
            if mode == "failure":
                raise ValueError("authentication fixture failed")
            if mode != "missing":
                (capture/"repository-observation.json").write_bytes(b"{}\n" if mode=="changed" else raw)
            return obs
        stub=SimpleNamespace(observe=observe,p=p)
        if mode=="preexisting":
            dest.write_bytes(b"old\n")
        elif mode=="manifest-record":
            manifest.write_bytes(original+hashlib.sha256(raw).hexdigest().encode()+b"  repository-observation.json\n")
        try:
            actual=m.provision_observation(run,context,target,stub)
        except (ValueError,OSError):
            if mode in ("preexisting","manifest-record"):
                assert not calls
                assert not list(run.iterdir())
            else:
                assert calls == [(target,repo)]
                assert (run/"repository-texlive.tlpdb.sha512").read_bytes()==b"fixture signed metadata"
                assert not dest.exists() and manifest.read_bytes()==original
                assert not any(x.is_dir() for x in run.iterdir())
            raise
        assert mode=="success" and actual==obs and calls==[(target,repo)]
        assert dest.read_bytes()==raw
        assert m.v.manifest(manifest)=={"static":"0"*64,"repository-observation.json":hashlib.sha256(raw).hexdigest()}
        assert (run/"repository-repository-observation.json").read_bytes()==raw
        assert (run/"repository-texlive.tlpdb.sha512").read_bytes()==b"fixture signed metadata"
        assert not any(x.is_dir() for x in run.iterdir())

test("host observation provisioned byte-exact into dynamic manifest and sealed evidence",lambda:bridge("success"))
test("failed authentication preserves partial capture without runnable observation",lambda:bridge("failure"),"authentication fixture failed")
test("noncanonical or different checkpoint return rejected before provisioning",lambda:bridge("changed"),"unexpected host observation bytes")
test("missing returned observation rejected before provisioning",lambda:bridge("missing"),"repository-observation.json")
test("preexisting observation is never overwritten",lambda:bridge("preexisting"),"repository observation already provisioned")
test("preexisting manifest observation is never overwritten",lambda:bridge("manifest-record"),"repository observation already in control manifest")

# Each exact qualified helper must be present in the static manifest, the
# dynamic observation must not be committed, and bootstrap pins must match.
static=m.v.manifest(IMAGE/"production/CONTROLLED.sha256")
def controlled():
    assert set(static)==set(m.v.CONTROLS)
    assert "repository-observation.json" not in static
    script=(IMAGE/"install-texlive.sh").read_text()
    assert static["install-texlive.sh"]==hashlib.sha256(script.encode()).hexdigest()
    for name in (*m.v.POLICY_INPUTS,"patches/texlive-enforce-repository-policy.patch"):
        assert hashlib.sha256((IMAGE/name).read_bytes()).hexdigest()==static[name] and static[name] in script
    assert static["verify-texlive-installation.py"]==m.VERIFIER_SHA
test("static helper and seventh-patch pins, dynamic observation excluded",controlled)
def no_checkpoint():
    with tempfile.TemporaryDirectory(prefix=".bipp-checkpoint-test-",dir=Path.home()) as td:
        directory=Path(td);directory.chmod(0o700)
        with p.CheckpointStore(directory) as store:
            store.load()
test("missing persistent floor is not implicitly initialized",no_checkpoint,"repository-2026.json")

# Real signed historical replay (only if expressly passed by source runner).
ap=argparse.ArgumentParser(allow_abbrev=False)
ap.add_argument("--historical-evidence",type=Path)
ap.add_argument("--baseline-repo",type=Path)
ap.add_argument("--capture",type=Path)
args=ap.parse_args()
if args.historical_evidence:
    def initial_replay():
        with tempfile.TemporaryDirectory(prefix=".bipp-initial-replay-",dir=Path.home()) as td:
            directory=Path(td);directory.chmod(0o700)
            actual=checkpoint.initialize(directory,args.historical_evidence)
            assert actual==identity
            with p.CheckpointStore(directory) as store:
                assert store.load()==identity
            original=(directory/p.CheckpointStore.state).read_bytes()
            try:
                checkpoint.initialize(directory,args.historical_evidence)
            except FileExistsError:
                assert (directory/p.CheckpointStore.state).read_bytes()==original
            else:
                raise AssertionError("historical initializer replaced checkpoint")
    test("actual historical signature authenticates exact initial floor; private fixture cannot reinitialize",initial_replay)
if args.baseline_repo or args.capture:
    assert args.baseline_repo and args.capture
    def export_fixture():
        import subprocess
        # Controlled substitute only for the not-yet-committed candidate blob:
        # actual original bytes are read from the exact accepted Git baseline.
        original=m.blob
        head=m.v.BOOTSTRAP_BASELINE
        def blob(commit, path):
            if commit==head:
                assert path.startswith(m.P)
                return (IMAGE/path[len(m.P):]).read_bytes()
            assert commit==m.ORIGINAL_BASELINE
            return subprocess.check_output(["git","-C",str(args.baseline_repo),"show",commit+":"+path])
        with tempfile.TemporaryDirectory(prefix="bipp-export-fixture-") as tmp:
            context=Path(tmp)/"context"
            m.blob=blob
            try:
                fonts=m.export_context(head,context,args.capture)
            finally:
                m.blob=original
            assert len(fonts)==10
            manifest=m.v.manifest(context/"CONTROLLED.sha256")
            assert set(manifest)==set(m.v.CONTROLS)
            actual={x.relative_to(context/"controlled").as_posix() for x in (context/"controlled").rglob("*") if x.is_file()}
            assert actual==set(manifest)
            for name,pin in manifest.items():
                assert hashlib.sha256((context/"controlled"/name).read_bytes()).hexdigest()==pin
    test("production context export replays exact committed ancestor and candidate overlay without Docker",export_fixture)
print(f"1..{n}")
print(f"PASS: {n} repository integration assertions; no Docker or production checkpoint")
