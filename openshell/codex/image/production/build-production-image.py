#!/usr/bin/python3
"""RI-I08 candidate build only. No promotion, OpenShell action or resource removal."""
import argparse
import contextlib
import io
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
import tarfile
import types

HERE = Path(__file__).resolve().parent
IMAGE = HERE.parent
REPO = IMAGE.parents[2]
ORIGINAL_BASELINE = "c4fffb6ecb5909152f3dd33d9bbbe259e122ddcf"
P = "openshell/codex/image/"
HELPER_SHA = "194f286f5bb838079752a4d4e00c74d4693e209cdf9fbff29dece9e307e15571"
OBSERVER_SHA = "61c70d118e69e7ff7a5f706f0f75bad5646bdf1335b7d66d699f5226b069c609"
GUARD_SHA = "63bd4af13cf56f05a6c326285173ae0ad2bf84382e8b0e75d224c807bfb12688"
PRODUCTION_SHA = "cfa6b68e65b29bbeeb1c3090bce04b3a8884893adbb689ef73c12b261d9421ec"
CONTROL_SHA = "9384e15a1b05d1c4db4ce67addc1c4cc11681c7ace8c1b0d7956f5052404bfed"
CHECKPOINT_SHA = "5c37faa19f8ee40d2b259f0b93990f95965ac046a14ece655941ac45fb257de4"
IDENTITY_SHA = "61a60e6aacb5a996ed1107c26995c5a0c6c558ab38290cd8d314c69258b2ca27"
PREFLIGHT_SHA = "43422825a6edb5d2055e8f2be5a9a643c1c1620a93d30e6494cd96b1510d82c9"
NORMALIZATION_SHA = "0c771b0fd573095756a33e5d607ee6de9bde5cc86a5c1d8d34cf0ff131bd8ca9"
PROBE_SHA = "c55037df673f61d2a9558d771f8c25b72706605b12f5a2fb8bdff966c7837201"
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

def pinned_bytes(path,pin):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC),"rb") as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=64*1024**2,
             "untrusted source: "+str(path))
        raw=f.read(before.st_size+1)
        after=os.fstat(f.fileno())
        need(os.path.samestat(before,after) and os.path.samestat(after,path.lstat())
             and (before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_size,after.st_mtime_ns,after.st_ctime_ns)
             and sha(raw)==pin,"qualified helper digest mismatch: "+path.name)
        return raw

def load_module(name, path, pin=None):
    need(pin is not None, "explicit helper pin required")
    raw = pinned_bytes(path,pin)
    m=types.ModuleType(name)
    m.__file__=str(path)
    exec(compile(raw,str(path),"exec"),m.__dict__)
    return m

v = load_module("ri07d_qualified_controls", HERE/"qualified/verify-texlive-RI-I07d.py", HELPER_SHA)
guard = load_module("ri07d_qualified_guard", HERE/"qualified/runtime-execution-policy.py", GUARD_SHA)
production = load_module("ri08_production_verifier", HERE/"verify-production-image.py", PRODUCTION_SHA)
verification_policy = load_module("ri_dd61_verification_diff", HERE/"verification-diff-policy.py", "69304a3a3a7cdb08296442b251adae0a8d110a8cec99db5a4df0b691213bd8f6")
identity_policy=load_module("production_checkpoint_identity",HERE/"checkpoint-identity-policy.py",IDENTITY_SHA)
preflight_policy=load_module("production_preflight",HERE/"preflight-policy.py",PREFLIGHT_SHA)
normalization_policy=load_module("production_normalization",HERE/"empty-normalization-policy.py",NORMALIZATION_SHA)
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
    return v.proc(["/usr/bin/git","-C",str(REPO),*args], {**os.environ,"GIT_OPTIONAL_LOCKS":"0"})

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
    export("production/CONTROLLED.sha256",context/"CONTROLLED.sha256",CONTROL_SHA)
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
    export("production/verify-production-image.py",context/"verify-production-image.py",PRODUCTION_SHA)
    export("spec-fonts.sha256",context/"spec-fonts.sha256",FONT_SHA,True)
    fonts=production.font_records((context/"spec-fonts.sha256").read_bytes())
    for name in fonts:
        if name.endswith(".ttf"):
            export("fonts/eb-garamond/"+name,context/"fonts"/name,fonts[name],True)
    for name in ("OFL.txt","README.upstream.txt"):
        export("fonts/eb-garamond/"+name,context/"fonts"/name,unchanged=True)
    return fonts

def provision_observation(run, context, checkpoint_dir, checkpoint=None):
    # Read-only preflight may precede observation; no Docker mutation may.
    # An explicit guard supplies the accepted policy and exact shared lease.
    need(checkpoint is not None, "guarded observation required")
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

def probe_arguments(context,codex,rust):
    raw=pinned_bytes(HERE/"pre-install-probe.py",PROBE_SHA).decode("ascii")
    return ["-i","PATH=/usr/bin:/bin","LC_ALL=C","/usr/bin/python3","-I","-B","-c",raw,
            v.sha_file(context/"CONTROLLED.sha256"),v.sha_file(context/"controlled/repository-observation.json"),
            v.sha_file(context/"fonts/OFL.txt"),v.sha_file(context/"fonts/README.upstream.txt"),
            version(codex),version(rust)]

def validate_probe_report(raw,command):
    control,observation,_,_,codex,rust=command[-6:]
    expected=["Runtime control manifest SHA-256: "+control,
              "Repository observation SHA-256: "+observation,
              "PASS: 22 controlled files and exact qualification helpers",
              "PASS: inherited font manifest, exact root-owned font tree and thirteen public TeX wrappers",
              "PASS: effective isolated temporary execution policy",
              f"PASS: Codex {codex}; Rust and Cargo {rust}",
              "PASS: RI-DD-56 independent offline pre-install readback; no installer invoked"]
    need(raw==("\n".join(expected)+"\n").encode("ascii"),"incomplete or unexpected pre-install probe report")
    return {"control_sha256":control,"observation_sha256":observation,"runtime_sha256":sha(raw)}

def readback_member(raw,name,pin):
    need(type(raw) is bytes and 0<len(raw)<=2*1024**2,"invalid controlled readback")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as t:
        members=t.getmembers()
        need(len(members)==1,"unexpected controlled readback inventory")
        item=members[0]
        need(item.name==name and item.type in (tarfile.REGTYPE,tarfile.AREGTYPE)
             and not item.linkname and not item.sparse and (item.uid,item.gid,item.mode)==(0,0,0o644)
             and 0<item.size<=1024**2,"unexpected controlled readback metadata")
        data=t.extractfile(item).read()
        need(len(data)==item.size and sha(data)==pin,"controlled readback digest differs")
        need(len(raw)-t.offset>=1024 and len(raw)%512==0 and not any(raw[t.offset:]),
             "hidden controlled readback payload")
    return {"name":name,"sha256":pin,"bytes":len(data),"mode":"0644","uid":0,"gid":0}

class Build(v.Run):
    def __init__(self,run,work,head,codex,rust,source_dir,checkpoint_dir,checkpoint_guard=None):
        # v.Run establishes private Docker configuration, absolute local socket
        # invocation and records; no historical orchestration methods are used.
        super().__init__(run,work,HERE,REPO)
        self.suffix=run.name.lower().removeprefix("run.").replace("_","z")
        need(len(self.suffix)>=8,"invalid run suffix")
        self.network="bipp-ri-i08-"+self.suffix
        self.names={x:self.network+"-"+x for x in ("probe","installation","verification")}
        self.tags={"qualification":"openshell/bipp-codex-foundation:"+self.suffix,
                   "snapshot":"openshell/bipp-codex-snapshot:"+self.suffix,
                   "candidate":"openshell/bipp-codex-candidate:"+self.suffix}
        self.head=head
        self.source_dir=source_dir
        self.checkpoint_dir=checkpoint_dir
        self.codex=version(codex)
        self.rust=version(rust)
        self.checkpoint_guard=checkpoint_guard
        self.readonly_scope=None
        self.preflight_only=False
        self.before_protected=None
        self.started=set()
        self.created=set()
        self.builds=set()
        self.mutation=None
        self.gates=[]
        self.save_ids()

    def baseline(self):
        need(clean_head()==self.head,"Git baseline changed")
        need(not os.path.lexists(v.PREFIX),"host TeX Live prefix exists")

    def protected_refs(self):
        tag,iid=lock((HERE/"approved-image.lock").read_bytes())
        return preflight_policy.protected_refs(((BASE_IMAGE,BASE_ID),
            ("openshell/bipp-codex:qualified-20260906",ROLLBACK),(tag,iid),("openshell/bipp-codex:latest",iid)))

    def protected(self):
        refs=self.protected_refs()
        result={}
        for ref,expected in refs.items():
            d=self.inspect("image",ref)
            need(d["Id"]==expected,"protected image identity differs: "+ref)
            result[ref]=expected
        base=self.inspect("image",BASE_IMAGE)
        need(BASE_IMAGE in base["RepoDigests"],"base registry pin not present")
        return result

    def d(self,*args,timeout=120):
        preflight_policy.environment(self)
        if self.readonly_scope is not None:
            preflight_policy.admit(self,args,timeout,self.readonly_scope)
        else:
            need(not self.preflight_only,"read-only preflight cannot leave command scope")
            need(args and args[0] in ("info","buildx","container","image","network","create","commit","diff","cp","stop"),
                 "unexpected Docker operation")
            if args[0] in ("container","image","network"):
                need(len(args)>1 and args[1] in ("inspect","ls","create"),"unexpected Docker subcommand")
                if args[1]=="create":
                    need(args==("network","create","--driver","bridge","--label",LABEL+"="+self.suffix,self.network)
                         and self.mutation=="network-create","unexpected resource creation")
            if args[0] in ("create","commit"):
                need(self.mutation==args[0],"unbound container create or snapshot commit")
            if args[0]=="commit":
                need(args==("commit","--change","ENTRYPOINT []","--change","CMD []","--change","USER "+v.UID,
                            "--change","LABEL "+ROLE+"=snapshot",self.ids["installation"],self.tags["snapshot"]),
                     "unexpected snapshot commit arguments")
            if args[0]=="stop":
                need(len(args)==4 and args[:3]==("stop","--time","60") and args[-1] in (self.ids.get("verification"),self.ids.get("installation"),self.ids.get("probe")),
                     "unexpected stop target")
            self.record_intent("docker",list(args))
        return super().d(*args,timeout=timeout)

    def record_intent(self,kind,args):
        with (self.run/"operation-intent.jsonl").open("a",encoding="ascii") as f:
            f.write(json.dumps({"kind":kind,"args":args},sort_keys=True,separators=(",",":"))+"\n")

    def verify_sources(self):
        self.baseline()
        # Pin the complete tracked production subtree, excluding no inputs.
        for path in [IMAGE/"Dockerfile",IMAGE/"build-image.sh",*HERE.rglob("*")]:
            need(not path.is_symlink(),"symlink in production input: "+str(path))
            if path.is_file():
                need(path.read_bytes()==git("show",self.head+":"+path.relative_to(REPO).as_posix()),
                     "uncommitted production input: "+str(path))
        paths=git("ls-tree","-r","--name-only","-z",self.head,"--",P+"production").decode().split("\0")[:-1]
        need(paths and all((REPO/path).is_file() and not (REPO/path).is_symlink() for path in paths),
             "missing tracked production input")
        return {path:sha(blob(self.head,path)) for path in paths}

    def preflight(self):
        need(self.checkpoint_guard is not None,"explicit checkpoint review required")
        self.checkpoint_guard.check()
        self.baseline()
        previous_scope=self.readonly_scope
        self.readonly_scope=preflight_policy.scope(self,self.protected_refs())
        try:
            need(stat.S_ISSOCK(Path("/var/run/docker.sock").stat().st_mode),"local Docker socket required")
            builder=self.d("buildx","inspect","default")
            need(re.search(rb"^Driver:\s+docker\s*$",builder,re.M),"expected local Docker builder")
            need(v.text(self.d("info","--format","{{.OSType}}/{{.Architecture}}"))=="linux/x86_64",
                 "unexpected Docker platform")
            preflight_policy.empty_own(self)
            self.names_absent()
            refs=self.protected()
            first=self.inspect("image",BASE_IMAGE)
            layers=v.image(first,BASE_ID)
            capacity=self.capacity()
            self.names_absent()
            preflight_policy.empty_own(self)
            need(self.protected()==refs and self.inspect("image",BASE_IMAGE)==first,
                 "protected resource identity changed during preflight")
            self.checkpoint_guard.check()
            return {"protected":refs,"base":first,"layers":layers,"capacity":capacity,
                    "builder_sha256":sha(builder)}
        finally:
            self.readonly_scope=previous_scope

    def check_gate(self):
        self.checkpoint_guard.check()
        self.baseline()
        need(v.native_state()==v.load_json((self.run/"native-before.json").read_bytes()),"native identity changed")
        if self.before_protected is not None:
            need(self.protected()==self.before_protected,"protected image identity changed")

    @contextlib.contextmanager
    def gate(self,name):
        order=("observation","foundation","probe","installation","snapshot","verification","postconditions")
        need(len(self.gates)<len(order) and order[len(self.gates)]==name,"unexpected production gate order")
        self.check_gate()
        yield
        self.check_gate()
        self.gates.append(name)
        v.json_file(self.run/"completed-gates.json",self.gates)

    @contextlib.contextmanager
    def mutation_scope(self,kind):
        need(not self.preflight_only and self.readonly_scope is None and self.mutation is None,"unexpected mutation scope")
        self.mutation=kind
        try: yield
        finally: self.mutation=None

    def create_network(self):
        need(self.readonly_scope is None and self.gates==["observation","foundation","probe"]
             and "network" not in self.ids,"network creation outside installation gate")
        with self.mutation_scope("network-create"):
            super().create_network()

    def create_container(self,role,iid):
        logical="probe" if role=="verification" and self.names[role]==self.names["probe"] else role
        expected={"probe":(["observation","foundation"],"qualification"),
                  "installation":(["observation","foundation","probe"],"qualification"),
                  "verification":(["observation","foundation","probe","installation","snapshot"],"candidate")}
        stages,image_role=expected[logical]
        need(self.readonly_scope is None and self.gates==stages and self.ids[image_role]==iid
             and logical not in self.created and role not in self.ids,"container creation outside exact gate")
        self.created.add(logical)
        with self.mutation_scope("create"):
            return super().create_container(role,iid)

    def start_intent(self,role,iid):
        logical="probe" if role=="verification" and self.names[role]==self.names["probe"] else role
        need(self.readonly_scope is None and logical in self.created and logical not in self.started,
             "duplicate or unowned attached start")
        cid=self.ids[role]
        v.container(self.own_container(role),cid,iid,self.names[role],self.suffix,role,self.network,"created")
        self.started.add(logical)
        self.record_intent("attached-start",["start","-a",cid])

    def run_build(self,context,tag,name,args):
        expect={"foundation":("qualification",["observation"]),
                "candidate-normalization":("candidate",["observation","foundation","probe","installation"])}
        role,stages=expect[name]
        need(self.readonly_scope is None and self.gates==stages and tag==self.tags[role]
             and name not in self.builds,"build outside exact gate")
        self.builds.add(name)
        preflight_policy.environment(self)
        outfile=self.work/(name+".iid")
        command=self.docker+["build","--builder","default","--platform","linux/amd64",
          "--pull=false","--no-cache","--progress","plain","--iidfile",str(outfile),
          "--tag",tag,*args,str(context)]
        self.record_intent("build",command)
        with (self.run/(name+".log")).open("xb") as output:
            p=subprocess.run(command,env=self.env,stdin=subprocess.DEVNULL,stdout=output,
                             stderr=subprocess.STDOUT,timeout=3600)
        need(p.returncode==0,"Docker build unsuccessful: "+name)
        iid=outfile.read_text().strip()
        need(re.fullmatch("sha256:"+HEX,iid),"invalid built image ID")
        return iid

    def execute(self,role,iid,timeout):
        need(role=="installation","verification requires report-bound RI-DD-61 path")
        self.start_intent(role,iid)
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
        return raw

    def probe(self,iid,context):
        need("probe" not in self.ids and "verification" not in self.ids,"duplicate probe")
        old_name,old_command=self.names["verification"],v.VERIFY_CMD
        command=probe_arguments(context,self.codex,self.rust)
        old_paths={p.name for p in self.run.glob("verification-*")}
        need(not old_paths and not list(self.run.glob("probe-*")),"probe evidence collision")
        try:
            self.names["verification"]=self.names["probe"]
            v.VERIFY_CMD=command
            self.create_container("verification",iid)
            self.start_intent("verification",iid)
            report=verification_policy.verify(self,v,iid,180,
                       lambda raw:validate_probe_report(raw,command),phase="probe")
            cid=self.ids["verification"]
            state=self.own_container("verification")
            readback=self.pin_readback("verification")
            proof=v.load_json((self.run/"verification-diff-disposition.json").read_bytes())
            need(proof["phase"]=="probe" and proof["image"]==iid and proof["container"]==cid
                 and proof["runtime_sha256"]==report["runtime_sha256"],"probe proof differs")
            self.probe_record=(state,proof,readback,command)
        except BaseException:
            if "verification" in self.ids:
                self.preserve_failure()
            raise
        finally:
            v.VERIFY_CMD=old_command
            self.names["verification"]=old_name
            if "verification" in self.ids:
                self.ids["probe"]=self.ids.pop("verification")
            # Restore role and command even on failure; retain all evidence,
            # don't let probe output be mistaken for the final role.
            self.save_ids()
            for item in sorted(self.run.glob("verification-*")):
                target=item.with_name("probe-"+item.name.removeprefix("verification-"))
                need(not os.path.lexists(target),"probe evidence collision")
                item.rename(target)
        v.json_file(self.run/"probe-pin-readback.json",readback)

    def check_probe(self,iid,context):
        state,proof,readback,command=self.probe_record
        need(command==probe_arguments(context,self.codex,self.rust),"probe context changed")
        cid=self.ids["probe"]
        now=self.inspect("container",cid)
        old_command=v.VERIFY_CMD
        try:
            v.VERIFY_CMD=command
            v.container(now,cid,iid,self.names["probe"],self.suffix,"verification",self.network,"exited")
        finally:
            v.VERIFY_CMD=old_command
        need(now==state and proof==v.load_json((self.run/"probe-diff-disposition.json").read_bytes())
             and readback==v.load_json((self.run/"probe-pin-readback.json").read_bytes())
             and verification_policy.records(self.d("diff",cid,timeout=240))==
                 verification_policy.records((self.run/"probe-diff.txt").read_bytes())
             and sha((self.run/"probe-runtime.log").read_bytes())==proof["runtime_sha256"],
             "probe evidence or resource changed")

    def pin_readback(self,role):
        cid=self.ids[role]
        self.own_container(role)
        paths=[("/opt/bipp-qualification/runtime-execution-policy.py",GUARD_SHA),
               ("/opt/bipp-qualification/verify-production-image.py",PRODUCTION_SHA),
               ("/opt/bipp-qualification/verify-texlive-installation.py",VERIFIER_SHA),
               ("/opt/bipp-texlive/verify-texlive-installation.py",VERIFIER_SHA)]
        return {path:readback_member(self.d("cp","-a",cid+":"+path,"-",timeout=120),Path(path).name,pin)
                for path,pin in paths}

    def save_candidate_archive(self,iid,record,parent):
        need(self.readonly_scope is None and self.ids["candidate"]==iid,"unexpected archive identity")
        tag=self.tags["candidate"]
        need(self.inspect("image",tag)==record,"candidate changed before save")
        # A protected archive outside temporary build context, but inside the
        # run evidence directory so it remains available on all outcomes.
        # Reserve space for save in addition to the inherited Docker minimum.
        self.capacity()
        need(shutil.disk_usage(self.run).free >= normalization_policy.MAX_ARCHIVE,
             "insufficient reserved space for bounded candidate archive")
        path=self.run/"candidate.tar"
        preflight_policy.environment(self)
        self.record_intent("save",["image","save",tag])
        command=self.docker+["image","save",tag]
        with path.open("xb") as f:
            # Bounded output prevents an unbounded private archive.
            proc=subprocess.Popen(command,env=self.env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)
            try:
                import time, select
                stop=time.monotonic()+3600
                size=0
                while True:
                    left=stop-time.monotonic()
                    need(left>0 and select.select([proc.stdout],[],[],left)[0],"image save timed out")
                    chunk=os.read(proc.stdout.fileno(),1024*1024)
                    if not chunk:break
                    size+=len(chunk)
                    need(size<=normalization_policy.MAX_ARCHIVE,"candidate archive exceeds bound")
                    f.write(chunk)
                need(proc.wait(timeout=max(1,stop-time.monotonic()))==0,"image save failed")
                f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o444);os.fsync(f.fileno())
            finally:
                if proc.poll() is None:
                    proc.kill();proc.wait()
                proc.stdout.close()
        audit=normalization_policy.audit_save(path,record,iid,tag,self.suffix,parent)
        need(self.inspect("image",tag)==record,"candidate changed during archive audit")
        v.json_file(self.run/"candidate-archive-audit.json",audit)
        self.candidate_proof=(record,audit,list(parent))
        return audit

    def check_candidate(self,iid,parent):
        record,audit,expected_parent=self.candidate_proof
        need(parent==expected_parent and self.ids["candidate"]==iid
             and self.inspect("image",self.tags["candidate"])==record
             and self.inspect("image",self.tags["snapshot"])==self.snapshot_record
             and normalization_policy.inspect_candidate(record,iid,self.tags["candidate"],self.suffix,parent)
             in ("exact","empty-layer-pending-audit")
             and v.load_json((self.run/"candidate-archive-audit.json").read_bytes())==audit
             and normalization_policy.archive_identity(self.run/"candidate.tar")==audit["archive_identity"],
             "audited candidate identity changed")
        return audit["candidate_layers"]

    def snapshot_candidate(self,parent):
        cid=self.ids["installation"]
        stopped=self.own_container("installation")
        v.container(stopped,cid,self.ids["qualification"],self.names["installation"],
                    self.suffix,"installation",self.network,"exited")
        with self.mutation_scope("commit"):
            iid=v.text(self.d("commit","--change","ENTRYPOINT []","--change","CMD []","--change",
                             "USER "+v.UID,"--change","LABEL "+ROLE+"=snapshot",cid,self.tags["snapshot"],
                             timeout=1800))
        self.ids["snapshot"]=iid
        self.save_ids()
        d=self.inspect("image",self.tags["snapshot"])
        layers=v.raw_snapshot(d,iid,self.suffix,parent,self.tags["snapshot"])
        self.record("image","snapshot","committed",d)
        self.snapshot_record=d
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
        candidate_record=self.inspect("image",self.tags["candidate"])
        normalization_policy.inspect_candidate(candidate_record,new,self.tags["candidate"],self.suffix,layers)
        self.save_candidate_archive(new,candidate_record,layers)
        self.record("image","candidate","built",candidate_record)
        need(self.own_container("installation")["State"]==stopped["State"],"installation state changed")
        return new,layers

    def main(self, *, preflight_only=False):
        # All production source checks and private export precede any Docker access.
        self.preflight_only=preflight_only
        self.readonly_scope=preflight_policy.scope(self,self.protected_refs())
        need(self.checkpoint_guard is not None,"explicit reviewed checkpoint identity required")
        inputs=self.verify_sources()
        v.json_file(self.run/"production-source-identities.json",inputs)
        v.json_file(self.run/"native-before.json",v.native_state())
        (self.run/"baseline.txt").write_bytes(git("log","-1","--format=fuller"))
        v.json_file(self.run/"selected-versions.json",{"codex":self.codex,"rust":self.rust})
        context=self.work/"context"
        fonts=export_context(self.head,context,self.source_dir)
        self.checkpoint_guard.open()
        v.json_file(self.run/"checkpoint-before.json",self.checkpoint_guard.check())
        first=self.preflight()
        self.before_protected=first["protected"]
        v.json_file(self.run/"protected-before.json",self.before_protected)
        v.json_file(self.run/"preflight-first.json",first)
        self.check_gate()
        # Re-observe under the same shared lease immediately before the transaction.
        second=self.preflight()
        need(second["base"]==first["base"] and second["protected"]==self.before_protected
             and second["builder_sha256"]==first["builder_sha256"],"preflight readback differs")
        v.json_file(self.run/"preflight-second.json",second)
        self.check_gate()
        if preflight_only:
            need(not self.ids and self.verify_sources()==inputs,"read-only preflight postconditions differ")
            v.json_file(self.run/"checkpoint-after.json",self.checkpoint_guard.check())
            v.json_file(self.run/"native-after.json",v.native_state())
            v.json_file(self.run/"protected-after.json",self.protected())
            v.json_file(self.run/"disposition.json",{"read_only_preflight_completed":True,
                        "docker_mutations":False,"live_repository_observed":False,"installer_invoked":False,
                        "offline_image_verification":False,"activation_authorized":False,"resources_retained":True})
            return
        with self.gate("observation"):
            approved=provision_observation(self.run,context,self.checkpoint_dir,self.checkpoint_guard)
            v.json_file(self.run/"checkpoint-advanced.json",self.checkpoint_guard.check())
            v.json_file(self.run/"context-identities.json",
                        {p.relative_to(context).as_posix():v.sha_file(p) for p in sorted(context.rglob("*")) if p.is_file()})
            shutil.copyfile(context/"CONTROLLED.sha256",self.run/"CONTROLLED.sha256")
        self.readonly_scope=None
        def check_context():
            need(v.load_json((self.run/"context-identities.json").read_bytes())==
                 {p.relative_to(context).as_posix():v.sha_file(p) for p in sorted(context.rglob("*")) if p.is_file()},
                 "private context changed")
        with self.gate("foundation"):
            # Recheck name absence and protected refs immediately before first mutation.
            fresh=self.preflight()
            need(fresh["base"]==first["base"] and fresh["protected"]==self.before_protected
                 and fresh["builder_sha256"]==first["builder_sha256"],"pre-build preflight differs")
            check_context()
            iid=self.run_build(context,self.tags["qualification"],"foundation",[
                 "--label",LABEL+"="+self.suffix,"--label",ROLE+"=qualification",
                 "--build-arg","CODEX_VERSION="+self.codex,"--build-arg","RUST_VERSION="+self.rust])
            self.ids["qualification"]=iid
            self.save_ids()
            data=self.inspect("image",self.tags["qualification"])
            parent=v.image(data,iid,self.suffix,"qualification",fresh["layers"])
            need(data["RepoTags"]==[self.tags["qualification"]],"foundation tag mismatch")
            self.record("image","foundation","built",data)
            v.json_file(self.run/"capacity-after-build.json",self.capacity())
            check_context()
        with self.gate("probe"):
            need(self.inspect("image",self.tags["qualification"])==data,"foundation changed")
            self.probe(iid,context)
            self.check_probe(iid,context)
        with self.gate("installation"):
            self.check_probe(iid,context)
            check_context()
            need(self.inspect("image",self.tags["qualification"])==data,"foundation changed after probe")
            self.create_network()
            self.create_container("installation",iid)
            observer=self.execute("installation",iid,v.INSTALL_TIMEOUT)
            original=self.copy_evidence("installation","")
            result=v.validate_installation(original["installation.log"],v.load_json(original["installation-status.json"]))
            need(result["repository_observation"]==approved,"runtime repository observation differs from host transaction")
            v.validate_observer(observer,result,v.sha_file(context/"CONTROLLED.sha256"),OBSERVER_SHA)
            v.json_file(self.run/"installation-observations.json",result)
            installation=self.own_container("installation")
        with self.gate("snapshot"):
            need(self.own_container("installation")==installation and self.copy_evidence("installation","pre-snapshot-")==original,
                 "installation changed before snapshot")
            candidate,layers=self.snapshot_candidate(parent)
            self.check_candidate(candidate,layers)
        with self.gate("verification"):
            self.check_candidate(candidate,layers)
            self.create_container("verification",candidate)
            need(self.copy_evidence("verification","snapshot-")==original,"installation evidence changed on transfer")
            pins=self.pin_readback("verification")
            v.json_file(self.run/"verification-pin-readback-before.json",pins)
            self.check_candidate(candidate,layers)
            self.start_intent("verification",candidate)
            report=verification_policy.verify(self,v,candidate,45*60,
                lambda raw:verify_report(raw,result,fonts,self.codex,self.rust),phase="final")
            need(self.copy_evidence("verification","verified-")==original,"installation evidence changed during verification")
            need(self.pin_readback("verification")==pins,"verification pin readback changed")
            v.json_file(self.run/"verification-pin-readback-after.json",pins)
            v.json_file(self.run/"verification-observations.json",report)
            final_container=self.own_container("verification")
            final_diff=self.d("diff",self.ids["verification"],timeout=240)
            self.check_candidate(candidate,layers)
        with self.gate("postconditions"):
            check_context()
            self.check_probe(iid,context)
            need(self.own_container("installation")==installation and self.copy_evidence("installation","post-")==original,
                 "retained installation changed")
            self.check_candidate(candidate,layers)
            need(self.own_container("verification")==final_container and self.d("diff",self.ids["verification"],timeout=240)==final_diff
                 and self.pin_readback("verification")==pins,"final verification resource changed")
            need(self.verify_sources()==inputs,"production sources changed")
            native=v.native_state()
            need(native==v.load_json((self.run/"native-before.json").read_bytes()),"host native identity changed")
            v.json_file(self.run/"native-after.json",native)
            v.json_file(self.run/"protected-after.json",self.protected())
            v.json_file(self.run/"checkpoint-after.json",self.checkpoint_guard.check())
        v.json_file(self.run/"disposition.json",{"image":candidate,"tag":self.tags["candidate"],
            "offline_image_verification":True,"openshell_acceptance":False,"activation_authorized":False,
            "resources_retained":True,"source_commit":self.head,"completed_gates":self.gates})
        self.log("PASS: production candidate independently verified offline; OpenShell acceptance and activation pending")

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--codex-version",required=True)
    parser.add_argument("--rust-version",required=True)
    parser.add_argument("--installer-source-dir",required=True,type=Path)
    parser.add_argument("--repository-checkpoint-dir",required=True,type=Path)
    parser.add_argument("--expected-source-commit",required=True)
    parser.add_argument("--checkpoint-identity-file",required=True,type=Path)
    parser.add_argument("--checkpoint-identity-sha256",required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only",action="store_true")
    mode.add_argument("--execute-authorized-production-build",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    version(args.codex_version); version(args.rust_version)
    need(os.getuid()!=0,"run from ordinary Denali host account")
    head=clean_head()
    need(head==args.expected_source_commit,"unapproved source commit")
    bridge=load_module("repository_checkpoint",HERE/"repository-checkpoint.py",CHECKPOINT_SHA)
    record=identity_policy.approved(bridge.p,args.checkpoint_identity_file,args.checkpoint_identity_sha256)
    guard_instance=identity_policy.Guard(bridge,args.repository_checkpoint_dir,record)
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
                build=Build(run,Path(tmp),head,args.codex_version,args.rust_version,args.installer_source_dir,args.repository_checkpoint_dir,guard_instance)
                build.main(preflight_only=args.preflight_only)
                code=0
            except (Exception,KeyboardInterrupt) as exc:
                print("FAIL: RI-I08 candidate incomplete; retain all identified resources: "+repr(exc),flush=True)
                if build is not None and not args.preflight_only:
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
                if not (run/"disposition.json").exists():
                    v.json_file(run/"disposition.json",{"offline_image_verification":False,
                        "activation_authorized":False,"resources_retained":True,
                        "checkpoint_rollback_performed":False,"completed_gates":build.gates if build else []})
            finally:
                try:
                    if guard_instance.store is not None and guard_instance.store.published is not None:
                        v.json_file(run/"checkpoint-transaction-publication.json",guard_instance.store.published)
                    if guard_instance.lease is not None:
                        current=guard_instance.check()
                        if (run/"checkpoint-after.json").exists():
                            need(current==v.load_json((run/"checkpoint-after.json").read_bytes()),"final checkpoint evidence differs")
                        else:
                            v.json_file(run/"checkpoint-after.json",current)
                except Exception as post:
                    print("ERROR: final checkpoint invariant check incomplete: "+repr(post),flush=True)
                    code=1
                    v.json_file(run/"disposition.json",{"offline_image_verification":False,"read_only_preflight_completed":False,"activation_authorized":False,"resources_retained":True,"final_checkpoint_invariant":False})
                finally:
                    guard_instance.close()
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
