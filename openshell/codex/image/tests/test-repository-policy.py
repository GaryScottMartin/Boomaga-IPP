#!/usr/bin/python3
"""Policy, state durability, transport, and seventh-patch fixture controls."""
import argparse
import errno
import hashlib
import http.server
import importlib.util
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import tempfile
import threading
from types import SimpleNamespace

HERE=Path(__file__).resolve().parents[1]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
p=module("policy",HERE/"repository-policy.py")
runtime=module("runtime_policy",HERE/"repository-runtime.py")
a=argparse.ArgumentParser(allow_abbrev=False)
a.add_argument("--tree",required=True,type=Path)
a.add_argument("--local-no-tls",action="store_true")
args=a.parse_args()
AUTH=(HERE/"repository-authorization.json").read_bytes()
POL=p.authorization(AUTH)
REPO=POL["repositories"][0]
OLD=p.INITIAL
NOW=1797770920
NEW={**OLD,"revision":81648,"signature_epoch":1797770000,"database_sha512":"a"*128}
OBS={"identity":NEW,"expiration":0,"checksum_sha256":"b"*64,"signature_sha256":"c"*64}
URL=REPO+"/tlpkg/texlive.tlpdb.sha512"
n=0
# Every negative policy fixture must reject for its specific expected reason.
# Filesystem errors are checked by exception type, errno and affected name,
# not by locale-dependent exception text. Missing, extra or unused
# expectations fail the suite.
EXPECTED_REJECTIONS = {
    'withdrawn repository rejected before transfer': 'repository is not authorized',
    'reject authorization automatic multiplexer': 'invalid authorized direct repository inventory',
    'reject authorization HTTP': 'invalid authorized direct repository inventory',
    'reject authorization port': 'invalid authorized direct repository inventory',
    'reject authorization userinfo': 'invalid authorized direct repository inventory',
    'reject authorization query': 'invalid authorized direct repository inventory',
    'reject authorization fragment': 'invalid authorized direct repository inventory',
    'reject authorization trailing slash': 'invalid authorized direct repository inventory',
    'reject authorization parent path': 'invalid authorized direct repository inventory',
    'reject authorization encoded path': 'invalid authorized direct repository inventory',
    'reject authorization IPv4': 'invalid authorized direct repository inventory',
    'reject authorization invalid DNS label': 'invalid authorized direct repository inventory',
    'reject authorization noncanonical host case': 'invalid authorized direct repository inventory',
    'reject multiple endpoints': 'invalid authorized direct repository inventory',
    'reject changed freshness threshold': 'unaccepted authorization parameters',
    'reject changed future tolerance': 'unaccepted authorization parameters',
    'reject bool release': 'unaccepted authorization parameters',
    'reject duplicate JSON keys': 'duplicate JSON key: x',
    'reject extra authorization field': 'invalid authorization schema',
    'reject URL relative': 'URL escapes authorized repository',
    'reject URL HTTP': 'URL escapes authorized repository',
    'reject URL other host': 'URL escapes authorized repository',
    'reject URL same host different path': 'URL escapes authorized repository',
    'reject URL parent traversal': 'unauthorized repository resource path',
    'reject URL URL encoding': 'unauthorized repository resource path',
    'reject URL query': 'unauthorized repository resource path',
    'reject URL fragment': 'unauthorized repository resource path',
    'reject URL double slash': 'unauthorized repository resource path',
    'reject URL file URL': 'URL escapes authorized repository',
    'reject URL SSH URL': 'URL escapes authorized repository',
    'reject URL shell metacharacters': 'unauthorized repository resource path',
    'reject URL unqualified installer': 'unauthorized repository resource path',
    'reject URL other extension': 'unauthorized repository resource path',
    'reject URL catalogue': 'unauthorized repository resource path',
    'reject wrong release': 'unaccepted repository release',
    'reject zero revision': 'invalid revision or signature time',
    'reject negative revision': 'invalid revision or signature time',
    'reject revision bool': 'invalid revision or signature time',
    'reject string revision': 'invalid revision or signature time',
    'reject timestamp bool': 'invalid revision or signature time',
    'reject lower revision': 'repository revision rollback',
    'reject lower signature': 'repository signature time rollback',
    'reject same revision conflict': 'same revision has conflicting database digest',
    'reject higher revision equal timestamp': 'higher revision without later signature',
    'reject higher revision unchanged digest': 'higher revision with unchanged database digest',
    'reject invalid hash': 'invalid database digest',
    'reject extra identity field': 'invalid repository identity schema',
    'reject too old': 'repository signature outside accepted freshness window',
    'reject too far future': 'repository signature outside accepted freshness window',
    'reject expired exactly now': 'expired repository signature',
    'reject expired earlier': 'expired repository signature',
    'reject invalid expiration': 'invalid clock or expiration',
    'reject clock bool': 'invalid clock or expiration',
    'reject runtime withdrawal': 'runtime repository differs or is withdrawn',
    'reject runtime other URL': 'runtime repository differs or is withdrawn',
    'reject runtime database drift': 'runtime authenticated metadata differs from host observation',
    'reject runtime revision drift': 'runtime authenticated metadata differs from host observation',
    'reject runtime signature drift': 'runtime authenticated metadata differs from host observation',
    'reject runtime signature file drift': 'runtime signed object differs: signature_sha256',
    'reject runtime checksum drift': 'runtime signed object differs: checksum_sha256',
    'reject runtime expiration drift': 'runtime authenticated metadata differs from host observation',
    'reject runtime runtime stale': 'repository signature outside accepted freshness window',
    'reject runtime runtime clock regression': 'host or runtime clock regressed',
    'reject runtime incorrect saved age': 'inconsistent host observation freshness',
    'reject runtime unknown saved field': 'invalid canonical host observation',
    'reject runtime noncanonical record': 'invalid canonical host observation',
    'absent state fails closed': (FileNotFoundError, errno.ENOENT, "repository-2026.json"),
    'wrong initial checkpoint rejected': 'initial checkpoint must match accepted reconnaissance',
    'reinitialization rejected': (FileExistsError, errno.EEXIST, "repository-2026.json"),
    'reject older snapshot after advancement': 'repository revision rollback',
    'reject stale observation before write': 'repository signature outside accepted freshness window',
    'reject readable-to-others state': 'untrusted file metadata',
    'reject invalid state JSON': (json.JSONDecodeError, "Expecting property name enclosed in double quotes", 1),
    'reject below base floor': 'repository revision rollback',
    'reject noncanonical state': 'malformed checkpoint',
    'reject state symlink': (OSError, errno.ELOOP, "repository-2026.json"),
    'reject state hardlink': 'untrusted file metadata',
    'reject state fifo': 'untrusted file metadata',
    'reject state missing': (FileNotFoundError, errno.ENOENT, "repository-2026.json"),
    'reject writable checkpoint lock': 'untrusted checkpoint lock',
    'no operations outside held lock': 'checkpoint lock not held',
    'host rejects withdrawn authorization before transport': 'repository is not authorized',
    'host rejects unestablished clock before transport': 'unsynchronized fixture clock',
    'host rejects metadata rollover during capture': 'metadata changed during authenticated observation',
    'host rejects authenticated rollback before advancement': 'repository revision rollback',
    'runtime rejects changed checksum before publication': 'repository signed object changed since host authorization',
    'runtime rejects changed signature before publication': 'repository signed object changed since host authorization',
    'reject changed runtime database contents': 'runtime authenticated metadata differs from host observation',
    'reject different parsed runtime repository revision': 'runtime authenticated metadata differs from host observation',
    'reject malformed runtime repository revision': 'malformed runtime revision',
    'reject runtime context after authorization revoked': 'runtime repository differs or is withdrawn',
    'reject and do not publish transfer 302': 'direct HTTP 200 with exact URL and zero redirects required',
    'reject and do not publish transfer 304': 'direct HTTP 200 with exact URL and zero redirects required',
    'reject and do not publish transfer 404': 'repository transfer failed',
    'reject and do not publish transfer 204': 'direct HTTP 200 with exact URL and zero redirects required',
    'reject and do not publish transfer different effective URL': 'direct HTTP 200 with exact URL and zero redirects required',
    'reject and do not publish transfer redirect count': 'direct HTTP 200 with exact URL and zero redirects required',
    'reject and do not publish transfer nonzero exit': 'repository transfer failed',
    'reject and do not publish transfer empty response': 'invalid bounded repository response',
    'reject and do not publish transfer oversized response': 'invalid bounded repository response',
    'unauthorized URL never invokes curl': 'URL escapes authorized repository',
    'reject symlink destination': 'untrusted download destination',
    'real HTTPS rejects HTTP 302': 'direct HTTP 200 with exact URL and zero redirects required',
    'real HTTPS rejects HTTP 304': 'direct HTTP 200 with exact URL and zero redirects required',
    'real HTTPS rejects HTTP 404': 'repository transfer failed',
}

seen_rejections = set()
def check_rejection(exc, expected):
    if isinstance(expected, str):
        yes(type(exc) is ValueError and str(exc) == expected)
    elif expected[0] is json.JSONDecodeError:
        yes(type(exc) is json.JSONDecodeError and exc.msg == expected[1] and exc.pos == expected[2])
    else:
        cls, number, filename = expected
        yes(type(exc) is cls and exc.errno == number)
        if cls is FileExistsError:
            yes(exc.filename2 == filename and re.fullmatch(r"\.checkpoint-[0-9a-f]{32}", exc.filename))
        else:
            yes(exc.filename == filename)

def test(label, fn, reject=False):
    global n
    try:
        fn()
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        if not reject: raise
        try:
            yes(label not in seen_rejections and label in EXPECTED_REJECTIONS)
            check_rejection(exc, EXPECTED_REJECTIONS[label])
        except AssertionError as mismatch:
            raise AssertionError(f"wrong rejection for {label}: {type(exc).__name__}: {exc}") from mismatch
        seen_rejections.add(label)
    else:
        if reject: raise AssertionError("unexpected acceptance: "+label)
    n+=1
    print(f"ok {n} - {label}",flush=True)
def yes(condition):
    if not condition: raise AssertionError("false fixture assertion")
def auth(**kw): return p.authorization(p.canonical({**POL,**kw}))
test("accepted release-specific authorization",lambda:yes(p.authorization(AUTH)==POL))
test("empty authorization is valid withdrawal",lambda:yes(auth(repositories=[])["repositories"]==[]))
test("withdrawn repository rejected before transfer",lambda:p.authorized_path(auth(repositories=[]),REPO,URL),True)
for label,val in [
    ("automatic multiplexer","https://mirror.ctan.org/systems/texlive/tlnet"),
    ("HTTP","http://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet"),
    ("port",REPO.replace(".edu/",".edu:443/")),("userinfo",REPO.replace("https://","https://x@")),
    ("query",REPO+"?x"),("fragment",REPO+"#x"),("trailing slash",REPO+"/"),
    ("parent path",REPO.replace("/systems/","/../systems/")),
    ("encoded path",REPO.replace("CTAN","%43TAN")),("IPv4","https://127.0.0.1/tlnet"),
    ("invalid DNS label","https://a..b/tlnet"),("noncanonical host case",REPO.replace("mirror","MIRROR")),
]:
    test("reject authorization "+label,lambda val=val:auth(repositories=[val]),True)
test("reject multiple endpoints",lambda:auth(repositories=[REPO,REPO]),True)
test("reject changed freshness threshold",lambda:auth(max_signature_age_seconds=604800),True)
test("reject changed future tolerance",lambda:auth(max_future_seconds=301),True)
test("reject bool release",lambda:auth(release=True),True)
test("reject duplicate JSON keys",lambda:p.decode(b'{"x":1,"x":2}'),True)
test("reject extra authorization field",lambda:auth(extra=0),True)
for path in p.METADATA:
    test("authorize "+path,lambda path=path:yes(p.authorized_path(POL,REPO,REPO+"/"+path)==p.METADATA[path]))
test("authorize package container",lambda:yes(p.authorized_path(POL,REPO,REPO+"/archive/latex.tar.xz")==p.MAX_PACKAGE))
for label,url in [
    ("relative","archive/latex.tar.xz"),("HTTP",URL.replace("https:","http:")),
    ("other host",URL.replace("princeton.edu","example.org")),("same host different path",REPO+"-other/archive/latex.tar.xz"),
    ("parent traversal",REPO+"/archive/../tlpkg/texlive.tlpdb.sha512"),
    ("URL encoding",REPO+"/archive/%2e%2e.tar.xz"),("query",URL+"?x=1"),
    ("fragment",URL+"#x"),("double slash",REPO+"//archive/latex.tar.xz"),
    ("file URL","file:///tmp/latex.tar.xz"),("SSH URL","ssh://example.org/archive/latex.tar.xz"),
    ("shell metacharacters",REPO+"/archive/x;id.tar.xz"),("unqualified installer",REPO+"/install-tl-unx.tar.gz"),
    ("other extension",REPO+"/archive/latex.tar.gz"),("catalogue",REPO+"/tlpkg/texlive-catalogue-only.tlpdb"),
]:
    test("reject URL "+label,lambda url=url:p.authorized_path(POL,REPO,url),True)
test("accepted initial identity",lambda:yes(p.identity(OLD)==OLD))
test("higher revision with later signature",lambda:yes(p.compare(OLD,NEW)==NEW))
test("exact same identity",lambda:yes(p.compare(OLD,OLD)==OLD))
test("same DB resigned later",lambda:p.compare(OLD,{**OLD,"signature_epoch":OLD["signature_epoch"]+1}))
for label,new in [
    ("wrong release",{**NEW,"release":2027}),("zero revision",{**NEW,"revision":0}),
    ("negative revision",{**NEW,"revision":-1}),("revision bool",{**NEW,"revision":True}),
    ("string revision",{**NEW,"revision":"81648"}),("timestamp bool",{**NEW,"signature_epoch":True}),
    ("lower revision",{**NEW,"revision":81646}),("lower signature",{**NEW,"signature_epoch":OLD["signature_epoch"]-1}),
    ("same revision conflict",{**NEW,"revision":OLD["revision"]}),
    ("higher revision equal timestamp",{**NEW,"signature_epoch":OLD["signature_epoch"]}),
    ("higher revision unchanged digest",{**NEW,"database_sha512":OLD["database_sha512"]}),
    ("invalid hash",{**NEW,"database_sha512":"f"*127}),("extra identity field",{**NEW,"extra":True}),
]:
    test("reject "+label,lambda new=new:p.compare(OLD,new),True)
ts=OLD["signature_epoch"]
for label,epoch in [("fresh",NOW),("exact age boundary",ts+p.AGE),("exact skew boundary",ts-p.SKEW)]:
    test(label,lambda epoch=epoch:p.freshness(OLD,0,epoch))
for label,epoch,exp in [("too old",ts+p.AGE+1,0),("too far future",ts-p.SKEW-1,0),
                       ("expired exactly now",NOW,NOW),("expired earlier",NOW,NOW-1),
                       ("invalid expiration",NOW,-1),("clock bool",True,0)]:
    test("reject "+label,lambda epoch=epoch,exp=exp:p.freshness(OLD,exp,epoch),True)
test("unexpired explicit expiration",lambda:p.freshness(OLD,NOW+1,NOW))
record=p.check_observation(POL,REPO,OBS,OLD,NOW)
def validate(**kw):
    fields={"raw":p.canonical(record),"policy":POL,"repository":REPO,"now":NOW,
            "actual_identity":NEW,"expiration":0,"checksum_sha256":"b"*64,"signature_sha256":"c"*64}
    fields.update(kw)
    return p.validate_runtime_record(**fields)
test("matching runtime identity",lambda:yes(validate()==NEW))
for label,params in [
    ("withdrawal",{"policy":auth(repositories=[])}),("other URL",{"repository":"https://other.example/tlnet"}),
    ("database drift",{"actual_identity":{**NEW,"database_sha512":"f"*128}}),
    ("revision drift",{"actual_identity":{**NEW,"revision":81649}}),
    ("signature drift",{"actual_identity":{**NEW,"signature_epoch":NEW["signature_epoch"]+1}}),
    ("signature file drift",{"signature_sha256":"d"*64}),("checksum drift",{"checksum_sha256":"d"*64}),
    ("expiration drift",{"expiration":NOW+1}),("runtime stale",{"now":NEW["signature_epoch"]+p.AGE+1}),
    ("runtime clock regression",{"now":NOW-p.SKEW-1}),
    ("incorrect saved age",{"raw":p.canonical({**record,"signature_age_seconds":1})}),
    ("unknown saved field",{"raw":p.canonical({**record,"extra":True})}),
    ("noncanonical record",{"raw":json.dumps(record).encode()}),
]:
    test("reject runtime "+label,lambda params=params:validate(**params),True)

# All state tests use a newly owned private directory under HOME, never the
# real project state path. No production checkpoint is opened or initialized.
with tempfile.TemporaryDirectory(prefix=".bipp-policy-fixture-",dir=Path.home()) as td:
    d=Path(td)
    # mkdtemp below a setgid HOME may inherit its setgid bit. Normalize only the new fixture.
    d.chmod(0o700)
    sdir=d/"state";sdir.mkdir(mode=0o700)
    EXPECTED_REJECTIONS["reject group-writable state directory"] = (
        f"untrusted directory: {sdir}; uid={os.getuid()}; mode=0770")
    # Prove actual trusted ancestry before any negative state test.
    fd=p.secure_dir(sdir,private=True)
    os.close(fd)
    def store(fn):
        with p.CheckpointStore(sdir) as s: return fn(s)
    test("absent state fails closed",lambda:store(lambda s:s.load()),True)
    test("wrong initial checkpoint rejected",lambda:store(lambda s:s.initialize_from_accepted_evidence(NEW)),True)
    test("explicit accepted initialization",lambda:store(lambda s:s.initialize_from_accepted_evidence(OLD)))
    test("exact initial readback",lambda:yes(store(lambda s:s.load())==OLD))
    state=sdir/p.CheckpointStore.state
    before=state.read_bytes()
    test("reinitialization rejected",lambda:store(lambda s:s.initialize_from_accepted_evidence(OLD)),True)
    test("advance durable floor",lambda:yes(store(lambda s:s.advance(NEW,0,NOW))==NEW))
    after=state.read_bytes()
    test("persist exact new identity",lambda:yes(after!=before and store(lambda s:s.load())==NEW and state.stat().st_mode&0o777==0o600))
    test("reject older snapshot after advancement",lambda:store(lambda s:s.advance(OLD,0,NOW)),True)
    test("reject stale observation before write",lambda:store(lambda s:s.advance(NEW,0,NEW["signature_epoch"]+p.AGE+1)),True)
    test("failed operations preserve new floor bytes",lambda:yes(state.read_bytes()==after))
    test("replay same accepted checkpoint",lambda:yes(store(lambda s:s.advance(NEW,0,NOW))==NEW and state.read_bytes()==after))
    test("no orphan temporary files",lambda:yes(set(x.name for x in sdir.iterdir())=={p.CheckpointStore.state,p.CheckpointStore.lock}))
    def mode():
        state.chmod(0o644)
        try: return store(lambda s:s.load())
        finally: state.chmod(0o600)
    test("reject readable-to-others state",mode,True)
    def altered(data):
        state.write_bytes(data)
        try: return store(lambda s:s.load())
        finally: state.write_bytes(after)
    test("reject invalid state JSON",lambda:altered(b"{"),True)
    test("reject below base floor",lambda:altered(p.canonical({"schema":p.STATE_SCHEMA,"identity":{**OLD,"revision":1}})),True)
    test("reject noncanonical state",lambda:altered(json.dumps({"schema":p.STATE_SCHEMA,"identity":NEW}).encode()),True)
    def special(kind):
        temp=d/"saved";state.rename(temp)
        try:
            if kind=="symlink": state.symlink_to(temp)
            elif kind=="hardlink": os.link(temp,state)
            elif kind=="fifo": os.mkfifo(state,0o600)
            elif kind=="missing": pass
            return store(lambda s:s.load())
        finally:
            if os.path.lexists(state): state.unlink()
            temp.rename(state)
    for kind in ("symlink","hardlink","fifo","missing"):
        test("reject state "+kind,lambda kind=kind:special(kind),True)
    def bad_dir():
        sdir.chmod(0o770)
        try:return store(lambda s:s.load())
        finally:sdir.chmod(0o700)
    test("reject group-writable state directory",bad_dir,True)
    def bad_lock():
        f=sdir/p.CheckpointStore.lock
        f.chmod(0o666)
        try:return store(lambda s:s.load())
        finally:f.chmod(0o600)
    test("reject writable checkpoint lock",bad_lock,True)
    def serialized():
        start=threading.Event();got=threading.Event();done=[]
        def second():
            start.set()
            with p.CheckpointStore(sdir) as q:
                got.set()
                done.append(q.load())
        with p.CheckpointStore(sdir) as q:
            t=threading.Thread(target=second,daemon=True);t.start()
            yes(start.wait(3));yes(not got.wait(.15));yes(q.load()==NEW)
        t.join(3);yes(not t.is_alive() and done==[NEW])
    test("concurrent checkpoint observations serialized by lock",serialized)
    test("no operations outside held lock",lambda:p.CheckpointStore(sdir).load(),True)

    # Host transaction controls: substitute only network/authentication and
    # clock at the explicit test seams. State changes use actual durable I/O.
    old_hash=hashlib.sha256(b"checksum fixture").hexdigest()
    sig_hash=hashlib.sha256(b"signature fixture").hexdigest()
    obs2={**OBS,"identity":{**NEW,"revision":81649,"signature_epoch":1797770010,"database_sha512":"d"*128},
          "checksum_sha256":old_hash,"signature_sha256":sig_hash}
    def transaction(label, obs=obs2, drift=False, clock=True, withdrawn=False):
        cap=d/label;cap.mkdir(mode=0o700)
        originals=p.fetch,p.authenticated_identity,p.synchronized_epoch
        requests=[]
        def fakefetch(policy,repo,url,target):
            requests.append(url)
            content=b"signature fixture" if url.endswith(".asc") else b"checksum fixture" if url.endswith(".sha512") else b"xz fixture"
            if drift and target.name=="repeated-checksum":content=b"changed"
            target.write_bytes(content)
        def fakeauth(*_):return obs
        def faketime():
            if not clock:raise ValueError("unsynchronized fixture clock")
            return NOW
        try:
            p.fetch,p.authenticated_identity,p.synchronized_epoch=fakefetch,fakeauth,faketime
            return p.observe_and_advance(p.CheckpointStore(sdir),auth(repositories=[]) if withdrawn else POL,REPO,cap,d/"unused-key",d/"unused-signer")
        finally:
            p.fetch,p.authenticated_identity,p.synchronized_epoch=originals
            if withdrawn or not clock:yes(not requests)
    test("host rejects withdrawn authorization before transport",lambda:transaction("withdrawn",withdrawn=True),True)
    test("host rejects unestablished clock before transport",lambda:transaction("bad-clock",clock=False),True)
    test("host rejects metadata rollover during capture",lambda:transaction("drift",drift=True),True)
    test("host rejects authenticated rollback before advancement",lambda:transaction("rollback",obs={**OBS,"identity":OLD}),True)
    test("host rejection leaves prior persistent floor unchanged",lambda:yes(state.read_bytes()==after))
    test("host authenticated observation durably advances before return",lambda:yes(transaction("success")["identity"]==obs2["identity"] and store(lambda s:s.load())==obs2["identity"]))
    after=state.read_bytes()
    test("successful host record persisted canonically",lambda:yes(p.decode((d/"success/repository-observation.json").read_bytes())["identity"]==obs2["identity"]))
    test("failed subsequent installation does not lower checkpoint",lambda:yes(store(lambda s:s.load())==obs2["identity"]))

    # Runtime signed-object pin check: a different checksum or signature
    # must never replace the upstream destination. Actual retrieval is
    # substituted only for this fixture.
    destmeta=d/"meta-output";destmeta.write_bytes(b"previous")
    pr=p.fetch; rr=runtime.p.fetch
    goodrec={**record,"checksum_sha256":old_hash,"signature_sha256":sig_hash}
    def runtime_fetch(name,body):
        def fake_fetch(_a,_r,_u,target):target.write_bytes(body)
        try:
            runtime.p.fetch=fake_fetch
            return runtime.verified_fetch(POL,goodrec,REPO+"/tlpkg/"+name,destmeta)
        finally:runtime.p.fetch=rr
    test("runtime rejects changed checksum before publication",lambda:runtime_fetch("texlive.tlpdb.sha512",b"changed"),True)
    test("changed checksum preserves original destination",lambda:yes(destmeta.read_bytes()==b"previous"))
    test("runtime publishes exact checksum pin",lambda:runtime_fetch("texlive.tlpdb.sha512",b"checksum fixture"))
    test("runtime rejects changed signature before publication",lambda:runtime_fetch("texlive.tlpdb.sha512.asc",b"changed"),True)
    test("changed signature preserves previous approved bytes",lambda:yes(destmeta.read_bytes()==b"checksum fixture"))
    test("runtime publishes exact signature pin",lambda:runtime_fetch("texlive.tlpdb.sha512.asc",b"signature fixture"))
    # Exercise actual runtime DB digests (not just record comparison).
    db=d/"runtime-db";body=b"name 00texlive.config\ndepend release/2026\ndepend revision/81648\n"
    db.write_bytes(body);db.chmod(0o600)
    db_id={**NEW,"database_sha512":hashlib.sha512(body).hexdigest()}
    db_record=p.check_observation(POL,REPO,{**OBS,"identity":db_id},OLD,NOW)
    ctx=d/"context";ctx.mkdir(mode=0o700)
    (ctx/"repository-authorization.json").write_bytes(AUTH)
    (ctx/"repository-observation.json").write_bytes(p.canonical(db_record))
    for f in ctx.iterdir():f.chmod(0o600)
    def db_test(rev="81648",change=None,withdraw=False):
        saved=runtime.time.time
        try:
            runtime.time.time=lambda:NOW
            if change is not None:db.write_bytes(change)
            if withdraw:(ctx/"repository-authorization.json").write_bytes(p.canonical(auth(repositories=[])))
            auth2,raw,obj=runtime.context(ctx)
            return runtime.verify_db(raw,auth2,REPO,db,rev)
        finally:
            runtime.time.time=saved
            db.write_bytes(body)
            (ctx/"repository-authorization.json").write_bytes(AUTH)
    test("runtime actual database SHA512 and revision match expectation",db_test)
    test("reject changed runtime database contents",lambda:db_test(change=body+b"changed"),True)
    test("reject different parsed runtime repository revision",lambda:db_test(rev="81649"),True)
    test("reject malformed runtime repository revision",lambda:db_test(rev="81648x"),True)
    test("reject runtime context after authorization revoked",lambda:db_test(withdraw=True),True)
    dest=d/"response"
    def execute(status=200,effective=URL,redirects=0,rc=0,body=b"abc"):
        def fn(cmd,**kw):
            yes(cmd[:2]==["/usr/bin/curl","--disable"] and "--location" not in cmd and "-L" not in cmd
                and cmd[-2:]==["--",URL] and kw["env"]==p.CLEAN and cmd[cmd.index("--noproxy")+1]=="*"
                and cmd[cmd.index("--max-redirs")+1]=="0")
            Path(cmd[cmd.index("--output")+1]).write_bytes(body)
            return SimpleNamespace(returncode=rc,stdout=f"{status}\n{effective}\n{redirects}\n".encode(),stderr=b"")
        return fn
    test("direct mocked transfer publishes body",lambda:yes(p.fetch(POL,REPO,URL,dest,execute=execute())==p.MAX_SMALL and dest.read_bytes()==b"abc"))
    for label,kw in [("302",{"status":302}),("304",{"status":304}),("404",{"status":404,"rc":22}),
                     ("204",{"status":204}),("different effective URL",{"effective":URL+"x"}),
                     ("redirect count",{"redirects":1}),("nonzero exit",{"rc":7}),("empty response",{"body":b""}),
                     ("oversized response",{"body":b"x"*(p.MAX_SMALL+1)})]:
        def failed(kw=kw):
            try: p.fetch(POL,REPO,URL,dest,execute=execute(**kw))
            finally:yes(dest.read_bytes()==b"abc")
        test("reject and do not publish transfer "+label,failed,True)
    def disallowed():
        def never(*_,**__): raise AssertionError("transport reached")
        p.fetch(POL,REPO,"https://evil.example/tlnet/archive/a.tar.xz",dest,execute=never)
    test("unauthorized URL never invokes curl",disallowed,True)
    dest.unlink(); dest.symlink_to(state)
    test("reject symlink destination",lambda:p.fetch(POL,REPO,URL,dest,execute=execute()),True)
    test("state unaffected by destination symlink",lambda:yes(state.read_bytes()==after))
    dest.unlink()
    if not args.local_no_tls:
        # Real loopback HTTPS. Test-only CA and connect-to substitution;
        # the exact production URL and direct policy remain unchanged.
        key=d/"tls.key";crt=d/"tls.crt";host=REPO.split("/")[2]
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN="+host,
                        "-addext","subjectAltName=DNS:"+host,"-keyout",str(key),"-out",str(crt)],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.server.requests.append(self.path)
                self.send_response(self.server.status)
                if self.server.status==302:self.send_header("Location",REPO+"/archive/redirect-target.tar.xz")
                self.send_header("Content-Length","0" if self.server.status==304 else "3")
                self.end_headers()
                if self.server.status!=304:self.wfile.write(b"xyz")
            def log_message(self,*_):pass
        srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(crt,key)
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True);srv.requests=[];srv.status=200
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        def real(cmd,**kw):
            augmented=cmd[:2]+["--cacert",str(crt),"--connect-to",f"{host}:443:127.0.0.1:{srv.server_port}"]+cmd[2:]
            result=subprocess.run(augmented,**kw)
            if result.returncode and srv.status==200: print("# TLS fixture stderr:",result.stderr,flush=True)
            return result
        try:
            test("real certificate-validated TLS fixture HTTP 200",lambda:yes(p.fetch(POL,REPO,URL,dest,execute=real)==p.MAX_SMALL and dest.read_bytes()==b"xyz"))
            for status in (302,304,404):
                srv.status=status
                requests=len(srv.requests)
                test("real HTTPS rejects HTTP "+str(status),lambda:p.fetch(POL,REPO,URL,dest,execute=real),True)
                test("real HTTPS no redirected request or publication "+str(status),lambda:yes(len(srv.requests)==requests+1 and dest.read_bytes()==b"xyz"))
            test("no observed redirect target request",lambda:yes(all("redirect-target" not in x for x in srv.requests)))
        finally:
            srv.shutdown();srv.server_close();thread.join(5)
    else:
        for status in (302,304,404):
            del EXPECTED_REJECTIONS["real HTTPS rejects HTTP "+str(status)]
        print("# Local TLS fixture omitted; not Denali qualification",flush=True)

# Independently exercise the actual patched Perl transport entry points.
# Dispatch to helper is replaced by a no-network observation only in child
# test processes. All unauthorized upstream paths must exit before lookup.
tree=args.tree.resolve()
prefix=["perl","-I"+str(tree/"tlpkg"),"-MTeXLive::TLUtils","-e"]
def perl(code):
    return subprocess.run(prefix+[code],env={**p.CLEAN,"BIPP_TEXLIVE_REQUIRE_VERIFICATION":"1"},
                          stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                          timeout=10,check=False)
r=perl('no warnings "redefine"; *TeXLive::TLUtils::bipp_repository_action=sub { print join("|",@_), "\\n"; 1 }; TeXLive::TLUtils::download_file("'+URL+'","/tmp/private");')
test("strict Perl direct route dispatches to policy helper",lambda:yes(r.returncode==0 and r.stdout==("fetch|"+URL+"|/tmp/private\n").encode()))
for label,code in [
    ("file URL",'download_file("file:///etc/passwd","/tmp/private")'),
    ("SSH URL",'download_file("ssh://host/abc","/tmp/private")'),
    ("HTTP URL",'download_file("http://host/abc","/tmp/private")'),
    ("relative URL",'download_file("archive/a.tar.xz","/tmp/private")'),
    ("pipe output",'download_file("'+URL+'","|")'),
    ("relative destination",'download_file("'+URL+'","relative")'),
    ("persistent download",'setup_persistent_downloads()'),
    ("batch selection",'_batch_downloader()'),
    ("batch command",'_download_files_command()'),
    ("LWP",'_download_file_lwp()'),
    ("fallback downloader",'_download_file_program()'),
    ("auto mirror",'give_ctan_mirror()'),
    ("auto mirror base",'give_ctan_mirror_base()'),
    ("auto mirror query",'query_ctan_mirror()'),
    ("auto curl query",'query_ctan_mirror_curl()'),
    ("auto wget query",'query_ctan_mirror_wget()'),
    ("mirror check",'check_on_working_mirror()'),
    ("local checksum",'download_to_temp_or_file("/etc/passwd")'),
    ("missing context",'bipp_repository_action("authorize","'+REPO+'")'),
]:
    def blocked(code=code):
        q=perl("TeXLive::TLUtils::"+code+";")
        yes(q.returncode!=0 and b"BIPP repository policy:" in q.stdout)
    test("strict Perl rejects "+label,blocked)
def prefetch():
    q=perl('$ENV{TEXLIVE_PREFETCH}="0"; exit defined(TeXLive::TLUtils::prefetch_start())?1:0;')
    yes(q.returncode==0)
test("strict no-prefetch path remains inactive",prefetch)
def prefetch_active():
    q=perl('$ENV{TEXLIVE_PREFETCH}="2"; TeXLive::TLUtils::prefetch_start();')
    yes(q.returncode!=0 and b"BIPP repository policy:" in q.stdout)
test("strict active prefetch rejected",prefetch_active)
# Retain all original labels/order; append targeted ancestry regression cases.
with tempfile.TemporaryDirectory(prefix=".bipp-policy-ancestry-",dir=Path.home()) as td:
    parent=Path(td)
    parent.chmod(0o700)
    branch=parent/"branch"
    branch.mkdir(mode=0o700)
    leaf=branch/"leaf"
    leaf.mkdir(mode=0o700)
    def accepts(path):
        fd=p.secure_dir(path,private=True)
        os.close(fd)
    def rejects(path, reason):
        try:
            accepts(path)
        except (ValueError,OSError) as exc:
            check_rejection(exc,reason)
        else:
            raise AssertionError("unexpected directory acceptance")
    test("trusted private ancestry accepted before negative controls",lambda:accepts(leaf))
    def ancestor_mode(mode):
        branch.chmod(mode)
        try:
            rejects(leaf,f"untrusted directory ancestry: {branch}; uid={os.getuid()}; mode={mode:04o}")
        finally:
            branch.chmod(0o700)
    test("group-writable ancestor rejected at exact component",lambda:ancestor_mode(0o770))
    test("other-writable ancestor rejected at exact component",lambda:ancestor_mode(0o707))
    def private_setgid():
        leaf.chmod(0o2700)
        try:
            rejects(leaf,f"state directory must be owned and mode 0700: {leaf}; uid={os.getuid()}; mode=2700")
        finally:
            leaf.chmod(0o700)
    test("setgid private state leaf rejected for exact mode",private_setgid)
    def inherited_fixture():
        branch.chmod(0o2755)
        try:
            with tempfile.TemporaryDirectory(prefix="inherited-",dir=branch) as name:
                fixture=Path(name)
                fixture.chmod(0o700)
                accepts(fixture)
                yes(fixture.stat().st_mode & 0o7777 == 0o700)
        finally:
            branch.chmod(0o700)
    test("private fixture normalization below setgid parent",inherited_fixture)
    def link_ancestor():
        link=parent/"link"
        link.symlink_to(branch,target_is_directory=True)
        # Linux open(O_DIRECTORY|O_NOFOLLOW) returns ENOTDIR for a symlink.
        rejects(link/"leaf",(NotADirectoryError,errno.ENOTDIR,"link"))
    test("symbolic link ancestor rejected without traversal",link_ancestor)
yes(seen_rejections == set(EXPECTED_REJECTIONS))
print(f"# {len(seen_rejections)} exact negative policy reasons verified")
print(f"1..{n}")
print(f"PASS: {n} repository policy controls; no installer or Docker invocation")
