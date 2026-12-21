#!/usr/bin/python3
"""Host-only RI-DD-58 checkpoint initialization and live observation bridge."""
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
IMAGE = HERE.parent
POLICY_SHA = "58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b"
AUTH_SHA = "cb865bdc8b0ef969c742bb533708133773c0625d17116e50a5cacd8f9fcdc0db"
INITIAL_MANIFEST_SHA = "4a4fd00b794cda6032559d8babd0bb1f711f7766f00772dcedd833e49fc13855"
FILES = ("texlive.tlpdb.sha512", "texlive.tlpdb.sha512.asc", "texlive.tlpdb.xz")
KEY = IMAGE / "keys/texlive.gpg"
SIGNERS = IMAGE / "keys/texlive-authorized-signers.conf"
def load_policy():
    inspector = IMAGE / "inspect-repository-metadata.py"
    if hashlib.sha256(inspector.read_bytes()).hexdigest() != "9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393":
        raise ValueError("repository metadata inspector pin mismatch")
    path = IMAGE / "repository-policy.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != POLICY_SHA:
        raise ValueError("repository policy pin mismatch")
    spec = importlib.util.spec_from_file_location("host_repository_policy", path)
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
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
    p.need(os.getuid() == os.geteuid() != 0, "ordinary host user required")
    auth = p.authorization(p.read_trusted(IMAGE / "repository-authorization.json", p.MAX_SMALL, AUTH_SHA))
    return p.observe_and_advance(p.CheckpointStore(directory), auth, repository, capture, KEY, SIGNERS)

if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=["initialize-accepted-floor"])
    parser.add_argument("--checkpoint-dir", required=True, type=Path)
    parser.add_argument("--initial-evidence-dir", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(initialize(args.checkpoint_dir, args.initial_evidence_dir), sort_keys=True))
