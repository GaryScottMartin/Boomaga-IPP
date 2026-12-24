#!/usr/bin/python3
"""Pre-install probe; run only inside the isolated fresh-foundation readback container."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile

Q=Path("/opt/bipp-qualification")
T=Path("/opt/bipp-texlive")
STATIC="9384e15a1b05d1c4db4ce67addc1c4cc11681c7ace8c1b0d7956f5052404bfed"
OBS="repository-observation.json"
HELPERS={
    "observe-texlive-RI-I07d.py":"61c70d118e69e7ff7a5f706f0f75bad5646bdf1335b7d66d699f5226b069c609",
    "runtime-execution-policy.py":"63bd4af13cf56f05a6c326285173ae0ad2bf84382e8b0e75d224c807bfb12688",
    "verify-production-image.py":"cfa6b68e65b29bbeeb1c3090bce04b3a8884893adbb689ef73c12b261d9421ec",
    "verify-texlive-installation.py":"7180283405cc0fd59a3ac1f518d3952b75ff443509371c459102fdba510cdd1d"}
FONT_SHA="2128b62cd54e83b86226b228b1d5ec9af595cd232551ead9ab6ecf14008fa48d"

def need(ok,message):
    if not ok: raise ValueError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def read(path,mode,pin):
    for p in (*reversed(path.parents),path):
        st=p.lstat()
        need(st.st_uid==st.st_gid==0 and (stat.S_ISREG(st.st_mode) if p==path else stat.S_ISDIR(st.st_mode))
             and not st.st_mode & 0o7022,"untrusted input: "+str(p))
    need(stat.S_IMODE(path.lstat().st_mode)==mode,"wrong mode: "+str(path))
    raw=path.read_bytes()
    need(sha(raw)==pin,"wrong digest: "+str(path))
    return raw

def parse_controls(raw,observation_pin):
    tail=(observation_pin+"  "+OBS+"\n").encode()
    need(raw.endswith(tail) and sha(raw[:-len(tail)])==STATIC,"incorrect static control prefix")
    records={}
    for line in raw.decode("ascii").splitlines():
        m=re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9._/-]+)",line)
        need(m and all(x not in ("",".","..") for x in m[2].split("/")) and m[2] not in records,"bad control record")
        records[m[2]]=m[1]
    need(len(records)==22 and records[OBS]==observation_pin,"wrong control inventory")
    return records

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
    need(len(sys.argv)==7 and sys.argv[0]=="-c" and all(re.fullmatch(r"[a-f0-9]{64}",x) for x in sys.argv[1:5]) and all(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",x) for x in sys.argv[5:]),"unexpected probe argv")
    need(os.getresuid()==os.getresgid()==(65534,)*3 and not os.path.lexists("/usr/local/texlive"),"unexpected user or installed prefix")
    raw=read(Q/"CONTROLLED.sha256",0o644,sys.argv[1])
    pins=parse_controls(raw,sys.argv[2])
    for name,pin in pins.items():
        read(T/name,0o755 if name=="install-texlive.sh" else 0o644,pin)
    for name,pin in HELPERS.items(): read(Q/name,0o644,pin)
    need((Q/"verify-texlive-installation.py").read_bytes()==(T/"verify-texlive-installation.py").read_bytes(),"duplicate verifier differs")
    print("Runtime control manifest SHA-256: "+sys.argv[1],flush=True)
    print("Repository observation SHA-256: "+sys.argv[2],flush=True)
    print("PASS: 22 controlled files and exact qualification helpers",flush=True)
    production=module(Q/"verify-production-image.py","probe_production")
    fonts=production.font_records(read(Q/"spec-fonts.sha256",0o644,FONT_SHA))
    for name,pin in fonts.items():
        if name.endswith(".ttf"): read(production.FONT_ROOT/name,0o644,pin)
    for directory in (production.FONT_ROOT.parent, production.FONT_ROOT):
        st=directory.lstat()
        need(stat.S_ISDIR(st.st_mode) and (st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))==(0,0,0o755),
             "unexpected font directory metadata")
    licenses={"OFL.txt":sys.argv[3],"README.upstream.txt":sys.argv[4]}
    need(set(os.listdir(production.FONT_ROOT.parent))=={"e"}
         and set(os.listdir(production.FONT_ROOT))==set(n for n in fonts if n.endswith(".ttf"))|set(licenses),
         "unexpected font tree inventory")
    for name,pin in licenses.items():read(production.FONT_ROOT/name,0o644,pin)
    need(sum(n.endswith(".ttf") for n in fonts)==2 and len(production.WRAPPERS)==13,"unexpected font or wrapper inventory")
    for name in production.WRAPPERS:
        expected=production.wrapper(name)
        read(Path("/usr/local/bin")/name,0o755,sha(expected))
    print("PASS: inherited font manifest, exact root-owned font tree and thirteen public TeX wrappers",flush=True)
    guard=module(Q/"runtime-execution-policy.py","probe_guard")
    status=dict(x.split(":",1) for x in Path("/proc/self/status").read_text().splitlines() if ":" in x)
    guard.validate_isolation(os.getresuid(),os.getresgid(),[n for _,n in socket.if_nameindex()],status,os.statvfs("/").f_flag)
    s=Path("/tmp").lstat();fs=os.statvfs("/tmp")
    guard.validate_mount(guard.mount_line(Path("/proc/self/mountinfo").read_text()),fs.f_flag,
                         fs.f_blocks*fs.f_frsize,stat.S_IMODE(s.st_mode),(s.st_uid,s.st_gid))
    guard.run_probe()
    print("PASS: effective isolated temporary execution policy",flush=True)
    with tempfile.TemporaryDirectory(prefix="bipp-pre-install.",dir="/tmp") as name:
        env={"PATH":"/usr/local/bin:/usr/bin:/bin","LC_ALL":"C","HOME":name,"CARGO_HOME":name+"/cargo","XDG_CACHE_HOME":name+"/cache","TMPDIR":name}
        for tool,pattern in (("codex",r"codex-cli "+re.escape(sys.argv[5])),("rustc",r"rustc "+re.escape(sys.argv[6])+r"(?: .+)?"),("cargo",r"cargo "+re.escape(sys.argv[6])+r"(?: .+)?")):
            version=production.command(["/usr/local/bin/"+tool,"--version"],env,Path(name))
            need(re.fullmatch(pattern,version),"wrong development tool version: "+tool)
    need(not os.path.lexists(name) and not os.path.lexists("/usr/local/texlive"),"probe workspace or installed prefix remains")
    print(f"PASS: Codex {sys.argv[5]}; Rust and Cargo {sys.argv[6]}",flush=True)
    print("PASS: RI-DD-56 independent offline pre-install readback; no installer invoked",flush=True)

if __name__=="__main__":
    try: main()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        print("ERROR: RI-DD-56 probe: "+repr(exc),flush=True);sys.exit(1)
