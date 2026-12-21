#!/usr/bin/python3
"""RI-I08 candidate build only. No promotion, OpenShell action or resource removal."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
IMAGE = HERE.parent
REPO = IMAGE.parents[2]
ORIGINAL_BASELINE = "c4fffb6ecb5909152f3dd33d9bbbe259e122ddcf"
P = "openshell/codex/image/"
HELPER_SHA = "194f286f5bb838079752a4d4e00c74d4693e209cdf9fbff29dece9e307e15571"
OBSERVER_SHA = "61c70d118e69e7ff7a5f706f0f75bad5646bdf1335b7d66d699f5226b069c609"
GUARD_SHA = "564a843a3b8db6ef27cec0d9d796a9b0732e9b4b3639767ea031f8b47bf18f40"
FONT_SHA = "2128b62cd54e83b86226b228b1d5ec9af595cd232551ead9ab6ecf14008fa48d"
VERIFIER_SHA = "7180283405cc0fd59a3ac1f518d3952b75ff443509371c459102fdba510cdd1d"
BASE_IMAGE = "ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e"
BASE_ID = "sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf"
ROLLBACK = "sha256:291ee1f6c2ad40ad4088f83e7c9bdac1c51c4039dd01457ceceee1f379ca9aff"
LABEL = "org.bipp.ri-i08.run"
ROLE = "org.bipp.ri-i08.role"
TMPFS = "rw,exec,nosuid,nodev,size=2147483648,mode=1777"
HEX = r"[0-9a-f]{64}"
SEP = b"=== Production toolchain and font verification ===\n"
FINAL = "PASS: production toolchain and all ten specification font identities verified"
LOCK_PATTERN = r"openshell/bipp-codex:qualified-[a-z0-9][a-z0-9.-]{0,75}"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load_module(name, path, pin=None):
    if pin:
        need(sha(path.read_bytes()) == pin, "qualified helper digest mismatch: "+path.name)
    spec = importlib.util.spec_from_file_location(name,path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

v = load_module("ri07d_qualified_controls", HERE/"qualified/verify-texlive-RI-I07d.py", HELPER_SHA)
guard = load_module("ri07d_qualified_guard", HERE/"qualified/runtime-execution-policy.py", GUARD_SHA)
production = load_module("ri08_production_verifier", HERE/"verify-production-image.py")
need((BASE_IMAGE,BASE_ID)==(v.BASE_IMAGE,v.BASE_ID),"base pin mismatch")

def version(value):
    need(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",value), "explicit numeric release version required")
    return value

def lock(raw):
    lines=raw.decode("ascii").splitlines()
    need(len(lines)==2 and raw==("\n".join(lines)+"\n").encode("ascii") and re.fullmatch(LOCK_PATTERN,lines[0]) and
         re.fullmatch("sha256:"+HEX,lines[1]), "invalid approved-image lock")
    return tuple(lines)

def configure(codex,rust):
    v.LABEL=LABEL
    v.ROLE=ROLE
    v.TMPFS=TMPFS
    v.VERIFY_CMD=["-i","PATH=/usr/bin:/bin","LC_ALL=C","/usr/bin/python3","-I","-B",
                  "/opt/bipp-qualification/verify-production-image.py",version(codex),version(rust)]

def normalized_dockerfile(tag, suffix):
    need(re.fullmatch(r"[a-z0-9]+", suffix) and
         tag=="openshell/bipp-codex-snapshot:"+suffix,"unexpected snapshot parent")
    return (f"FROM {tag}\nUSER sandbox\nWORKDIR /sandbox\nHEALTHCHECK NONE\n"
            "ENTRYPOINT []\nCMD []\n"
            f"LABEL {ROLE}=candidate\n").encode("ascii")

def candidate_image(record, iid, parent_layers, tag, suffix):
    layers=v.image(record,iid)
    cfg=record["Config"]
    need(layers==parent_layers and record["RepoTags"]==[tag] and
         cfg["Labels"][LABEL]==suffix and cfg["Labels"][ROLE]=="candidate" and
         cfg["User"]=="sandbox" and cfg["WorkingDir"]=="/sandbox" and
         not cfg.get("Entrypoint") and not cfg.get("Cmd") and
         cfg.get("Healthcheck",{}).get("Test")==["NONE"],
         "candidate metadata or exact layer lineage mismatch")
    return layers

# Both sealed RI-I07d installation records contain exactly this additional
# pair. It is admitted only for a container with independently verified Init
# configuration. This does not make other /usr/sbin paths permissible.
INSTALL_INIT_DIFF=frozenset({"C /usr/sbin","A /usr/sbin/docker-init"})

def install_diff(raw, *, init_enabled=False):
    need(type(init_enabled) is bool,"invalid installation init observation")
    v.changes(raw,"installation")
    parent={"/usr","/usr/local","/opt","/opt/bipp-qualification","/tmp"}
    paths=set()
    observed_init=set()
    for line in raw.decode("utf-8").splitlines():
        op,path=line[0],line[2:]
        need(path not in paths,"duplicate installation filesystem path: "+path)
        paths.add(path)
        if line in INSTALL_INIT_DIFF:
            need(init_enabled,"unexpected init filesystem record: "+line)
            observed_init.add(line)
            continue
        need(op!="D" and (path in parent or path==v.PREFIX or path.startswith(v.PREFIX+"/") or
             path in (v.EVIDENCE,v.EVIDENCE+"/installation.log",v.EVIDENCE+"/installation-status.json")),
             "unexpected installation filesystem change: "+line)
    need(not observed_init or observed_init==INSTALL_INIT_DIFF,
         "incomplete installation init filesystem record pair")
    return frozenset(observed_init)

def verify_report(raw,installed,records,codex,rust):
    need(raw.count(SEP)==1,"missing or duplicated production readback boundary")
    first,second=raw.split(SEP)
    transcript=v.Transcript(first)
    need(len(transcript.lines)>4 and transcript.lines[0].startswith(guard.MOUNT),"missing runtime mount")
    mount=transcript.lines[0][len(guard.MOUNT):]
    guard.validate_mount(mount,os.ST_NOSUID|os.ST_NODEV,guard.SIZE,0o1777,(0,0))
    need(transcript.lines[1:4]==[guard.POLICY,guard.PROBE,guard.LAUNCH] and
         transcript.lines[4]=="Installation transcript SHA-256: "+installed["log_sha256"],
         "runtime policy markers not followed by accepted verifier")
    for prefix in (guard.MOUNT,"PASS: RI-DD-45 effective","PASS: RI-DD-45 trusted","PASS: RI-DD-45 launching"):
        need(sum(x.startswith(prefix) for x in transcript.lines)==1,"duplicate runtime evidence")
    result=v.validate_verification(first,installed)
    t=v.Transcript(second)
    t.seq("Verified production font: ",[digest+"  "+str(production.FONT_DIRS[name]/name)
                                       for name,digest in records.items()])
    t.one("Verified Fontconfig Regular: "+str(production.FONT_ROOT/"EBGaramond_VariableFont_wght.ttf"))
    t.one("Verified Fontconfig Italic: "+str(production.FONT_ROOT/"EBGaramond_Italic_VariableFont_wght.ttf"))
    versions=[x.removeprefix("Verified tool version: ") for x in t.lines if x.startswith("Verified tool version: ")]
    need(len(versions)==5 and all(re.fullmatch(pattern,line) for pattern,line in zip(
        [r"codex-cli "+re.escape(codex), r"rustc "+re.escape(rust)+r"(?: .+)?",
         r"cargo "+re.escape(rust)+r"(?: .+)?", r"rustfmt [0-9].*", r"clippy [0-9].*"], versions)),
         "incomplete or wrong development toolchain versions")
    packages=[x.removeprefix("Verified native dependency: ") for x in t.lines if x.startswith("Verified native dependency: ")]
    need(len(packages)==4 and all(re.fullmatch(re.escape(name)+r" [0-9][^ ]*",line)
         for name,line in zip(("glib-2.0","cairo","poppler-glib","libqpdf"),packages)),
         "incomplete native dependency report")
    t.match(r"Verified libclang directory: /usr/lib/[^\n]+")
    t.one("Verified public TeX command execution")
    t.terminal(FINAL)
    return {**result,"effective_tmpfs_mount":mount,"font_count":len(records)}

def git(*args):
    return v.proc(["/usr/bin/git","-C",str(REPO),*args])

def blob(commit,path):
    return git("show",commit+":"+path)

def clean_head():
    head=v.text(git("rev-parse","HEAD"))
    need(re.fullmatch(r"[0-9a-f]{40}", head) and
         head==v.text(git("rev-parse","origin/main")) and
         v.text(git("branch","--show-current"))=="main" and
         not git("status","--porcelain=v1","--untracked-files=all"), "clean accepted main required")
    git("merge-base","--is-ancestor",ORIGINAL_BASELINE,head)
    return head

def frozen_source(source_dir, name, pin):
    """Read a bounded, exact immutable external input without following symlinks."""
    need(v.FROZEN.get("installer-source/"+name)==pin,"unrecognized frozen installer input")
    need(source_dir.is_absolute() and ".." not in source_dir.parts,
         "absolute canonical installer source directory required")
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    fd=os.open("/",flags)
    try:
        for part in source_dir.parts[1:]:
            child=os.open(part,flags,dir_fd=fd)
            os.close(fd); fd=child
            st=os.fstat(fd)
            need(st.st_uid in (0,os.getuid()) and not st.st_mode & 0o022,
                 "untrusted installer source directory")
        with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd),"rb") as f:
            st=os.fstat(f.fileno())
            need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and
                 st.st_nlink==1 and not st.st_mode & 0o7022,
                 "untrusted installer source file")
            limit=33554432 if name=="install-tl-unx.tar.gz" else 65536
            data=f.read(limit+1)
            need(len(data)<=limit and sha(data)==pin,"frozen installer source digest mismatch")
            return data
    finally:
        os.close(fd)

def export_context(head,context,source_dir):
    context.mkdir(mode=0o700)
    def export(path,dest,pin=None,unchanged=False):
        data=blob(head,P+path)
        need(data==(IMAGE/path).read_bytes(),"working source differs: "+path)
        if pin:
            need(sha(data)==pin,"controlled source digest differs: "+path)
        if unchanged:
            need(data==blob(ORIGINAL_BASELINE,P+path),"original accepted source differs: "+path)
        dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        dest.write_bytes(data)
    export("Dockerfile",context/"Dockerfile")
    export("production/CONTROLLED.sha256",context/"CONTROLLED.sha256")
    records=v.manifest(context/"CONTROLLED.sha256")
    need(set(records)==set(v.CONTROLS) and records["verify-texlive-installation.py"]==VERIFIER_SHA and
         records["install-texlive.sh"]==v.BOOTSTRAP_SHA,"unexpected controlled manifest")
    for name,pin in records.items():
        if name in v.FROZEN:
            need(pin==v.FROZEN[name],"unexpected frozen installer pin")
            dest=context/"controlled"/name
            dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            dest.write_bytes(frozen_source(source_dir,Path(name).name,pin))
        else:
            export(name,context/"controlled"/name,pin,name not in ("install-texlive.sh","verify-texlive-installation.py", "patches/texlive-enforce-repository-policy.patch", *v.POLICY_INPUTS))
    export("production/qualified/observe-texlive-RI-I07d.py",context/"observe-texlive-RI-I07d.py",OBSERVER_SHA)
    export("production/qualified/runtime-execution-policy.py",context/"runtime-execution-policy.py",GUARD_SHA)
    export("production/verify-production-image.py",context/"verify-production-image.py")
    export("spec-fonts.sha256",context/"spec-fonts.sha256",FONT_SHA,True)
    fonts=production.font_records((context/"spec-fonts.sha256").read_bytes())
    for name in fonts:
        if name.endswith(".ttf"):
            export("fonts/eb-garamond/"+name,context/"fonts"/name,fonts[name],True)
    for name in ("OFL.txt","README.upstream.txt"):
        export("fonts/eb-garamond/"+name,context/"fonts"/name,unchanged=True)
    return fonts

def provision_observation(run, context, checkpoint_dir, checkpoint=None):
    # The observation transaction must complete before any Docker operation.
    # The evidence directory is on the trusted host, not under /tmp.
    if checkpoint is None:
        checkpoint = load_module("repository_checkpoint", HERE/"repository-checkpoint.py")
    destination = context/"controlled/repository-observation.json"
    need(not os.path.lexists(destination), "repository observation already provisioned")
    need("repository-observation.json" not in v.manifest(context/"CONTROLLED.sha256"),
         "repository observation already in control manifest")
    with tempfile.TemporaryDirectory(prefix="observation.", dir=run) as tmp:
        capture = Path(tmp)
        capture.chmod(0o700)
        try:
            approved = checkpoint.observe(checkpoint_dir,capture,v.REPOSITORY)
            raw = (capture/"repository-observation.json").read_bytes()
            need(raw == checkpoint.p.canonical(approved),"unexpected host observation bytes")
            with destination.open("xb") as f:
                f.write(raw)
            with (context/"CONTROLLED.sha256").open("ab") as f:
                f.write((sha(raw)+"  repository-observation.json\n").encode("ascii"))
        finally:
            # Seal exact retained metadata even if authentication or advancement fails.
            for path in sorted(capture.iterdir()):
                need(path.is_file() and not path.is_symlink(), "invalid observation evidence entry")
                with path.open("rb") as src, (run/("repository-"+path.name)).open("xb") as dst:
                    shutil.copyfileobj(src,dst)
    return approved

class Build(v.Run):
    def __init__(self,run,work,head,codex,rust,source_dir,checkpoint_dir):
        # v.Run establishes private Docker configuration, absolute local socket
        # invocation and records; no historical orchestration methods are used.
        super().__init__(run,work,HERE,REPO)
        self.suffix=run.name.lower().removeprefix("run.").replace("_","z")
        need(len(self.suffix)>=8,"invalid run suffix")
        self.network="bipp-ri-i08-"+self.suffix
        self.names={x:self.network+"-"+x for x in ("installation","verification")}
        self.tags={"qualification":"openshell/bipp-codex-foundation:"+self.suffix,
                   "snapshot":"openshell/bipp-codex-snapshot:"+self.suffix,
                   "candidate":"openshell/bipp-codex-candidate:"+self.suffix}
        self.head=head
        self.source_dir=source_dir
        self.checkpoint_dir=checkpoint_dir
        self.codex=version(codex)
        self.rust=version(rust)
        self.save_ids()

    def baseline(self):
        need(clean_head()==self.head,"Git baseline changed")
        need(not os.path.lexists(v.PREFIX),"host TeX Live prefix exists")

    def protected(self):
        # No unrelated resource operations. Compare the release and rollback
        # tags and immutable base, not volatile state of unrelated sandboxes.
        tag,iid=lock((HERE/"approved-image.lock").read_bytes())
        refs={BASE_IMAGE:BASE_ID,"openshell/bipp-codex:qualified-20260906":ROLLBACK,
              tag:iid,"openshell/bipp-codex:latest":iid}
        result={}
        for ref,expected in refs.items():
            d=self.inspect("image",ref)
            need(d["Id"]==expected,"protected image identity differs: "+ref)
            result[ref]=expected
        base=self.inspect("image",BASE_IMAGE)
        need(BASE_IMAGE in base["RepoDigests"],"base registry pin not present")
        return result

    def run_build(self,context,tag,name,args):
        outfile=self.work/(name+".iid")
        command=self.docker+["build","--builder","default","--platform","linux/amd64",
          "--pull=false","--no-cache","--progress","plain","--iidfile",str(outfile),
          "--tag",tag,*args,str(context)]
        with (self.run/(name+".log")).open("xb") as output:
            p=subprocess.run(command,env=self.env,stdin=subprocess.DEVNULL,stdout=output,
                             stderr=subprocess.STDOUT,timeout=3600)
        need(p.returncode==0,"Docker build unsuccessful: "+name)
        iid=outfile.read_text().strip()
        need(re.fullmatch("sha256:"+HEX,iid),"invalid built image ID")
        return iid

    def execute(self,role,iid,timeout):
        raw=super().execute(role,iid,timeout)
        diff=(self.run/(role+"-diff.txt")).read_bytes()
        if role=="installation":
            # Revalidate the exact stopped installation and its Init policy
            # immediately before admitting the narrow observed record pair.
            stopped=self.own_container(role)
            v.container(stopped,self.ids[role],iid,self.names[role],
                        self.suffix,role,self.network,"exited")
            observed=install_diff(diff,init_enabled=stopped["HostConfig"]["Init"])
            v.json_file(self.run/"installation-init-diff.json",
                        {"init_enabled":True,"observed_records":sorted(observed)})
        else:
            need(not diff,"persistent verification filesystem changes")
        return raw

    def snapshot_candidate(self,parent):
        cid=self.ids["installation"]
        stopped=self.own_container("installation")
        v.container(stopped,cid,self.ids["qualification"],self.names["installation"],
                    self.suffix,"installation",self.network,"exited")
        iid=v.text(self.d("commit","--change","ENTRYPOINT []","--change","CMD []","--change",
                         "USER "+v.UID,"--change","LABEL "+ROLE+"=snapshot",cid,self.tags["snapshot"],
                         timeout=1800))
        self.ids["snapshot"]=iid
        self.save_ids()
        d=self.inspect("image",self.tags["snapshot"])
        layers=v.raw_snapshot(d,iid,self.suffix,parent,self.tags["snapshot"])
        self.record("image","snapshot","committed",d)
        ctx=self.work/"metadata"
        ctx.mkdir(mode=0o700)
        df=normalized_dockerfile(self.tags["snapshot"],self.suffix)
        (ctx/"Dockerfile").write_bytes(df)
        (self.run/"candidate-normalization.Dockerfile").write_bytes(df)
        need(v.raw_snapshot(self.inspect("image",self.tags["snapshot"]),iid,self.suffix,parent,
                            self.tags["snapshot"])==layers,"snapshot changed")
        new=self.run_build(ctx,self.tags["candidate"],"candidate-normalization",["--network","none"])
        self.ids["candidate"]=new
        self.save_ids()
        need(new!=iid,"candidate metadata identity unchanged")
        candidate_image(self.inspect("image",self.tags["candidate"]),new,layers,self.tags["candidate"],self.suffix)
        self.record("image","candidate","built",self.inspect("image",new))
        need(self.own_container("installation")["State"]==stopped["State"],"installation state changed")
        return new,layers

    def main(self):
        self.baseline()
        # Validate committed byte identities for every production-specific file
        # before the first Docker action.
        for path in [IMAGE/"Dockerfile", IMAGE/"build-image.sh", *HERE.rglob("*")]:
            if path.is_file():
                need(not path.is_symlink() and path.read_bytes()==git("show",self.head+":"+path.relative_to(REPO).as_posix()),
                     "uncommitted production input: "+str(path))
        v.json_file(self.run/"native-before.json",v.native_state())
        (self.run/"baseline.txt").write_bytes(git("log","-1","--format=fuller"))
        v.json_file(self.run/"selected-versions.json",{"codex":self.codex,"rust":self.rust})
        context=self.work/"context"
        fonts=export_context(self.head,context,self.source_dir)
        approved = provision_observation(self.run, context, self.checkpoint_dir)
        self.log("PASS: authenticated repository observation and durable host checkpoint advancement")
        v.json_file(self.run/"context-identities.json",
                    {p.relative_to(context).as_posix():v.sha_file(p) for p in sorted(context.rglob("*")) if p.is_file()})
        shutil.copyfile(context/"CONTROLLED.sha256",self.run/"CONTROLLED.sha256")
        need(stat.S_ISSOCK(Path("/var/run/docker.sock").stat().st_mode),"local Docker socket required")
        builder=self.d("buildx","inspect","default")
        (self.run/"builder.txt").write_bytes(builder)
        need(re.search(rb"^Driver:\s+docker\s*$",builder,re.M),"expected local Docker builder")
        need(v.text(self.d("info","--format","{{.OSType}}/{{.Architecture}}"))=="linux/x86_64",
             "unexpected Docker platform")
        before=self.protected()
        v.json_file(self.run/"protected-before.json",before)
        v.json_file(self.run/"capacity-before.json",self.capacity())
        self.names_absent()
        layers=v.image(self.inspect("image",BASE_IMAGE),BASE_ID)
        self.log("Building explicit production foundation; no installation in Docker build")
        iid=self.run_build(context,self.tags["qualification"],"foundation",[
             "--label",LABEL+"="+self.suffix,"--label",ROLE+"=qualification",
             "--build-arg","CODEX_VERSION="+self.codex,"--build-arg","RUST_VERSION="+self.rust])
        self.ids["qualification"]=iid
        self.save_ids()
        data=self.inspect("image",self.tags["qualification"])
        parent=v.image(data,iid,self.suffix,"qualification",layers)
        need(data["RepoTags"]==[self.tags["qualification"]],"foundation tag mismatch")
        self.record("image","foundation","built",data)
        v.json_file(self.run/"capacity-after-build.json",self.capacity())
        self.create_network()
        self.create_container("installation",iid)
        observer=self.execute("installation",iid,v.INSTALL_TIMEOUT)
        original=self.copy_evidence("installation","")
        result=v.validate_installation(original["installation.log"],v.load_json(original["installation-status.json"]))
        need(result["repository_observation"]==approved,"runtime repository observation differs from host checkpoint transaction")
        v.validate_observer(observer,result,v.sha_file(context/"CONTROLLED.sha256"),OBSERVER_SHA)
        v.json_file(self.run/"installation-observations.json",result)
        self.log("PASS: authenticated production installation and reconciled original evidence")
        candidate,layers=self.snapshot_candidate(parent)
        self.create_container("verification",candidate)
        need(self.copy_evidence("verification","snapshot-")==original,"installation evidence changed on transfer")
        raw=self.execute("verification",candidate,45*60)
        report=verify_report(raw,result,fonts,self.codex,self.rust)
        need(self.copy_evidence("verification","verified-")==original,"installation evidence changed during verification")
        candidate_image(self.inspect("image",self.tags["candidate"]),candidate,layers,self.tags["candidate"],self.suffix)
        v.json_file(self.run/"verification-observations.json",report)
        self.baseline()
        native=v.native_state()
        v.json_file(self.run/"native-after.json",native)
        need(native==v.load_json((self.run/"native-before.json").read_bytes()),"host native identity changed")
        after=self.protected()
        v.json_file(self.run/"protected-after.json",after)
        need(after==before,"protected image identities changed")
        v.json_file(self.run/"disposition.json",{"image":candidate,"tag":self.tags["candidate"],
            "offline_image_verification":True,"openshell_acceptance":False,"activation_authorized":False,
            "resources_retained":True,"source_commit":self.head})
        self.log("PASS: production candidate constructed and independently verified offline; OpenShell acceptance and activation pending; resources retained")

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--codex-version",required=True)
    parser.add_argument("--rust-version",required=True)
    parser.add_argument("--installer-source-dir",required=True,type=Path)
    parser.add_argument("--repository-checkpoint-dir",required=True,type=Path)
    args=parser.parse_args()
    version(args.codex_version); version(args.rust_version)
    need(os.getuid()!=0,"run from ordinary Denali host account")
    head=clean_head()
    configure(args.codex_version,args.rust_version)
    root=REPO.parents[1]/"Qualification/TeX-Live/2026/RI-I08"
    root.mkdir(parents=True,exist_ok=True)
    run=Path(tempfile.mkdtemp(prefix="run.",dir=root))
    run.chmod(0o700)
    print("Production evidence: "+str(run),flush=True)
    code=1
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i08.") as tmp:
        with (run/"qualification.log").open("x") as log:
            oldout=sys.stdout
            sys.stdout=v.Tee(oldout,log)
            build=None
            try:
                build=Build(run,Path(tmp),head,args.codex_version,args.rust_version,args.installer_source_dir,args.repository_checkpoint_dir)
                build.main()
                code=0
            except (Exception,KeyboardInterrupt) as exc:
                print("FAIL: RI-I08 candidate incomplete; retain all identified resources: "+repr(exc),flush=True)
                if build is not None:
                    build.preserve_failure()
                    try:
                        build.baseline()
                        if (run/"native-before.json").is_file():
                            now=v.native_state()
                            v.json_file(run/"native-after.json",now)
                            need(now==v.load_json((run/"native-before.json").read_bytes()),"host native identity changed")
                        if (run/"protected-before.json").is_file():
                            now=build.protected()
                            v.json_file(run/"protected-after.json",now)
                            need(now==v.load_json((run/"protected-before.json").read_bytes()),"protected release identity changed")
                        print("PASS: host and release identities revalidated after failure",flush=True)
                    except Exception as post:
                        print("ERROR: post-failure invariant check incomplete: "+repr(post),flush=True)
            finally:
                sys.stdout=oldout
    v.seal(run)
    print("Evidence manifest SHA-256: "+v.sha_file(run/"EVIDENCE.sha256"))
    return code

if __name__=="__main__":
    try:
        signal.signal(signal.SIGTERM,v.interrupt)
        sys.exit(main())
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        print("ERROR: "+repr(exc),file=sys.stderr)
        sys.exit(1)
