#!/usr/bin/python3
"""Offline qualification-control tests. No Docker or actual TeX installation."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent

def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

v = module("ri07d", "verify-texlive-RI-I07d.py")
o = module("ri07d_observer", "observe-texlive-RI-I07d.py")
count = 0

def case(label, fn, reject=False):
    global count
    try:
        fn()
    except (ValueError, RuntimeError, OSError, KeyError, TypeError):
        if not reject:
            raise
    else:
        if reject:
            raise AssertionError("unexpected acceptance: " + label)
    count += 1
    print(f"ok {count} - {label}", flush=True)

run="Abc123"
cid="a"*64
iid="sha256:"+"b"*64
net="bipp-ri-i07d-"+run
base_layer="sha256:"+"c"*64
new_layer="sha256:"+"d"*64
snap_layer="sha256:"+"e"*64

def image_fixture(role):
    layers=[base_layer,new_layer] + ([snap_layer] if role=="snapshot" else [])
    return {"Id":iid,"Os":"linux","Architecture":"amd64",
            "RootFS":{"Layers":layers},"Config":{"Volumes":None,"OnBuild":None,
            "User":v.UID if role=="snapshot" else "0:0","Entrypoint":[],"Cmd":[],
            "Labels":{v.LABEL:run,v.ROLE:role}}}

for role in ("qualification","snapshot"):
    d=image_fixture(role)
    parent=[base_layer] + ([new_layer] if role=="snapshot" else [])
    case("correct "+role+" image lineage",lambda: v.image(d,iid,run,role,parent))
    for key,val in (("Architecture","arm64"),("Id",v.BASE_ID)):
        q=deepcopy(d); q[key]=val
        case("reject image "+key,lambda: v.image(q,iid,run,role,parent),True)
    for key,val in (("Volumes",{"/usr/local/texlive":{}}),("OnBuild",["RUN false"]),
                    ("User","123:123"),("Entrypoint",["/bin/bash"])):
        q=deepcopy(d); q["Config"][key]=val
        case("reject "+role+" "+key,lambda: v.image(q,iid,run,role,parent),True)
    case("reject unrelated image ancestry",lambda: v.image(d,iid,run,role,[snap_layer]),True)

network={"Name":net,"Id":"f"*64,"Driver":"bridge","Scope":"local",
         "Labels":{v.LABEL:run},"Internal":False,"Ingress":False,"Containers":{}}
case("dedicated empty bridge",lambda:v.network(network,net,run))
for key,val in (("Driver","host"),("Internal",True),("Containers",{cid:{}}),("Labels",{})):
    q=deepcopy(network);q[key]=val
    case("reject bridge "+key,lambda:v.network(q,net,run),True)

def container_fixture(role):
    verify=role=="verification"; mode="none" if verify else net
    return {"Id":cid,"Image":iid,"Name":"/"+net+"-"+role,
            "Config":{"User":v.UID if verify else "0:0","WorkingDir":"/",
                      "Entrypoint":["/usr/bin/env"],"Cmd":v.VERIFY_CMD if verify else v.INSTALL_CMD,
                      "Labels":{v.LABEL:run,v.ROLE:role},"Env":["PATH=/usr/bin:/bin","LD_PRELOAD="],
                      "OpenStdin":False,"Tty":False},
            "HostConfig":{"Privileged":False,"ReadonlyRootfs":verify,"CapDrop":["ALL"],
                          "SecurityOpt":["no-new-privileges:true"],"NetworkMode":mode,
                          "IpcMode":"private","CgroupnsMode":"private","Runtime":"runc",
                          "Init":True,"RestartPolicy":{"Name":"no"},"LogConfig":{"Type":"json-file"},"Tmpfs":{"/tmp":v.TMPFS} if verify else {}},
            "State":{"Status":"created","Running":False},
            "NetworkSettings":{"Networks":{mode:{}},"Ports":{}},"Mounts":[]}

for role in ("installation","verification"):
    ref=container_fixture(role)
    validate=lambda obj,phase="created":v.container(obj,cid,iid,net+"-"+role,run,role,net,phase)
    case("restricted "+role+" invocation",lambda: validate(ref))
    for key,val in (("Privileged",True),("CapDrop",[]),("CapAdd",["SYS_ADMIN"]),
                    ("SecurityOpt",["seccomp=unconfined"]),("Binds",["/home:/host"]),
                    ("Devices",[{}]),("PidMode","host"),("IpcMode","host"),
                    ("CgroupnsMode","host"),("NetworkMode","host"),
                    ("ReadonlyRootfs",role=="installation"),("Tmpfs",{"/opt":v.TMPFS}),
                    ("PortBindings",{"80/tcp":[{}]}),("AutoRemove",True),
                    ("LogConfig",{"Type":"none"})):
        q=deepcopy(ref);q["HostConfig"][key]=val
        case("reject "+role+" "+key,lambda:validate(q),True)
    for key,val in (("Env",["LD_PRELOAD=/bad"]),("User","999:999"),("Cmd",["--not-qualified"]),
                    ("Entrypoint",["/bin/bash"]),("Labels",{}),("Healthcheck",{"Test":["CMD","true"]})):
        q=deepcopy(ref);q["Config"][key]=val
        case("reject "+role+" "+key,lambda:validate(q),True)
    q=deepcopy(ref);q["Mounts"]=[{"Type":"bind","Source":"/home","Destination":"/tmp"}]
    case("reject host data mount",lambda:validate(q),True)
    q=deepcopy(ref);q["State"]={"Status":"exited","Running":False,"ExitCode":0,"OOMKilled":False,"Error":""}
    case("successful "+role+" exit",lambda:validate(q,"exited"))
    for key,value in (("ExitCode",1),("OOMKilled",True),("Running",True),("ExitCode",True)):
        p=deepcopy(q);p["State"][key]=value
        case("reject unsuccessful "+role+" "+key,lambda:validate(p,"exited"),True)

entries=[("alpha","12"),("collection-probe","5")]
digest=hashlib.sha256("".join(a+"\t"+b+"\n" for a,b in entries).encode()).hexdigest()
pair=f"2 packages; SHA-256 {digest}"
gate="BIPP installation gate: approved profile and destination validated"
release="BIPP release policy: authenticated repository release 2026"
capacity=2*1048576
install_lines=[
    *["Verified runtime input: "+x for x in v.INPUTS],
    "Authorized signer: C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70",
    v.FROZEN_MARKER,
    v.FROZEN_SHA512+"  install-tl-unx.tar.gz",
    "Installer tree: /tmp/bipp-texlive-bootstrap.12345678/extracted/install-tl-20261220",
    "Source integrity checkpoint: pristine",
    "PASS: complete source inventory pristine; 84 files; 13 directories",
    *[x for i,p in enumerate(v.PATCHES,1) for x in
      (f"Applying controlled patch {i}/7: {p}",f"Source integrity checkpoint: patch-{i}",
       f"PASS: complete source inventory patch-{i}; 84 files; 13 directories")],
    *[x+" syntax OK" for x in ("install-tl","tlpkg/TeXLive/TLCrypto.pm","tlpkg/TeXLive/TLConfig.pm",
                              "tlpkg/TeXLive/TLPDB.pm","tlpkg/TeXLive/TLUtils.pm",
                              "tlpkg/TeXLive/TLPOBJ.pm","tlpkg/TeXLive/TLDownload.pm")],
    "Source integrity checkpoint: final",
    "PASS: complete source inventory final; 84 files; 13 directories",
    "Verified rendered profile and provisioned destination validator",
    "Source integrity checkpoint: runtime-ready",
    "PASS: complete source inventory runtime-ready; 88 files; 14 directories",
    'BIPP host repository observation: {"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}',
    "--- Controlled installer invocation: --install ---", release,
    'BIPP repository policy: authorized authenticated 2026 database; revision 81647; SHA-512 a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c; signature epoch 1797727783',
    "Installing TeX Live 2026 from: "+v.REPOSITORY+" (verified)",
    "BIPP package preflight: validated 2 packages; 2 main, 0 source, 0 doc containers",
    *["BIPP expected package: "+a+"\t"+b for a,b in entries],
    "BIPP installation completion: selected "+pair,
    f"BIPP installation gate: selected installed bytes {capacity}",
    f"Selected installed-size estimate: {capacity} bytes",
    "Minimum additional reserve: 1024 MiB",
    f"Required capacity (rounded plus reserve): {(1024+2)*1048576} bytes",
    "Available capacity: 40000000000 bytes",
    "PASS: fresh destination /usr/local/texlive/2026; read-only observation; no installation authorized or attempted",
    gate, "BIPP installation completion: reconciled "+pair, "BIPP installation completion: PASS",
    "Verified installation completion evidence: "+pair, v.INSTALL_PASS]
def raw(lines):return ("\n".join(lines)+"\n").encode()
def status(data):
    return {"schema":"bipp-texlive-installation-evidence-v1","bootstrap_baseline":v.BOOTSTRAP_BASELINE,
            "bootstrap_sha256":v.BOOTSTRAP_SHA,"mode":"--install","year":"2026","repository":v.REPOSITORY,
            "exit_status":0,"log_sha256":hashlib.sha256(data).hexdigest()}
def validate_install(lines):
    data=raw(lines);return v.validate_installation(data,status(data))
case("complete original authenticated installation evidence",lambda:validate_install(install_lines))
result=validate_install(install_lines)
for key,val in (("bootstrap_baseline",v.BASELINE),("bootstrap_sha256","0"*64),("exit_status",1),
                ("exit_status",False),("log_sha256","0"*64),("mode","--installation-preflight-only"),
                ("repository","http://example.invalid/tlnet"),("year","2025"),("extra",1)):
    data=raw(install_lines);d=status(data);d[key]=val
    case("reject status "+key,lambda:v.validate_installation(data,d),True)
for substring in ("Authorized signer:", "Applying controlled patch 6/", "Source integrity checkpoint: runtime-ready",
                  "Verified rendered", release, "BIPP package preflight:", "BIPP expected package: alpha",
                  "selected "+pair, "Available capacity:", gate, "reconciled "+pair,
                  "BIPP installation completion: PASS", "Verified installation completion evidence:",v.INSTALL_PASS):
    case("reject missing "+substring,lambda:validate_install([x for x in install_lines if substring not in x]),True)
for old,new in ((release,release.replace("2026","2027")),("2 main","1 main"),("0 doc","1 doc"),
                ("40000000000","1"),("alpha\t12","alpha\t13"),("selected "+pair,"selected 2 packages; SHA-256 "+"0"*64)):
    case("reject changed "+old,lambda:validate_install([x.replace(old,new) for x in install_lines]),True)
case("reject duplicate gate",lambda:validate_install(install_lines[:-1]+[gate,v.INSTALL_PASS]),True)
case("reject trailing output",lambda:validate_install(install_lines+["extra"]),True)
case("reject observational stop",lambda:validate_install(install_lines[:-1]+["Not doing installation due to --no-installation, terminating here.",v.INSTALL_PASS]),True)
q=install_lines.copy();i=q.index(gate);q[i],q[i+1]=q[i+1],q[i]
case("reject reconciliation before gate",lambda:validate_install(q),True)

observer_lines=["Uid:\t0 0 0 0","Gid:\t0 0 0 0"]+[k+": 0000000000000000" for k in
                ("CapInh","CapPrm","CapEff","CapBnd","CapAmb")]+[
                "NoNewPrivs: 1","Seccomp: 2","PASS: RI-I07d installation process restrictions",
                "PASS: RI-I07d fresh destination and bootstrap resources absent",
                "Controlled manifest SHA-256: "+"1"*64,"Launcher SHA-256: "+"2"*64,
                "Original bootstrap exit status: 0","Original installation log SHA-256: "+result["log_sha256"],
                "PASS: RI-I07d installed prefix directories readable and searchable by ordinary users",
                v.OBSERVER_PASS]
case("observer actual capture and process restrictions",lambda:v.validate_observer(raw(observer_lines),result,"1"*64,"2"*64))
case("reject observer capability",lambda:v.validate_observer(raw([s.replace("CapEff: 0000000000000000","CapEff: 1") for s in observer_lines]),result,"1"*64,"2"*64),True)
case("reject mismatching observer capture digest",lambda:v.validate_observer(raw(observer_lines),{**result,"log_sha256":"0"*64},"1"*64,"2"*64),True)

verification=["Installation transcript SHA-256: "+result["log_sha256"],
    "Verified host repository observation SHA-256: 7488cae7dc2173aee0018649604a2e20560ef4518b393feff9595ea5dc584339",
              "Verified persisted package identity: "+pair,
              "Supplemental scheme records: 0; structural SHA-256 "+"3"*64,
              "Recorded payload paths: 10","Persisted database SHA-256: "+"4"*64,
              "Persisted profile SHA-256: "+"5"*64,"PASS: independent structural verification",
              "Installed inventory entries: 100; metadata SHA-256 "+"6"*64,
              "PASS: installed Kpathsea resolution","PASS: installed LuaLaTeX and tlmgr versions",
              "PASS: bibliography, index and glossary processing","PASS: LuaLaTeX, fontspec, latexmk and PDF content",
              "PASS: functional workspace removed; installed inventory unchanged",v.VERIFY_PASS]
case("complete independent verification output",lambda:v.validate_verification(raw(verification),result))
for item in verification:
    case("reject missing verifier record "+item[:55],lambda:v.validate_verification(raw([s for s in verification if s!=item]),result),True)
case("reject trailing verifier output",lambda:v.validate_verification(raw(verification+["extra"]),result),True)
case("reject different installation selected identity",lambda:v.validate_verification(raw(verification),{**result,"packages":3}),True)
diff=["A "+v.PREFIX,"A "+v.PREFIX+"/2026","A "+v.EVIDENCE+"/installation.log","A "+v.EVIDENCE+"/installation-status.json","C /tmp"]
case("expected installation diff",lambda:v.changes(raw(diff),"installation"))
case("reject changed controlled input",lambda:v.changes(raw(diff+["C /opt/bipp-texlive/install-texlive.sh"]),"installation"),True)
case("reject unexpected qualification state",lambda:v.changes(raw(diff+["A /opt/bipp-qualification/extra"]),"installation"),True)
case("read-only verification diff",lambda:v.changes(b"","verification"))
case("reject verification write",lambda:v.changes(raw(["C "+v.PREFIX+"/2026/texmf.cnf"]),"verification"),True)

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    def capture_test():
        rc=o.capture([sys.executable,"-I","-B","-c",
                      "import os; os.write(1,b'out\\n');os.write(2,b'err\\n');raise SystemExit(7)"],root,{"PATH":"/usr/bin:/bin"})
        assert rc==7 and (root/"installation.log").read_bytes()==b"out\nerr\n"
        sha=o.publish_status(root,rc)
        d=json.loads((root/"installation-status.json").read_bytes())
        assert d["exit_status"]==7 and d["log_sha256"]==sha and sha==v.sha_file(root/"installation.log")
        assert (root/"installation.log").stat().st_mode&0o777==0o444
    case("capture real subprocess merged bytes and actual nonzero exit; status bound to original log",capture_test)
    case("refuse overwriting original log",lambda:o.capture([sys.executable,"-c","pass"],root,{}),True)
    case("refuse overwriting original status",lambda:o.publish_status(root,0),True)
    def timeout_test():
        instance=object.__new__(v.Run)
        instance.run=root
        instance.ids={"installation":cid}
        instance.names={"installation":net+"-installation"}
        instance.suffix=run
        instance.network=net
        instance.env={"PATH":"/usr/bin:/bin"}
        instance.docker=[sys.executable,"-I","-B","-c","import time; time.sleep(30)"]
        instance.own_container=lambda role:container_fixture(role)
        stopped=[]
        instance.stop=lambda role:stopped.append(role)
        instance.log=lambda msg:None
        try:
            instance.execute("installation",iid,0.1)
        except ValueError as exc:
            assert "exceeded time limit" in str(exc)
        else:
            raise AssertionError("time limit not enforced")
        assert stopped==["installation"]
    case("supervision timeout stops exact container role and terminates attached subprocess",timeout_test)
    case("TAP sequential plan",lambda:v.assert_tap(b"ok 1 - a\nok 2 - b\n1..2\n",2))
    case("reject assertion after plan",lambda:v.assert_tap(b"ok 1 - a\n1..1\nok 2 - b\n"),True)
    case("reject assertion failure",lambda:v.assert_tap(b"not ok 1 - a\n1..1\n"),True)
    case("reject duplicate JSON keys",lambda:v.load_json(b'{"x":1,"x":2}'),True)
# Additional renewed-qualification checks. A raw snapshot may inherit the
# exact original executable; a normalized child must have identical layers
# and no executable default. These are synthetic inspect records only.
raw_id="sha256:"+"7"*64
normal_id="sha256:"+"8"*64
raw_tag="openshell/bipp-texlive-ri-i07d-renewed-snapshot:"+run.lower()
normal_tag="openshell/bipp-texlive-ri-i07d-renewed-normalized:"+run.lower()
raw_image=image_fixture("snapshot")
raw_image["Id"]=raw_id
raw_image["RepoTags"]=[raw_tag]
raw_image["Config"].update({"Healthcheck":{"Test":["NONE"]},
                            "Entrypoint":["/usr/bin/env"],"Cmd":v.INSTALL_CMD})
parent=[base_layer,new_layer]
layers=parent+[snap_layer]
case("raw snapshot accepts exact inherited installation command",
     lambda:v.raw_snapshot(raw_image,raw_id,run,parent,raw_tag))
cleared=deepcopy(raw_image);cleared["Config"].update({"Entrypoint":[],"Cmd":[]})
case("raw snapshot accepts already-cleared command",
     lambda:v.raw_snapshot(cleared,raw_id,run,parent,raw_tag))
for key,value in (("User","0:0"),("Cmd",["unqualified"]),("Entrypoint",["/bin/bash"]),
                  ("Healthcheck",{"Test":["CMD","true"]}),("Labels",{})):
    q=deepcopy(raw_image);q["Config"][key]=value
    case("reject raw snapshot "+key,lambda:v.raw_snapshot(q,raw_id,run,parent,raw_tag),True)
q=deepcopy(raw_image);q["RootFS"]["Layers"].append("sha256:"+"9"*64)
case("reject raw snapshot extra layer",lambda:v.raw_snapshot(q,raw_id,run,parent,raw_tag),True)
q=deepcopy(raw_image);q["RepoTags"]=["wrong:tag"]
case("reject raw snapshot wrong tag",lambda:v.raw_snapshot(q,raw_id,run,parent,raw_tag),True)
normal=deepcopy(cleared)
normal["Id"]=normal_id
normal["RepoTags"]=[normal_tag]
normal["Config"]["Labels"][v.ROLE]="normalized"
case("metadata-only normalized image exact layer equality",
     lambda:v.normalized_image(normal,normal_id,raw_id,run,layers,normal_tag))
for value in (layers[:-1],layers+["sha256:"+"9"*64],parent+["sha256:"+"9"*64]):
    q=deepcopy(normal);q["RootFS"]["Layers"]=value
    case("reject changed normalized layer inventory",
         lambda:v.normalized_image(q,normal_id,raw_id,run,layers,normal_tag),True)
for key,value in (("Entrypoint",["/bin/bash"]),("Cmd",v.INSTALL_CMD),("User","0:0"),
                  ("Healthcheck",{"Test":["CMD","true"]}),("Labels",{})):
    q=deepcopy(normal);q["Config"][key]=value
    case("reject normalized "+key,lambda:v.normalized_image(q,normal_id,raw_id,run,layers,normal_tag),True)
case("metadata normalization distinct image ID required",
     lambda:v.normalized_image(normal,normal_id,normal_id,run,layers,normal_tag),True)
def metadata_recipe():
    df=v.normalization_dockerfile(raw_tag,run).decode()
    assert df.splitlines()==["FROM "+raw_tag,"USER 65534:65534","HEALTHCHECK NONE",
                             "ENTRYPOINT []","CMD []","LABEL "+v.ROLE+"=normalized"]
case("normalization Dockerfile exact metadata-only instructions",metadata_recipe)
case("reject unrelated normalization tag",lambda:v.normalization_dockerfile("unrelated:tag",run),True)
for substring in ("PASS: complete source inventory pristine;",
                  "PASS: complete source inventory runtime-ready;",
                  "tlpkg/TeXLive/TLPOBJ.pm syntax OK",
                  "tlpkg/TeXLive/TLDownload.pm syntax OK",
                  "--- Controlled installer invocation: --install ---",
                  "Installing TeX Live 2026 from:"):
    case("reject missing renewed evidence "+substring,
         lambda:validate_install([x for x in install_lines if substring not in x]),True)
case("reject wrong runtime-ready inventory counts",
     lambda:validate_install([x.replace("88 files; 14 directories","84 files; 13 directories") for x in install_lines]),True)
q=install_lines.copy();i=q.index("Source integrity checkpoint: patch-1");q[i],q[i+1]=q[i+1],q[i]
case("reject reordered source inventory marker",lambda:validate_install(q),True)
case("reject missing ordinary-user prefix readability observation",
     lambda:v.validate_observer(raw([x for x in observer_lines if "readable and searchable" not in x]),
                                result,"1"*64,"2"*64),True)
case("reject stale historical evidence identity",
     lambda:v.validate_installation(raw(install_lines),
                                   {**status(raw(install_lines)), "bootstrap_baseline":"9d40d066e061140616375c3a8a4b21ea9a17bc4e",
                                    "bootstrap_sha256":"61aaa43515f129702bbe6bded9f633a5e2ecce2d2e25aea0d025d58ad95d62a8"}),True)
# Synthetic historical guard: sealed historical records must agree with
# stopped resources. No Docker calls or historical data files here.
with tempfile.TemporaryDirectory() as tmp:
    oldroot=Path(tmp)
    original_run="0terczci"
    hroles=("installation","previous-verification","verification","qualification","snapshot","normalized","corrected","network")
    hids={role:("sha256:" if role in ("qualification","snapshot","normalized","corrected") else "")+
          str(i+1)*64 for i,role in enumerate(hroles)}
    hnames={role:"old-"+role for role in hroles[:3]}
    htags={role:"historical:"+role for role in hroles[3:7]}
    recorded={"ids":hids,"names":hnames,"tags":htags,"run":original_run,"network":"historical-bridge"}
    objects={}
    paths=("RI-I07d/run.0terczci/installation-exited-container.json",
           "RI-I07d/continuations/run.2g0yc5q3/verification-exited-container.json",
           "RI-I07d/continuations/run.3r6ws1i5/verification-exited-container.json")
    for role,file in zip(hroles[:3],paths):
        h=container_fixture("installation" if role=="installation" else "verification")
        h["Id"]=hids[role];h["Name"]="/"+hnames[role]
        h["Config"]["Labels"][v.LABEL]=original_run
        h["State"]={"Status":"exited","Running":False,"ExitCode":0 if role=="installation" else 1}
        objects[("container",hids[role])]=h
        path=oldroot/file;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(v.safe_inspect(h)))
    for role in hroles[3:7]:
        h=image_fixture("qualification");h["Id"]=hids[role]
        h["Config"]["Labels"][v.LABEL]=original_run;h["RepoTags"]=[htags[role]]
        objects[("image",htags[role])]=h
    objects[("network",hids["network"])]={
        "Id":hids["network"],"Name":recorded["network"],"Labels":{v.LABEL:original_run}}
    class Stub:
        history_root=oldroot
        def inspect(self, kind, identifier):
            return deepcopy(objects[(kind,identifier)])
    stub=Stub()
    case("historical resource guard accepts exact stopped sealed state",lambda:v.historical_resources(stub,recorded))
    h=objects[("container",hids["installation"])]
    h["State"]["Running"]=True
    case("historical resource guard rejects running prior installation",lambda:v.historical_resources(stub,recorded),True)
    h["State"]["Running"]=False;h["State"]["FinishedAt"]="changed"
    case("historical resource guard rejects changed stopped state",lambda:v.historical_resources(stub,recorded),True)
    del h["State"]["FinishedAt"]
    h=objects[("image",htags["normalized"])]
    prior=h["Id"];h["Id"]="sha256:"+"0"*64
    case("historical resource guard rejects reassigned prior image tag",lambda:v.historical_resources(stub,recorded),True)
    h["Id"]=prior
    case("historical resource guard accepts restored synthetic record",lambda:v.historical_resources(stub,recorded))

for label, lines in (
    ("missing marker", [x for x in install_lines if x != v.FROZEN_MARKER]),
    ("duplicate marker", install_lines+[v.FROZEN_MARKER]),
    ("wrong archive", [x.replace(v.FROZEN_SHA512,"0"*128) for x in install_lines]),
    ("missing archive", [x for x in install_lines if v.FROZEN_SHA512 not in x]),
):
    case("DD54: reject "+label,lambda lines=lines:validate_install(lines),True)
host_record = 'BIPP host repository observation: {"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}'
db_marker = 'BIPP repository policy: authorized authenticated 2026 database; revision 81647; SHA-512 a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c; signature epoch 1797727783'
for label, old, new in (
    ("missing host observation",host_record,""),
    ("duplicate host observation",host_record,host_record+"\n"+host_record),
    ("missing runtime database",db_marker,""),
    ("duplicate runtime database",db_marker,db_marker+"\n"+db_marker),
    ("wrong revision",db_marker,db_marker.replace("81647","81648")),
    ("unauthorized endpoint",host_record,host_record.replace("mirror.math.princeton.edu","mirror.invalid")),
):
    case("DD57/58: reject "+label,lambda o=old,n=new:validate_install(
         [line.replace(o,n) for line in install_lines]),True)
print(f"1..{count}")
print(f"PASS: {count} RI-I07d qualification-control assertions; synthetic Docker evidence and local subprocess substitutes only")
