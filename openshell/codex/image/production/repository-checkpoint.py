#!/usr/bin/python3
"""Host-only RI-DD-58 checkpoint initialization and live observation bridge."""
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import stat
import types

HERE = Path(__file__).resolve().parent
IMAGE = HERE.parent
POLICY_SHA = "58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b"
AUTH_SHA = "cb865bdc8b0ef969c742bb533708133773c0625d17116e50a5cacd8f9fcdc0db"
INITIAL_MANIFEST_SHA = "4a4fd00b794cda6032559d8babd0bb1f711f7766f00772dcedd833e49fc13855"
FILES = ("texlive.tlpdb.sha512", "texlive.tlpdb.sha512.asc", "texlive.tlpdb.xz")
KEY = IMAGE / "keys/texlive.gpg"
SIGNERS = IMAGE / "keys/texlive-authorized-signers.conf"
def pinned(path, digest):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK),"rb") as stream:
        before=os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=64*1024**2:
            raise ValueError("untrusted source: "+str(path))
        raw=stream.read(before.st_size+1)
        after=os.fstat(stream.fileno())
        if not (os.path.samestat(before,after) and os.path.samestat(after,path.lstat())
                and (before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_size,after.st_mtime_ns,after.st_ctime_ns)
                and hashlib.sha256(raw).hexdigest()==digest):
            raise ValueError("source pin mismatch: "+str(path))
        return raw

def load_policy():
    pinned(IMAGE/"inspect-repository-metadata.py","9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393")
    path=IMAGE/"repository-policy.py"
    policy=types.ModuleType("host_repository_policy")
    policy.__file__=str(path)
    exec(compile(pinned(path,POLICY_SHA),str(path),"exec"),policy.__dict__)
    return policy
p = load_policy()

def initialize(directory, evidence):
    p.need(os.getuid() == os.geteuid() != 0, "ordinary host user required")
    raw = p.read_trusted(evidence / "EVIDENCE.sha256", p.MAX_SMALL, INITIAL_MANIFEST_SHA)
    pins = {}
    for line in raw.decode("ascii").splitlines():
        digest, name = line.split("  ", 1)
        p.need(p.SHA256.fullmatch(digest) and name not in pins, "invalid sealed manifest")
        pins[name] = digest
    # Verify the pinned historical metadata independently; do not apply current
    # freshness to the accepted initial floor, which is not a runnable observation.
    with tempfile.TemporaryDirectory(prefix="bipp-initial-repository-") as tmp:
        work = Path(tmp)
        for name in FILES:
            limit = p.MAX_XZ if name.endswith(".xz") else p.MAX_SMALL
            (work / name).write_bytes(p.read_trusted(evidence / name, limit, pins[name]))
        observation = p.authenticated_identity(work, KEY, SIGNERS)
        with p.CheckpointStore(directory) as store:
            store.initialize_from_accepted_evidence(observation["identity"])
    return observation["identity"]

def observe(directory, capture, repository):
    raise ValueError("production observation requires explicit reviewed checkpoint identity and guarded lease")

def identity_policy():
    path=HERE/"checkpoint-identity-policy.py"
    raw=pinned(path,"61a60e6aacb5a996ed1107c26995c5a0c6c558ab38290cd8d314c69258b2ca27")
    spec=importlib.util.spec_from_file_location("production_checkpoint_identity",path)
    module=importlib.util.module_from_spec(spec)
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module

def describe(directory):
    # This is a proposal for review, not authority for observation or writes.
    with identity_policy().Lease(p,directory) as lease:
        return p.canonical(lease.check())

if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=["initialize-accepted-floor", "describe-existing-floor"])
    parser.add_argument("--checkpoint-dir", required=True, type=Path)
    parser.add_argument("--initial-evidence-dir", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    p.need(os.getuid()==os.geteuid()!=0,"ordinary host user required")
    if args.operation=="describe-existing-floor":
        p.need(args.initial_evidence_dir is None,"unexpected initial evidence")
        import sys
        sys.stdout.buffer.write(describe(args.checkpoint_dir))
    else:
        p.need(args.initial_evidence_dir is not None,"initial evidence required")
        print(json.dumps(initialize(args.checkpoint_dir, args.initial_evidence_dir), sort_keys=True))
