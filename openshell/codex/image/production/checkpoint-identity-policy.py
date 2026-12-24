"""Existing-floor lease for production, independent of historical reconciliations."""
import contextlib
import copy
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import uuid

SCHEMA = "bipp-production-checkpoint-identity-v1"
FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
STATE = "repository-2026.json"
LOCK = "repository-2026.lock"

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def meta(s, *, directory=False):
    values = dict(device=s.st_dev, inode=s.st_ino, uid=s.st_uid, gid=s.st_gid,
                  mode=stat.S_IMODE(s.st_mode), type=stat.S_IFMT(s.st_mode))
    if not directory:
        values.update(nlink=s.st_nlink, size=s.st_size, mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)
    return values

def environment(fd):
    """Descriptor-bound Btrfs identity; fail closed on any unsupported FS."""
    fs, sub = bytearray(1024), bytearray(504)
    fcntl.ioctl(fd, 0x8400941f, fs, True)
    fcntl.ioctl(fd, 0x81f8943c, sub, True)
    fsid = uuid.UUID(bytes=bytes(fs[16:32]))
    subid = uuid.UUID(bytes=bytes(sub[296:312]))
    tree = struct.unpack_from("<Q", sub, 0)[0]
    need(fsid.int and subid.int and tree >= 5, "missing Btrfs identity")
    mount = re.findall(r"^mnt_id:\s*([0-9]+)$", Path(f"/proc/self/fdinfo/{fd}").read_text(), re.M)
    need(len(mount) == 1, "ambiguous mount identity")
    boot = uuid.UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    need(boot.int, "missing boot identity")
    return {"filesystem_uuid": str(fsid), "subvolume_uuid": str(subid), "subvolume_id": tree,
            "parent_uuid": str(uuid.UUID(bytes=bytes(sub[312:328]))),
            "received_uuid": str(uuid.UUID(bytes=bytes(sub[328:344]))),
            "mount_id": int(mount[0]), "boot_id": str(boot), "kernel_release": os.uname().release}

def state_bytes(p, dfd):
    with contextlib.closing(os.fdopen(os.open(STATE, FLAGS, dir_fd=dfd), "rb", buffering=0)) as f:
        s = os.fstat(f.fileno())
        raw = p.read_fd(f.fileno(), p.MAX_SMALL, (os.getuid(),), mode=0o600)
        need(meta(s) == meta(os.fstat(f.fileno())) == meta(os.stat(STATE, dir_fd=dfd, follow_symlinks=False)),
             "state descriptor changed")
    obj = p.decode(raw)
    need(type(obj) is dict and set(obj) == {"schema", "identity"} and obj["schema"] == p.STATE_SCHEMA
         and raw == p.canonical(obj) and p.compare(p.INITIAL, obj["identity"]) == obj["identity"],
         "invalid canonical state")
    return raw, meta(s), obj["identity"]

def directory_entries(p, dfd):
    """Enumerate a new stream anchored to the leased directory, never its path.

    An existing Btrfs directory stream can omit an atomically replaced entry
    on the first enumeration after publication. Keep the original descriptor
    and lock; obtain a fresh open file description for every inventory check.
    """
    before = meta(os.fstat(dfd), directory=True)
    fresh = os.open(".", p.DIR_FLAGS, dir_fd=dfd)
    try:
        need(meta(os.fstat(fresh), directory=True) == before,
             "fresh checkpoint directory identity differs")
        names = set(os.listdir(fresh))
        need(meta(os.fstat(fresh), directory=True) == meta(os.fstat(dfd), directory=True) == before,
             "checkpoint directory changed during enumeration")
        return names
    finally:
        os.close(fresh)

def snapshot(p, directory, dfd, lfd):
    d = os.fstat(dfd)
    lock = os.fstat(lfd)
    need(stat.S_ISDIR(d.st_mode) and d.st_uid == os.getuid() and stat.S_IMODE(d.st_mode) == 0o700
         and directory_entries(p, dfd) == {STATE, LOCK}, "untrusted checkpoint directory")
    need(stat.S_ISREG(lock.st_mode) and lock.st_uid == os.getuid() and lock.st_nlink == 1
         and stat.S_IMODE(lock.st_mode) == 0o600 and lock.st_size == 0
         and meta(lock) == meta(os.stat(LOCK, dir_fd=dfd, follow_symlinks=False)), "untrusted checkpoint lock")
    persistent = environment(dfd)
    raw, state, identity = state_bytes(p, dfd)
    other = p.secure_dir(directory, private=True)
    try:
        need(meta(os.fstat(other), directory=True) == meta(d, directory=True)
             and environment(other) == persistent, "checkpoint path or filesystem changed")
    finally:
        os.close(other)
    need(directory_entries(p, dfd) == {STATE, LOCK} and environment(dfd) == persistent
         and meta(lock) == meta(os.fstat(lfd)) == meta(os.stat(LOCK, dir_fd=dfd, follow_symlinks=False))
         and state == meta(os.stat(STATE, dir_fd=dfd, follow_symlinks=False)),
         "checkpoint identity changed during read")
    return {"schema": SCHEMA, "path": str(directory), "directory": meta(d, directory=True),
            "persistent": persistent, "lock": meta(lock), "state": state,
            "state_sha256": hashlib.sha256(raw).hexdigest(), "identity": identity}

class Lease:
    def __init__(self, p, directory, expected=None, *, exclusive=False):
        self.p, self.directory, self.expected = p, Path(directory), copy.deepcopy(expected)
        self.exclusive = exclusive
        self.dfd = self.lfd = -1
        self.used = False

    def __enter__(self):
        need(not self.used, "lease reused")
        self.used = True
        self.dfd = self.p.secure_dir(self.directory, private=True)
        try:
            # No O_CREAT, no lock restoration or implicit initialization.
            self.lfd = os.open(LOCK, FLAGS, dir_fd=self.dfd)
            fcntl.flock(self.lfd, (fcntl.LOCK_EX if self.exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            current = snapshot(self.p, self.directory, self.dfd, self.lfd)
            if self.expected is None:
                self.expected = current
            self.check()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def check(self):
        need(self.lfd >= 0 and self.dfd >= 0, "no checkpoint lease")
        actual = snapshot(self.p, self.directory, self.dfd, self.lfd)
        need(self.p.canonical(actual) == self.p.canonical(self.expected), "leased checkpoint changed")
        return actual

    def __exit__(self, *_):
        for attr in ("lfd", "dfd"):
            fd = getattr(self, attr)
            if fd >= 0:
                os.close(fd)
                setattr(self, attr, -1)

def approved(p, path, digest):
    need(re.fullmatch(r"[0-9a-f]{64}", digest), "explicit approval digest required")
    raw = p.read_trusted(Path(path), p.MAX_SMALL, digest)
    obj = p.decode(raw)
    need(type(obj) is dict and obj.get("schema") == SCHEMA and raw == p.canonical(obj),
         "invalid canonical reviewed checkpoint identity")
    return obj

def guarded_store(p, directory, expected, capture):
    """Use the original CheckpointStore publication and authentication methods."""
    class Store(p.CheckpointStore):
        def __init__(self):
            super().__init__(directory)
            self.lease = None
            self.record = None
            self.published = None
            self.used = False

        def __enter__(self):
            need(not self.used, "transaction reused")
            self.used = True
            self.lease = Lease(p, directory, expected, exclusive=True)
            self.lease.__enter__()
            self.fd, self.lockfd = self.lease.dfd, self.lease.lfd
            return self

        def check(self):
            return self.lease.check()

        def load(self):
            self.check()
            return super().load()

        def initialize_from_accepted_evidence(self, *_):
            raise ValueError("initialization forbidden in production transaction")

        def _publish(self, candidate, *, initialize=False):
            need(not initialize and self.record is not None and self.published is None
                 and candidate == self.record["identity"], "unbound publication")
            self.check()
            super()._publish(candidate, initialize=False)
            after = snapshot(p, directory, self.fd, self.lockfd)
            before = self.lease.expected
            need(all(after[k] == before[k] for k in ("schema", "path", "directory", "persistent", "lock"))
                 and after["identity"] == candidate and after["state"]["inode"] != before["state"]["inode"]
                 and all(after["state"][k] == before["state"][k] for k in ("device","uid","gid","mode","type","nlink")),
                 "unexpected checkpoint publication identity")
            self.lease.expected = after

        def advance(self, observed, expiration, now):
            self.check()
            need(self.published is None and self.record is not None and self.record["identity"] == observed
                 and self.record["expiration"] == expiration and self.record["observed_epoch"] == now,
                 "unbound authenticated advancement")
            result = super().advance(observed, expiration, now)
            self.published = self.check()
            need(self.published["identity"] == result, "published checkpoint differs")
            return result

        def __exit__(self, typ, value, tb):
            try:
                if typ is None:
                    need(self.published is not None and self.check() == self.published, "no verified publication")
                    need(p.read_trusted(Path(capture)/"repository-observation.json", p.MAX_SMALL)
                         == p.canonical(self.record), "durable observation record differs")
            finally:
                if self.lease:
                    self.lease.__exit__(typ, value, tb)
                self.fd = self.lockfd = -1
    return Store()

@contextlib.contextmanager
def bind_observation(p, store):
    """Scope the exact accepted policy functions; restore even on failure."""
    fetch, auth, check = p.fetch, p.authenticated_identity, p.check_observation
    def checked_fetch(*a, **kw):
        store.check()
        result = fetch(*a, **kw)
        store.check()
        return result
    def checked_auth(*a, **kw):
        store.check()
        result = auth(*a, **kw)
        store.check()
        return result
    def checked_record(*a, **kw):
        store.check()
        need(store.record is None, "duplicate authenticated observation")
        result = check(*a, **kw)
        store.check()
        store.record = copy.deepcopy(result)
        return result
    try:
        p.fetch, p.authenticated_identity, p.check_observation = checked_fetch, checked_auth, checked_record
        yield
    finally:
        p.fetch, p.authenticated_identity, p.check_observation = fetch, auth, check

class Guard:
    def __init__(self, bridge, directory, record):
        self.bridge, self.p, self.directory = bridge, bridge.p, Path(directory)
        need(type(record) is dict and record.get("schema")==SCHEMA, "explicit reviewed identity required")
        self.record = copy.deepcopy(record)
        self.lease = None
        self.used = False
        self.store = None

    def open(self):
        need(self.lease is None and not self.used, "review lease reused")
        self.lease = Lease(self.p, self.directory, self.record)
        self.lease.__enter__()
        return self.check()

    def check(self):
        need(self.lease is not None, "no shared checkpoint lease")
        return self.lease.check()

    def close(self):
        if self.lease is not None:
            lease, self.lease = self.lease, None
            lease.__exit__(None, None, None)

    def observe(self, directory, capture, repository):
        need(not self.used and Path(directory) == self.directory, "unexpected observation")
        self.check()
        self.used = True
        auth = self.p.authorization(self.p.read_trusted(self.bridge.IMAGE/"repository-authorization.json",
                                                         self.p.MAX_SMALL, self.bridge.AUTH_SHA))
        self.close()
        self.store = guarded_store(self.p, directory, self.record, capture)
        with bind_observation(self.p, self.store):
            result = self.p.observe_and_advance(self.store, auth, repository, capture, self.bridge.KEY, self.bridge.SIGNERS)
        need(self.store.published is not None and result == self.store.record, "no exact observation handoff")
        # The lock transition is not atomic. Exact snapshot equality after
        # reacquisition detects intervening change; nothing restores a floor.
        self.lease = Lease(self.p, self.directory, self.store.published)
        self.lease.__enter__()
        self.check()
        return result
