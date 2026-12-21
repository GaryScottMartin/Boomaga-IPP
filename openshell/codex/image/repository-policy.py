#!/usr/bin/python3
"""RI-DD-57/58 policy primitives. Do not run an installer or mutate Docker."""
import contextlib
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile
import time
import sys

HERE = Path(__file__).resolve().parent
KEY_SHA = "2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877"
SIGNERS_SHA = "0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa"
INITIAL = {
    "release": 2026,
    "revision": 81647,
    "signature_epoch": 1797727783,
    "database_sha512": "a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c",
}
AUTH_SCHEMA = "bipp-texlive-repository-authorization-v1"
STATE_SCHEMA = "bipp-texlive-repository-checkpoint-v1"
RUN_SCHEMA = "bipp-texlive-repository-observation-v1"
AGE = 72 * 3600
SKEW = 300
MAX_SMALL = 65536
MAX_DB = 256 * 1024**2
MAX_XZ = 64 * 1024**2
MAX_PACKAGE = 1024**3
CLEAN = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
HEX = re.compile(r"[0-9a-f]{128}")
SHA256 = re.compile(r"[0-9a-f]{64}")
# Canonical endpoint grammar: DNS hostname, no aliases, credentials, port,
# percent escapes, query, fragment, path adjustments or implicit redirects.
ENDPOINT = re.compile(r"https://[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?/(?:[A-Za-z0-9._-]+/)*tlnet")
ARCHIVE = re.compile(r"archive/[A-Za-z0-9][A-Za-z0-9._+-]{0,200}\.tar\.xz")
METADATA = {
    "tlpkg/texlive.tlpdb.sha512": MAX_SMALL,
    "tlpkg/texlive.tlpdb.sha512.asc": MAX_SMALL,
    "tlpkg/texlive.tlpdb.xz": MAX_XZ,
    "tlpkg/texlive.tlpdb": MAX_DB,
}
def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")

def decode(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_SMALL, "invalid JSON size")
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, "duplicate JSON key: " + k)
            result[k] = v
        return result
    return json.loads(raw.decode("ascii"), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid JSON constant")))

def integer(value, minimum, maximum=2**63-1):
    return type(value) is int and minimum <= value <= maximum

def endpoint(value):
    if type(value) is not str or not ENDPOINT.fullmatch(value):
        return False
    host, path = value[8:].split("/", 1)
    return (len(host) <= 253 and "." in host and
            all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", p)
                for p in host.split(".")) and
            all(p not in (".", "..") and len(p) <= 255 for p in path.split("/")) and
            host != "mirror.ctan.org" and not re.fullmatch(r"[0-9.]+", host))

def authorization(raw):
    a = decode(raw)
    need(type(a) is dict and set(a) == {
        "schema", "release", "repositories", "max_signature_age_seconds", "max_future_seconds"
    }, "invalid authorization schema")
    need(a["schema"] == AUTH_SCHEMA and type(a["release"]) is int and a["release"] == INITIAL["release"]
         and type(a["max_signature_age_seconds"]) is int and a["max_signature_age_seconds"] == AGE
         and type(a["max_future_seconds"]) is int and a["max_future_seconds"] == SKEW,
         "unaccepted authorization parameters")
    repos = a["repositories"]
    # Empty list is a valid revocation configuration, authorizes nothing.
    need(type(repos) is list and len(repos) <= 1 and all(endpoint(x) for x in repos),
         "invalid authorized direct repository inventory")
    return a

def identity(x):
    need(type(x) is dict and set(x) == set(INITIAL), "invalid repository identity schema")
    need(type(x["release"]) is int and x["release"] == INITIAL["release"], "unaccepted repository release")
    need(integer(x["revision"], 1) and integer(x["signature_epoch"], 1), "invalid revision or signature time")
    need(type(x["database_sha512"]) is str and HEX.fullmatch(x["database_sha512"]), "invalid database digest")
    return dict(x)

def compare(previous, observed):
    old, new = identity(previous), identity(observed)
    need(new["revision"] >= old["revision"], "repository revision rollback")
    need(new["signature_epoch"] >= old["signature_epoch"], "repository signature time rollback")
    if new["revision"] == old["revision"]:
        need(new["database_sha512"] == old["database_sha512"], "same revision has conflicting database digest")
    else:
        need(new["signature_epoch"] > old["signature_epoch"], "higher revision without later signature")
        need(new["database_sha512"] != old["database_sha512"], "higher revision with unchanged database digest")
    return new

def freshness(observed, expiration, now):
    x = identity(observed)
    need(integer(now, 1) and integer(expiration, 0), "invalid clock or expiration")
    need(not expiration or (expiration > x["signature_epoch"] and expiration > now), "expired repository signature")
    age = now - x["signature_epoch"]
    need(-SKEW <= age <= AGE, "repository signature outside accepted freshness window")
    return age

def authorized_path(policy, repository, url):
    # All callers pass the explicit selected repository. No concatenation
    # from untrusted relative URLs, including encoded separators.
    need(repository in policy["repositories"] and endpoint(repository), "repository is not authorized")
    need(type(url) is str and url.startswith(repository + "/"), "URL escapes authorized repository")
    path = url[len(repository)+1:]
    if path in METADATA:
        return METADATA[path]
    need(ARCHIVE.fullmatch(path) and ".." not in path.split("/"), "unauthorized repository resource path")
    return MAX_PACKAGE

def check_transfer(raw, url):
    need(raw == ("200\n" + url + "\n0\n").encode("ascii"), "direct HTTP 200 with exact URL and zero redirects required")

def read_fd(fd, limit, uid, *, mode=None):
    s = os.fstat(fd)
    need(stat.S_ISREG(s.st_mode) and s.st_uid in uid and s.st_nlink == 1
         and not s.st_mode & 0o7022 and (mode is None or stat.S_IMODE(s.st_mode) == mode)
         and 0 < s.st_size <= limit, "untrusted file metadata")
    data = bytearray()
    while len(data) <= limit:
        b = os.read(fd, min(65536, limit+1-len(data)))
        if not b:
            break
        data.extend(b)
    after = os.fstat(fd)
    need(len(data) == s.st_size <= limit and
         (s.st_dev,s.st_ino,s.st_size,s.st_mode,s.st_uid,s.st_nlink,s.st_mtime_ns,s.st_ctime_ns) ==
         (after.st_dev,after.st_ino,after.st_size,after.st_mode,after.st_uid,after.st_nlink,after.st_mtime_ns,after.st_ctime_ns),
         "file changed while reading")
    return bytes(data)

def secure_dir(path, *, private=False, allow_root_tmp=False):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute canonical directory required")
    uid = os.getuid()
    fd = os.open("/", DIR_FLAGS)
    try:
        traversed = Path("/")
        for part in path.parts[1:]:
            s = os.fstat(fd)
            sticky_tmp = (allow_root_tmp and uid == 0 and traversed == Path("/tmp")
                          and s.st_uid == 0 and bool(s.st_mode & stat.S_ISVTX))
            need(s.st_uid in (0, uid) and (not s.st_mode & 0o022 or sticky_tmp),
                 f"untrusted directory ancestry: {traversed}; uid={s.st_uid}; mode={stat.S_IMODE(s.st_mode):04o}")
            child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
            traversed /= part
        s = os.fstat(fd)
        need(s.st_uid in (0, uid) and not s.st_mode & 0o022,
             f"untrusted directory: {traversed}; uid={s.st_uid}; mode={stat.S_IMODE(s.st_mode):04o}")
        if private:
            need(s.st_uid == uid and stat.S_IMODE(s.st_mode) == 0o700,
                 f"state directory must be owned and mode 0700: {traversed}; uid={s.st_uid}; mode={stat.S_IMODE(s.st_mode):04o}")
        return fd
    except BaseException:
        os.close(fd)
        raise

def read_trusted(path, limit, pin=None):
    path = Path(path)
    fd = secure_dir(path.parent)
    try:
        with contextlib.closing(os.fdopen(os.open(path.name, FILE_FLAGS, dir_fd=fd), "rb", buffering=0)) as stream:
            data = read_fd(stream.fileno(), limit, (0, os.getuid()))
        if pin is not None:
            need(hashlib.sha256(data).hexdigest() == pin, "trusted input digest mismatch")
        return data
    finally:
        os.close(fd)

class CheckpointStore:
    """Trusted-host persistent floor; directory provisioned explicitly.

    No implicit creation/recovery. Caller must hold the lock across live
    observation authentication and durable advancement. A compromised host
    account/filesystem is outside this trust boundary.
    """
    state = "repository-2026.json"
    lock = "repository-2026.lock"
    def __init__(self, directory):
        self.directory = Path(directory)
        self.fd = -1
        self.lockfd = -1

    def __enter__(self):
        self.fd = secure_dir(self.directory, private=True)
        try:
            self.lockfd = os.open(self.lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW |
                                  os.O_NONBLOCK | os.O_CLOEXEC, 0o600, dir_fd=self.fd)
            s = os.fstat(self.lockfd)
            need(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_nlink == 1
                 and stat.S_IMODE(s.st_mode) == 0o600 and s.st_size == 0, "untrusted checkpoint lock")
            fcntl.flock(self.lockfd, fcntl.LOCK_EX)
            s2 = os.stat(self.lock, dir_fd=self.fd, follow_symlinks=False)
            need((s2.st_dev,s2.st_ino) == (s.st_dev,s.st_ino), "checkpoint lock identity changed")
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def __exit__(self, *_):
        if self.lockfd >= 0:
            os.close(self.lockfd)
            self.lockfd = -1
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    def held(self):
        need(self.fd >= 0 and self.lockfd >= 0, "checkpoint lock not held")

    def load(self):
        self.held()
        fd = os.open(self.state, FILE_FLAGS, dir_fd=self.fd)
        try:
            raw = read_fd(fd, MAX_SMALL, (os.getuid(),), mode=0o600)
        finally:
            os.close(fd)
        obj = decode(raw)
        need(type(obj) is dict and set(obj) == {"schema","identity"} and obj["schema"] == STATE_SCHEMA
             and raw == canonical(obj), "malformed checkpoint")
        return compare(INITIAL, obj["identity"])

    def _publish(self, candidate, *, initialize=False):
        self.held()
        data = canonical({"schema": STATE_SCHEMA,"identity":identity(candidate)})
        name = ".checkpoint-" + secrets.token_hex(16)
        nfd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                      os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=self.fd)
        try:
            with os.fdopen(nfd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if initialize:
                # Atomic no-replace publication, never overwrite an existing floor.
                os.link(name, self.state, src_dir_fd=self.fd, dst_dir_fd=self.fd, follow_symlinks=False)
                os.unlink(name, dir_fd=self.fd)
            else:
                os.replace(name,self.state,src_dir_fd=self.fd,dst_dir_fd=self.fd)
            os.fsync(self.fd)
        finally:
            try:
                os.unlink(name, dir_fd=self.fd)
            except FileNotFoundError:
                pass

    def initialize_from_accepted_evidence(self, verified_initial):
        need(identity(verified_initial) == INITIAL, "initial checkpoint must match accepted reconnaissance")
        self._publish(INITIAL, initialize=True)
        need(self.load() == INITIAL, "initial checkpoint readback differs")

    def advance(self, observed, expiration, now):
        old = self.load()
        new = compare(old,observed)
        freshness(new,expiration,now)
        if new != old:
            self._publish(new)
        need(self.load() == new, "checkpoint readback differs")
        return new

def transfer_command(url, destination, limit):
    return ["/usr/bin/curl", "--disable", "--silent", "--show-error", "--fail",
            "--proto", "=https", "--proto-redir", "=https", "--tlsv1.2",
            "--noproxy", "*", "--globoff", "--max-redirs", "0",
            "--connect-timeout", "30", "--max-time", "300", "--max-filesize", str(limit),
            "--output", str(destination), "--write-out", "%{response_code}\\n%{url_effective}\\n%{num_redirects}\\n",
            "--", url]

def fetch(policy, repository, url, destination, *, execute=subprocess.run):
    limit = authorized_path(policy,repository,url)
    destination = Path(destination)
    # Destination and private temporary directory are supplied by trusted
    # controller; never publish a non-200 or partial object.
    need(destination.is_absolute() and destination.name not in ("", ".", ".."), "absolute download destination required")
    with tempfile.TemporaryDirectory(prefix=".bipp-transfer-",dir=destination.parent) as tmp:
        body = Path(tmp)/"body"
        p = execute(transfer_command(url,body,limit), env=CLEAN, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=330, check=False)
        need(p.returncode == 0, "repository transfer failed")
        check_transfer(p.stdout,url)
        st = body.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1 and
             0 < st.st_size <= limit, "invalid bounded repository response")
        # No symlink traversal at the leaf. Caller uses private fresh
        # destination or an upstream private temp file, never shared paths.
        if os.path.lexists(destination):
            old = destination.lstat()
            need(stat.S_ISREG(old.st_mode) and old.st_uid == os.getuid()
                 and old.st_nlink == 1 and not old.st_mode & 0o7022, "untrusted download destination")
        body.chmod(0o600)
        os.replace(body,destination)
    return limit

def load_inspector():
    spec = importlib.util.spec_from_file_location("bipp_repository_metadata", HERE/"inspect-repository-metadata.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def authenticated_identity(capture, keyfile, signerfile):
    """Verify exact downloaded metadata; capture must be a private snapshot.

    GnuPG uses only the pinned key and a private home; compare both signer
    fingerprints, then parse only the authenticated uncompressed database.
    No caller-supplied recorded VALIDSIG is accepted.
    """
    cap = Path(capture)
    key = read_trusted(keyfile, MAX_SMALL, KEY_SHA)
    signers = read_trusted(signerfile, MAX_SMALL, SIGNERS_SHA)
    inspector = load_inspector()
    with tempfile.TemporaryDirectory(prefix="bipp-repository-verify-") as tmp:
        work = Path(tmp)
        gnupg = work/"gnupg"
        gnupg.mkdir(mode=0o700)
        (work/"key.gpg").write_bytes(key)
        # capture is caller-owned private, copied before use; no reopening
        # the original received archive during cryptographic verification.
        for name,limit in (("texlive.tlpdb.sha512",MAX_SMALL),("texlive.tlpdb.sha512.asc",MAX_SMALL),
                           ("texlive.tlpdb.xz",MAX_XZ)):
            with os.fdopen(os.open(cap/name,FILE_FLAGS),"rb") as f:
                (work/name).write_bytes(read_fd(f.fileno(),limit,(os.getuid(),)))
        env={**CLEAN,"HOME":str(work),"GNUPGHOME":str(gnupg)}
        cmd=["/usr/bin/gpg","--no-options","--batch","--no-auto-key-retrieve","--no-auto-key-import"]
        try:
            subprocess.run(cmd+["--import",str(work/"key.gpg")],env=env,stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True)
            p=subprocess.run(cmd+["--status-fd","1","--verify",str(work/"texlive.tlpdb.sha512.asc"),
                                  str(work/"texlive.tlpdb.sha512")],env=env,stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True)
            sig=inspector.signature(p.stdout,signers)
            need(sig["hash_algorithm"] in ("8","9","10","11"), "unaccepted signature hash algorithm")
            digest,label=inspector.signed_checksum((work/"texlive.tlpdb.sha512").read_bytes())
            need(label=="texlive.tlpdb","unaccepted signed database label")
            db=work/"texlive.tlpdb"
            inspector.unpack_verified(work/"texlive.tlpdb.xz",db,digest)
            rec=inspector.config_records(db)
            rev=rec["config_revision_dependencies"]
            need(len(rev)==1 and re.fullmatch(r"[1-9][0-9]{0,18}",rev[0]), "expected exactly one numeric repository revision")
            ident=identity({"release":int(rec["release"]), "revision":int(rev[0]),
                            "signature_epoch":sig["signature_created_epoch"],"database_sha512":digest})
            return {"identity":ident,"expiration":sig["signature_expiration_epoch"],
                    "checksum_sha256":hashlib.sha256((work/"texlive.tlpdb.sha512").read_bytes()).hexdigest(),
                    "signature_sha256":hashlib.sha256((work/"texlive.tlpdb.sha512.asc").read_bytes()).hexdigest()}
        finally:
            subprocess.run(["/usr/bin/gpgconf","--homedir",str(gnupg),"--kill","all"],env=env,
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                           timeout=30,check=True)

def check_observation(policy, repository, observation, checkpoint, now):
    need(repository in policy["repositories"] and endpoint(repository), "repository is not authorized")
    need(type(observation) is dict and set(observation)=={"identity","expiration","checksum_sha256","signature_sha256"},
         "invalid authenticated observation")
    for k in ("checksum_sha256","signature_sha256"):
        need(type(observation[k]) is str and SHA256.fullmatch(observation[k]), "invalid metadata file digest")
    new=compare(checkpoint,observation["identity"])
    age=freshness(new,observation["expiration"],now)
    return {"schema":RUN_SCHEMA, "repository":repository, "identity":new,
            "expiration":observation["expiration"],"observed_epoch":now,
            "checksum_sha256":observation["checksum_sha256"],"signature_sha256":observation["signature_sha256"],
            "signature_age_seconds":age}

def synchronized_epoch():
    """Fail closed when the host does not attest synchronization."""
    p=subprocess.run(["/usr/bin/timedatectl","show","--property=NTPSynchronized","--value"],
                     env=CLEAN,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     timeout=10,check=True)
    need(p.stdout==b"yes\n", "host clock synchronization not established")
    return int(time.time())

def observe_and_advance(store, policy, repository, capture, keyfile, signerfile):
    """Future production controller entry point; no Docker operations.

    The caller must provide a new owner-only private evidence directory
    and a store explicitly initialized from sealed accepted evidence.
    The returned record must be provisioned immutably in the new runtime.
    """
    need(repository in policy["repositories"] and endpoint(repository), "repository is not authorized")
    fd=secure_dir(capture,private=True)
    try:
        need(not os.listdir(fd),"new empty observation directory required")
    finally:
        os.close(fd)
    cap=Path(capture)
    with store:
        previous=store.load()
        start=synchronized_epoch()
        # Exact authenticated metadata, checked for repository rollover
        # during capture. No post-check redirects or fallback endpoints.
        names=("texlive.tlpdb.sha512","texlive.tlpdb.sha512.asc","texlive.tlpdb.xz")
        for name in names:
            fetch(policy,repository,repository+"/tlpkg/"+name,cap/name)
        for name,target in zip(names[:2],("repeated-checksum","repeated-signature")):
            fetch(policy,repository,repository+"/tlpkg/"+name,cap/target)
            need((cap/name).read_bytes()==(cap/target).read_bytes(),"metadata changed during authenticated observation")
        obs=authenticated_identity(cap,keyfile,signerfile)
        now=synchronized_epoch()
        need(now>=start,"host clock regressed during observation")
        record=check_observation(policy,repository,obs,previous,now)
        store.advance(obs["identity"],obs["expiration"],now)
        # Advance before returning any runnable expectation. A later
        # failure, including evidence publication, never rolls the floor back.
        with (cap/"repository-observation.json").open("xb") as f:
            f.write(canonical(record))
            f.flush()
            os.fsync(f.fileno())
        fd=secure_dir(cap,private=True)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return record

def validate_runtime_record(raw, policy, repository, now, actual_identity, expiration, checksum_sha256, signature_sha256):
    """Reconcile immutable host expectation with independently verified runtime metadata.

    The actual identity and timestamps must come from the runtime's GnuPG
    and verified DB, never solely from this expectation. Check before
    planning or downloading packages, and again at the installation gate.
    """
    record=decode(raw)
    keys={"schema","repository","identity","expiration","observed_epoch","checksum_sha256","signature_sha256","signature_age_seconds"}
    need(type(record) is dict and set(record)==keys and record["schema"]==RUN_SCHEMA
         and raw==canonical(record), "invalid canonical host observation")
    need(record["repository"]==repository and repository in policy["repositories"] and endpoint(repository),
         "runtime repository differs or is withdrawn")
    need(integer(record["observed_epoch"],1) and integer(now,1) and now>=record["observed_epoch"]-SKEW,
         "host or runtime clock regressed")
    expected=identity(record["identity"])
    need(compare(INITIAL,expected)==expected, "runtime observation below accepted floor")
    need(freshness(expected,record["expiration"],record["observed_epoch"])==record["signature_age_seconds"]
         and type(record["signature_age_seconds"]) is int, "inconsistent host observation freshness")
    need(identity(actual_identity)==expected and type(expiration) is int and expiration==record["expiration"],
         "runtime authenticated metadata differs from host observation")
    for actual, name in ((checksum_sha256,"checksum_sha256"),(signature_sha256,"signature_sha256")):
        need(type(actual) is str and SHA256.fullmatch(actual) and actual==record[name], "runtime signed object differs: "+name)
    freshness(expected,expiration,now)
    return expected
