#!/usr/bin/env python3
"""Synthetic verifier unit tests only; never substitute for actual Docker evidence."""
import copy
import importlib.util
import json
import pathlib
import tempfile

spec = importlib.util.spec_from_file_location(
    "verify", pathlib.Path(__file__).with_name("verify-texlive-RI-I06c.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
iid = "sha256:" + "a" * 64
name = "bipp-ri-i06c-test"
run = "test"
cfg = {"User": "0:0", "WorkingDir": "/", "Entrypoint": ["/usr/bin/env"], "Cmd": v.CMD,
       "Labels": {v.LABEL: run}, "Volumes": None}
host = {"Privileged": False, "ReadonlyRootfs": False, "CapDrop": ["ALL"],
        "SecurityOpt": ["no-new-privileges:true"], "NetworkMode": name, "IpcMode": "private",
        "CgroupnsMode": "private", "Runtime": "runc", "Init": True, "RestartPolicy": {"Name": "no"}}
record = {"Image": iid, "Name": "/" + name, "Id": "b" * 64, "Config": cfg,
          "HostConfig": host, "State": {"Status": "created", "Running": False},
          "NetworkSettings": {"Networks": {name: {}}, "Ports": {}}, "Mounts": []}
markers = [
    "PASS: effective root; zero capabilities; no-new-privileges; seccomp filtering",
    "PASS: initial container prefix, bootstrap workspaces and GnuPG agents absent",
    *["Verified runtime input: " + p for p in v.INPUTS],
    "Authorized signer: C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70",
    "a" * 128 + "  install-tl-unx.tar.gz",
    "Installer tree: /tmp/bipp-texlive-bootstrap.12345678/extracted/install-tl-20261218",
    *[f"Applying controlled patch {i}/5: {p}" for i,p in enumerate(v.PATCHES,1)],
    *["Source integrity checkpoint: " + p for p in v.CHECKPOINTS],
    *[p + " syntax OK" for p in ("install-tl", "tlpkg/TeXLive/TLCrypto.pm", "tlpkg/TeXLive/TLConfig.pm",
                                "tlpkg/TeXLive/TLPDB.pm", "tlpkg/TeXLive/TLUtils.pm")],
    "Verified rendered profile and provisioned destination validator",
    "BIPP release policy: authenticated repository release 2026",
    "BIPP package preflight: validated 5338 packages; 5338 main, 0 source, 0 doc containers",
    "BIPP installation gate: selected installed bytes 5000000000",
    "Selected installed-size estimate: 5000000000 bytes",
    "Minimum additional reserve: 1024 MiB",
    "Required capacity (rounded plus reserve): " + str(((5000000000+1048575)//1048576+1024)*1048576) + " bytes",
    "Available capacity: 100000000000 bytes",
    "PASS: fresh destination /usr/local/texlive/2026; read-only observation; no installation authorized or attempted",
    "BIPP installation gate: approved profile and destination validated",
    "Not doing installation due to --no-installation, terminating here.",
    "PASS: authenticated installation preflight completed for release 2026; no installation authorized or attempted",
    "Bootstrap exit status: 0",
    "PASS: final container prefix, bootstrap workspaces and GnuPG agents absent",
    "PASS: RI-I06c in-container observation and postconditions"]
count = 0
def test(label, operation, reject=False):
    global count
    failed = False
    try:
        operation()
    except ValueError:
        failed = True
    if failed != reject:
        raise RuntimeError("Unexpected verifier outcome: " + label)
    count += 1
    print(f"ok {count} - {label}")

with tempfile.TemporaryDirectory() as tmp:
    p = pathlib.Path(tmp) / "evidence"
    def inspect(d, phase="created"):
        p.write_text(json.dumps([d]))
        v.container(p, iid, name, run, name, phase)
    test("restricted created container", lambda: inspect(record))
    for key, value in {"Privileged":True,"CapAdd":["SYS_ADMIN"],"CapDrop":[],
                       "SecurityOpt":["seccomp=unconfined"],"Binds":["/run:/host"],
                       "PidMode":"host", "NetworkMode":"host","IpcMode":"host",
                       "PortBindings":{"80/tcp":[{}]}, "Devices":[{}]}.items():
        r = copy.deepcopy(record)
        r["HostConfig"][key] = value
        test("reject " + key, lambda: inspect(r), True)
    r = copy.deepcopy(record)
    r["State"] = {"Status":"exited","Running":False,"ExitCode":0,"OOMKilled":False,"Error":""}
    test("successful exit", lambda: inspect(r, "exited"))
    r["State"]["ExitCode"] = 1
    test("reject nonzero exit", lambda: inspect(r, "exited"), True)
    def log(lines):
        p.write_text("\n".join(lines)+"\n")
        v.runtime(p)
    test("complete synthetic observation", lambda: log(markers))
    for fragment in ("Verified rendered", "authenticated repository release", "Source integrity checkpoint: patch-3",
                     "Not doing installation", "Available capacity", "final container prefix",
                     "Authorized signer", "Bootstrap exit status"):
        test("reject absent " + fragment, lambda: log([x for x in markers if fragment not in x]), True)
    for old,new in (("100000000000","1"), ("5338 main","5337 main"),
                    ("release 2026","release 2025")):
        test("reject changed " + old, lambda: log([x.replace(old,new) for x in markers]), True)
    def diff(line):
        p.write_text(line+"\n")
        v.changes(p)
    test("temporary diff permissible", lambda: diff("C /tmp"))
    test("reject destination diff", lambda: diff("A /usr/local/texlive/2026"), True)
    test("reject input diff", lambda: diff("C /opt/bipp-texlive/install-texlive.sh"), True)
print(f"1..{count}")
print(f"PASS: {count} synthetic verifier tests; not Docker or live qualification")
