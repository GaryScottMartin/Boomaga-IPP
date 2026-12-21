#!/usr/bin/python3
"""Offline source and launcher controls; no Docker daemon or OpenShell gateway."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

IMAGE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("candidate", IMAGE/"production/build-production-image.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
p=m.production
m.configure("1.2.3","1.90.0")
count=0

def need(ok):
    if not ok:
        raise AssertionError("fixture expectation failed")

def case(label,fn,reject=False):
    global count
    try:
        fn()
    except (ValueError, KeyError, TypeError, OSError, UnicodeError):
        if not reject:
            raise
    else:
        if reject:
            raise AssertionError("unexpected acceptance: "+label)
    count+=1
    print(f"ok {count} - {label}",flush=True)

def raw(lines):
    return ("\n".join(lines)+"\n").encode()

tag="openshell/bipp-codex:qualified-20260906"
iid=m.ROLLBACK
lock=raw([tag,iid])
case("approved rollback lock exact identity",lambda:need(m.lock(lock)==(tag,iid)))
for value in (b"",lock[:-1],lock+b"\n",lock.replace(b"\n",b"\r\n"),lock.replace(b"qualified-20260906",b"latest"),
              lock.replace(b"qualified-20260906",b"candidate-abc"),lock.replace(b"sha256:",b"sha512:"),
              lock.replace(b"sha256:",b" sha256:"),lock+b"unexpected\n"):
    case("reject malformed image lock "+repr(value[:50]),lambda:m.lock(value),True)
case("release version exact",lambda:need(m.version("1.90.0")=="1.90.0"))
for value in ("latest","stable","1.90","1.90.0-beta","1.90.0 ","","1.90.0\n","1.90.0;false","../1.90.0"):
    case("reject version "+repr(value),lambda:m.version(value),True)
    case("container rejects version "+repr(value),lambda:p.versions(value,"1.90.0"),True)
suffix="abc12345"
parent="openshell/bipp-codex-snapshot:"+suffix
candidate="openshell/bipp-codex-candidate:"+suffix
layers=["sha256:"+"a"*64,"sha256:"+"b"*64]
case("metadata-only final image normalization",lambda:need(m.normalized_dockerfile(parent,suffix)==raw([
    "FROM "+parent,"USER sandbox","WORKDIR /sandbox","HEALTHCHECK NONE","ENTRYPOINT []","CMD []",
    "LABEL "+m.ROLE+"=candidate"])))
for parent_bad,suffix_bad in (("ubuntu:latest",suffix),(parent,"abc;false"),(parent,"another"),(parent,"../abc")):
    case("reject wrong normalization source "+repr((parent_bad,suffix_bad)),lambda:m.normalized_dockerfile(parent_bad,suffix_bad),True)
image={"Id":iid,"Os":"linux","Architecture":"amd64","RootFS":{"Layers":layers},
       "RepoTags":[candidate],"Config":{"User":"sandbox","WorkingDir":"/sandbox","Entrypoint":[],
       "Cmd":[],"Healthcheck":{"Test":["NONE"]},"Labels":{m.LABEL:suffix,m.ROLE:"candidate"},
       "Volumes":None,"OnBuild":None}}
def check(q):
    return m.candidate_image(q,iid,layers,candidate,suffix)
case("candidate exact image ancestry and inert runtime metadata",lambda:check(image))
for key,value in (("User","0:0"),("WorkingDir","/"),("Entrypoint",["/bin/sh"]),("Cmd",["sleep","infinity"]),
                  ("Healthcheck",{"Test":["CMD","true"]}),("Labels",{}),("Volumes",{"/tmp":{}}),
                  ("OnBuild",["RUN true"])):
    q=copy.deepcopy(image);q["Config"][key]=value
    case("reject candidate configuration "+key,lambda:check(q),True)
for key,value in (("Id","sha256:"+"1"*64),("Architecture","arm64"),("Os","windows"),("RepoTags",[candidate,tag]),
                  ("RootFS",{"Layers":layers+["sha256:"+"c"*64]}),("RootFS",{"Layers":layers[::-1]})):
    q=copy.deepcopy(image);q[key]=value
    case("reject candidate "+key,lambda:check(q),True)

v=m.v
diff=["A "+v.PREFIX,"A "+v.PREFIX+"/2026","A "+v.EVIDENCE,
      "A "+v.EVIDENCE+"/installation.log","A "+v.EVIDENCE+"/installation-status.json",
      "C /usr","C /usr/local","C /opt","C /opt/bipp-qualification","C /tmp"]
case("admit only intended installed tree and evidence",lambda:m.install_diff(raw(diff)))
for line in ("C /opt/bipp-texlive/install-texlive.sh","A /opt/bipp-qualification/extra",
             "A /root/.cache","A /sandbox/.cargo","C /etc/texmf","D /usr/local/texlive/2026/entry",
             "A /tmp/bootstrap","A /usr/local/bin/lualatex","M /usr/local/texlive"):
    case("reject unexpected installation diff "+line,lambda:m.install_diff(raw(diff+[line])),True)
for line in diff[:2]+diff[3:5]:
    case("reject absent required diff "+line,lambda:m.install_diff(raw([x for x in diff if x!=line])),True)
records={name:str(i)*64 for i,name in enumerate(p.FONT_DIRS)}
manifest=raw([digest+"  "+name for name,digest in records.items()])
case("exact ten-font inventory",lambda:need(p.font_records(manifest)==records))
for value in (manifest+b"0"*64+b"  other.otf\n",manifest+manifest.splitlines()[0]+b"\n",
              b"\n".join(manifest.splitlines()[1:])+b"\n",manifest.replace(b"  ",b" ",1),
              manifest.replace(b"  ",b"  ../",1),manifest.replace(b"0",b"G",1)):
    case("reject invalid font inventory",lambda:p.font_records(value),True)
for name in p.WRAPPERS:
    case("stable TeX wrapper "+name,lambda:need(p.wrapper(name).endswith(("/"+name+' "$@"\n').encode())))

installed={"packages":5339,"manifest_sha256":"1"*64,"log_sha256":"2"*64,
           "repository_observation":json.loads('{"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}\n')}
mount="1665 1655 0:319 / /tmp rw,nosuid,nodev,relatime - tmpfs tmpfs rw,size=2097152k,inode64"
first=[m.guard.MOUNT+mount,m.guard.POLICY,m.guard.PROBE,m.guard.LAUNCH,
       "Installation transcript SHA-256: "+installed["log_sha256"],
       "Verified host repository observation SHA-256: 7488cae7dc2173aee0018649604a2e20560ef4518b393feff9595ea5dc584339",
       "Verified persisted package identity: 5339 packages; SHA-256 "+installed["manifest_sha256"],
       "Supplemental scheme records: 9; structural SHA-256 "+"3"*64,"Recorded payload paths: 188361",
       "Persisted database SHA-256: "+"4"*64,"Persisted profile SHA-256: "+"5"*64,
       "PASS: independent structural verification","Installed inventory entries: 203088; metadata SHA-256 "+"6"*64,
       "PASS: installed Kpathsea resolution","PASS: installed LuaLaTeX and tlmgr versions",
       "PASS: bibliography, index and glossary processing","PASS: LuaLaTeX, fontspec, latexmk and PDF content",
       "PASS: functional workspace removed; installed inventory unchanged",v.VERIFY_PASS]
second=["Verified production font: "+digest+"  "+str(p.FONT_DIRS[name]/name) for name,digest in records.items()]
second += ["Verified Fontconfig Regular: "+str(p.FONT_ROOT/"EBGaramond_VariableFont_wght.ttf"),
           "Verified Fontconfig Italic: "+str(p.FONT_ROOT/"EBGaramond_Italic_VariableFont_wght.ttf")]
second += ["Verified tool version: "+x for x in ("codex-cli 1.2.3","rustc 1.90.0 (abc)","cargo 1.90.0 (abc)","rustfmt 1.8.0","clippy 0.1.90")]
second += ["Verified native dependency: "+x for x in ("glib-2.0 2.80","cairo 1.18","poppler-glib 24.1","libqpdf 11.0")]
second += ["Verified libclang directory: /usr/lib/llvm-18/lib","Verified public TeX command execution",m.FINAL]
def report(a=first,b=second):
    return m.verify_report(raw(a)+m.SEP+raw(b),installed,records,"1.2.3","1.90.0")
case("complete guarded production report",lambda:need(report()["font_count"]==10))
for line in first:
    case("reject missing independent/runtime record "+line[:59],lambda:report([x for x in first if x!=line]),True)
for line in second:
    case("reject missing tool or font record "+line[:59],lambda:report(first,[x for x in second if x!=line]),True)
case("reject noexec mount",lambda:report([x.replace("rw,nosuid","rw,noexec,nosuid") for x in first]),True)
case("reject duplicated guard",lambda:report(first[:4]+first),True)
case("reject wrong version",lambda:report(first,[x.replace("cargo 1.90.0","cargo 1.90.1") for x in second]),True)
case("reject duplicate font",lambda:report(first,second[:1]+second),True)
case("reject trailing success output",lambda:report(first,second+["extra"]),True)
case("reject extra readback boundary",lambda:m.verify_report(raw(first)+m.SEP+m.SEP+raw(second),installed,records,"1.2.3","1.90.0"),True)

# Launcher process fixtures: only controlled substitutes run, never installed
# Docker, OpenShell or a shell command in a real sandbox.
MOCK='''#!/usr/bin/python3
import json, os, sys
from pathlib import Path
args=sys.argv[1:]
name=Path(sys.argv[0]).name
with open(os.environ["MOCK_LOG"],"a") as f:
    f.write(json.dumps([name,*args])+"\\n")
if name=="docker":
    print(os.environ["MOCK_ID"])
elif args==["--version"]:
    print(os.environ.get("MOCK_CLI","openshell 0.1.11"))
elif args[:2]==["sandbox","get"]:
    if os.environ["MOCK_EXISTS"]=="no":
        print("sandbox not found",file=sys.stderr);sys.exit(1)
    if os.environ["MOCK_EXISTS"]=="error":
        print("gateway unavailable",file=sys.stderr);sys.exit(1)
elif args[:2]==["sandbox","exec"] and any("refusing automatic deletion" in x for x in args):
    if os.environ.get("MOCK_UNSAFE")=="yes":sys.exit(20)
sys.exit(0)
'''
def launcher(args=(),exists="no",imageid=iid,lockbytes=lock,unsafe="no",verify=False,cli="openshell 0.1.11"):
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        root=home/"codex";root.mkdir()
        script=root/"create-bipp-sandbox.sh"
        script.write_bytes((IMAGE.parent/script.name).read_bytes())
        img=root/"image";(img/"production").mkdir(parents=True)
        (img/"Dockerfile").touch();(img/"bipp-project-policy.yaml").touch()
        if lockbytes is not None:(img/"production/approved-image.lock").write_bytes(lockbytes)
        bindir=home/"Applications/nvidia-openshell/gateway/v0.1.11/bin";bindir.mkdir(parents=True)
        for name in ("openshell","docker"):
            path=bindir/name;path.write_text(MOCK);path.chmod(0o755)
        log=home/"calls"
        env={"HOME":tmp,"PATH":str(bindir)+":/usr/bin:/bin","LC_ALL":"C","MOCK_LOG":str(log),
             "MOCK_EXISTS":exists,"MOCK_ID":imageid,"MOCK_UNSAFE":unsafe,"MOCK_CLI":cli}
        if verify:env["BIPP_VERIFY"]="1"
        result=subprocess.run(["/usr/bin/bash",str(script),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
        calls=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        return result.returncode,calls

def check_launch(expected,create=False,delete=False,**kw):
    code,calls=launcher(**kw)
    need((code==0)==expected)
    create_calls=[x for x in calls if x[:3]==["openshell","sandbox","create"]]
    deletes=[x for x in calls if x[:3]==["openshell","sandbox","delete"]]
    need(len(create_calls)==int(create) and len(deletes)==int(delete))
    docker=[x for x in calls if x[0]=="docker"]
    need(all(x==["docker","--host","unix:///var/run/docker.sock","image","inspect",tag,"--format","{{.Id}}"] for x in docker))
    if create:
        need(create_calls[0][create_calls[0].index("--from")+1]==tag and
             calls.index(docker[0])<calls.index(create_calls[0])<max(i for i,x in enumerate(calls) if x[0]=="docker"))
    if delete:
        need(calls.index(docker[0])<calls.index(deletes[0])<calls.index(create_calls[0]))

case("absent sandbox uses only approved image",lambda:check_launch(True,create=True))
case("existing sandbox resumes without build or deletion",lambda:check_launch(True,exists="yes",lockbytes=None))
case("explicit safe fresh recreation",lambda:check_launch(True,create=True,delete=True,args=["--fresh"],exists="yes"))
case("unsafe fresh recreation refused",lambda:check_launch(False,args=["--fresh"],exists="yes",unsafe="yes"))
case("mismatched tag refuses deletion",lambda:check_launch(False,args=["--fresh"],exists="yes",imageid="sha256:"+"0"*64))
case("forced fresh still requires exact approved image",lambda:check_launch(False,args=["--force-fresh"],exists="yes",imageid="sha256:"+"0"*64))
case("absent lock refuses creation",lambda:check_launch(False,lockbytes=None))
case("malformed lock refuses creation",lambda:check_launch(False,lockbytes=lock[:-1]))
case("gateway lookup error not treated as absence",lambda:check_launch(False,exists="error"))
case("reserved verification sandbox is not automatically removed",lambda:check_launch(False,exists="yes",verify=True))
case("verification creates accepted image only and retains it",lambda:check_launch(True,create=True,verify=True))
case("verification plus fresh rejected",lambda:check_launch(False,args=["--fresh"],verify=True))
case("wrong standalone CLI rejected",lambda:check_launch(False,cli="openshell 0.0.116"))
# RI-I08a-r2: only the complete observed init pair, with exact op/path
# combinations and affirmative init configuration, may be admitted.
pair=["C /usr/sbin","A /usr/sbin/docker-init"]
case("I08a-r2: observed init pair accepted for init-enabled installation",
     lambda:need(m.install_diff(raw(diff+pair),init_enabled=True)==frozenset(pair)))
case("I08a-r2: init pair order is immaterial",
     lambda:need(m.install_diff(raw(pair[::-1]+diff),init_enabled=True)==frozenset(pair)))
case("I08a-r2: absence of init pair accepted even if init enabled",
     lambda:need(m.install_diff(raw(diff),init_enabled=True)==frozenset()))
case("I08a-r2: init pair rejected without affirmative init configuration",
     lambda:m.install_diff(raw(diff+pair),init_enabled=False),True)
case("I08a-r2: init pair rejected by default",
     lambda:m.install_diff(raw(diff+pair)),True)
for invalid in (None,1,"true"):
    case("I08a-r2: reject nonboolean init observation "+repr(invalid),
         lambda:m.install_diff(raw(diff+pair),init_enabled=invalid),True)
for line in pair:
    case("I08a-r2: reject incomplete init pair "+line,
         lambda:m.install_diff(raw(diff+[line]),init_enabled=True),True)
for wrong in ("A /usr/sbin","D /usr/sbin","C /usr/sbin/docker-init",
              "D /usr/sbin/docker-init","A /usr/sbin/docker-init.bak",
              "A /usr/sbin/docker-init/child","C /usr/sbin/other",
              "A /usr/sbin/other","D /usr/sbin/other","C /usr/bin/docker-init",
              "C /etc/hosts","A /tmp/bootstrap"):
    case("I08a-r2: reject additional or wrong record "+wrong,
         lambda:m.install_diff(raw(diff+pair+[wrong]),init_enabled=True),True)
for line in pair+["A "+v.PREFIX,"A "+v.EVIDENCE+"/installation.log"]:
    case("I08a-r2: reject duplicate path "+line,
         lambda:m.install_diff(raw(diff+pair+[line]),init_enabled=True),True)
case("I08a-r2: neither init record substitutes for required installed-tree evidence",
     lambda:m.install_diff(raw(diff[1:]+pair),init_enabled=True),True)
case("I08a-r2: neither init record permits a payload deletion",
     lambda:m.install_diff(raw(diff+pair+["D "+v.PREFIX+"/2026/file"]),init_enabled=True),True)
print(f"1..{count}")
print(f"# {count}/{count} passed; offline production source and launcher controls")
