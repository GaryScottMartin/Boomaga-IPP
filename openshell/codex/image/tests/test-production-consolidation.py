#!/usr/bin/python3
"""Offline tests of the permanent production adapter. No real Docker/network."""
import contextlib
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

IMAGE=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
b=load("consolidated",IMAGE/"production/build-production-image.py")
i=b.identity_policy
n=b.normalization_policy
s=b.preflight_policy
p=load("accepted",IMAGE/"repository-policy.py")
probe=load("probe",IMAGE/"production/pre-install-probe.py")
def digest(raw):return hashlib.sha256(raw).hexdigest()

class Lease(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix=".bipp-67b-",dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)
        # A private test directory can inherit setgid from its parent.
        self.d.chmod(0o700)
        self.state=self.d/i.STATE; self.lock=self.d/i.LOCK
        self.state.write_bytes(p.canonical({"schema":p.STATE_SCHEMA,"identity":p.INITIAL}))
        self.state.chmod(0o600);self.lock.touch(mode=0o600);self.lock.chmod(0o600)
        self.environment={"filesystem_uuid":"fixture-fs","subvolume_uuid":"fixture-sub","boot_id":"fixture-boot"}
        mock=patch.object(i,"environment",side_effect=lambda fd:dict(self.environment))
        mock.start(); self.addCleanup(mock.stop)
        with i.Lease(p,self.d) as lease:self.expected=lease.check()
    def reject(self):
        with self.assertRaises((ValueError,OSError)):
            with i.Lease(p,self.d,self.expected):pass
    def test_exact_read_only(self):
        with i.Lease(p,self.d,self.expected) as l:self.assertEqual(l.check(),self.expected)
    def test_missing_lock(self):self.lock.unlink();self.reject();self.assertFalse(self.lock.exists())
    def test_missing_state(self):self.state.unlink();self.reject()
    def test_extra_entry(self):(self.d/"extra").touch();self.reject()
    def test_mode_lock(self):self.lock.chmod(0o644);self.reject()
    def test_mode_state(self):self.state.chmod(0o644);self.reject()
    def test_mode_directory(self):self.d.chmod(0o755);self.reject()
    def test_nonempty_lock(self):self.lock.write_bytes(b"x");self.reject()
    def test_state_replacement(self):
        raw=self.state.read_bytes();new=self.d/"new";new.write_bytes(raw);new.chmod(0o600);new.replace(self.state);self.reject()
    def test_state_noncanonical(self):self.state.write_bytes(self.state.read_bytes()+b" ");self.reject()
    def test_boot_change(self):self.environment["boot_id"]="another";self.reject()
    def test_filesystem_change(self):self.environment["filesystem_uuid"]="another";self.reject()
    def test_subvolume_change(self):self.environment["subvolume_uuid"]="another";self.reject()
    def test_device_drift(self):self.expected["directory"]["device"]+=1;self.reject()
    def test_symlink(self):
        self.state.unlink();self.state.symlink_to(self.lock);self.reject()
    def test_hardlink(self):
        other=self.d.parent/(self.d.name+"-hardlink")
        try:os.link(self.state,other);self.reject()
        finally:other.unlink(missing_ok=True)
    def test_contested_lock(self):
        with i.Lease(p,self.d,self.expected,exclusive=True):self.reject()
    def test_shared_lease_recheck(self):
        with i.Lease(p,self.d,self.expected) as l:
            self.environment["boot_id"]="changed"
            with self.assertRaises(ValueError):l.check()
    def test_missing_approval(self):
        with self.assertRaises(ValueError):i.Guard(types.SimpleNamespace(p=p),self.d,None)
    def test_unbound_publication(self):
        store=i.guarded_store(p,self.d,self.expected,self.d)
        with self.assertRaises(ValueError):
            with store:store._publish(p.INITIAL)
        self.reject_if_changed()
    def reject_if_changed(self):
        with i.Lease(p,self.d,self.expected) as l:self.assertEqual(l.check(),self.expected)
    def test_transaction_no_record(self):
        with self.assertRaises(ValueError):
            with i.guarded_store(p,self.d,self.expected,self.d):pass
        self.reject_if_changed()
    def publication(self, observed, now):
        with tempfile.TemporaryDirectory(prefix=".bipp-observation-fixture-",dir=Path.home()) as t:
            cap=Path(t); cap.chmod(0o700)
            store=i.guarded_store(p,self.d,self.expected,cap)
            record={"identity":observed,"expiration":0,"observed_epoch":now}
            with store:
                store.record=record
                self.assertEqual(store.advance(observed,0,now),observed)
                (cap/"repository-observation.json").write_bytes(p.canonical(record))
            return store.published
    def test_idempotent_publication(self):
        self.assertEqual(self.publication(p.INITIAL,p.INITIAL["signature_epoch"]),self.expected)
    def test_forward_publication(self):
        observed={**p.INITIAL,"revision":p.INITIAL["revision"]+1,"signature_epoch":p.INITIAL["signature_epoch"]+1,
                  "database_sha512":"f"*128}
        current=self.publication(observed,observed["signature_epoch"])
        self.assertEqual(current["identity"],observed)
        self.assertNotEqual(current["state"]["inode"],self.expected["state"]["inode"])
        with i.Lease(p,self.d,current) as lease:self.assertEqual(lease.check(),current)
        self.reject()
    def test_forward_publication_fresh_enumeration(self):
        original_snapshot=i.snapshot
        original_listdir=os.listdir
        fresh_reads=[]
        def observe(policy,directory,dfd,lfd):
            replaced=self.state.stat().st_ino!=self.expected["state"]["inode"]
            def enumerate_directory(fd):
                if replaced and fd==dfd:
                    # Reproduce Denali's first held-stream enumeration after rename.
                    return [i.LOCK]
                if replaced and isinstance(fd,int) and os.path.samestat(os.fstat(fd),os.fstat(dfd)):
                    fresh_reads.append(fd)
                return original_listdir(fd)
            with patch.object(os,"listdir",side_effect=enumerate_directory):
                return original_snapshot(policy,directory,dfd,lfd)
        observed={**p.INITIAL,"revision":p.INITIAL["revision"]+1,
                  "signature_epoch":p.INITIAL["signature_epoch"]+1,"database_sha512":"f"*128}
        with patch.object(i,"snapshot",side_effect=observe):
            current=self.publication(observed,observed["signature_epoch"])
        self.assertEqual(current["identity"],observed)
        self.assertGreaterEqual(len(fresh_reads),2)
    def test_fresh_enumeration_rejects_hidden_extra(self):
        original_listdir=os.listdir
        with i.Lease(p,self.d,self.expected) as lease:
            (self.d/"extra").touch()
            def stale(fd):
                return [i.STATE,i.LOCK] if fd==lease.dfd else original_listdir(fd)
            with patch.object(os,"listdir",side_effect=stale):
                with self.assertRaisesRegex(ValueError,"untrusted checkpoint directory"):
                    lease.check()
    def test_fresh_enumeration_rejects_wrong_inode(self):
        with i.Lease(p,self.d,self.expected) as lease, tempfile.TemporaryDirectory(dir=Path.home()) as t:
            wrong=os.open(t,p.DIR_FLAGS)
            with patch.object(os,"open",return_value=wrong) as opened:
                with self.assertRaisesRegex(ValueError,"fresh checkpoint directory identity differs"):
                    i.directory_entries(p,lease.dfd)
                opened.assert_called_once_with(".",p.DIR_FLAGS,dir_fd=lease.dfd)
            with self.assertRaises(OSError):os.fstat(wrong)
            self.assertEqual(lease.check(),self.expected)
    def test_fresh_enumeration_rechecks_inventory(self):
        original_open=os.open
        with i.Lease(p,self.d,self.expected) as lease:
            calls=[]
            def drift(name,flags,*args,**kwargs):
                if name=="." and kwargs.get("dir_fd")==lease.dfd:
                    calls.append(name)
                    if len(calls)==2:(self.d/"extra").touch()
                return original_open(name,flags,*args,**kwargs)
            with patch.object(os,"open",side_effect=drift):
                with self.assertRaisesRegex(ValueError,"checkpoint identity changed during read"):
                    lease.check()
            self.assertEqual(len(calls),2)
    def test_reject_rollback(self):
        with self.assertRaises(ValueError):
            self.publication({**p.INITIAL,"revision":p.INITIAL["revision"]-1},p.INITIAL["signature_epoch"])
        self.reject_if_changed()
    def test_reject_freshness(self):
        with self.assertRaises(ValueError):self.publication(p.INITIAL,p.INITIAL["signature_epoch"]+p.AGE+1)
        self.reject_if_changed()
    def test_drift_before_exclusive_lease(self):
        store=i.guarded_store(p,self.d,self.expected,self.d)
        self.environment["boot_id"]="new"
        with self.assertRaises(ValueError):
            with store:pass
    def test_bound_observation_restores(self):
        old=(p.fetch,p.authenticated_identity,p.check_observation)
        store=types.SimpleNamespace(check=lambda:None,record=None)
        with self.assertRaises(RuntimeError):
            with i.bind_observation(p,store):raise RuntimeError()
        self.assertEqual(old,(p.fetch,p.authenticated_identity,p.check_observation))

class Scope(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        d=Path(self.tmp.name)
        self.b=types.SimpleNamespace(run=d,work=d,names={"probe":"owned-probe","verification":"owned-final","installation":"owned-install"},
             tags={"candidate":"example:candidate"},network="owned-net",suffix="abcdefgh",ids={},docker=list(s.DOCKER),
             env={"PATH":"/usr/bin:/bin","LC_ALL":"C","HOME":str(d/"cli-home"),"DOCKER_CONFIG":str(d/"docker-config")})
        self.allowed=s.scope(self.b,{"protected":"sha256:"+"a"*64})
    def test_duplicate_same_release(self):self.assertEqual(s.protected_refs([("one","sha256:"+"a"*64)]*2),{"one":"sha256:"+"a"*64})
    def test_conflicting_release(self):
        with self.assertRaises(ValueError):s.protected_refs([("one","sha256:"+"a"*64),("one","sha256:"+"b"*64)])
    def test_exact_tuple(self):s.admit(self.b,("image","inspect","protected"),120,self.allowed)
    def test_unowned_inspect(self):
        with self.assertRaises(ValueError):s.admit(self.b,("image","inspect","other"),120,self.allowed)
    def test_mutation_commands(self):
        for args in (("start","id"),("image","save","protected"),("container","rm","id"),("buildx","build"),("create","image"),("network","create","x"),("cp","id:/file","-"),("image","tag","x","y")):
            with self.subTest(args=args),self.assertRaises(ValueError):s.admit(self.b,args,120,self.allowed)
    def test_endpoint(self):
        self.b.docker=["docker"]
        with self.assertRaises(ValueError):s.admit(self.b,("image","inspect","protected"),120,self.allowed)
    def test_environment(self):
        self.b.env["DOCKER_HOST"]="tcp://other"
        with self.assertRaises(ValueError):s.admit(self.b,("image","inspect","protected"),120,self.allowed)
    def test_timeout(self):
        with self.assertRaises(ValueError):s.admit(self.b,("image","inspect","protected"),241,self.allowed)
    def test_owned_preflight(self):
        self.b.ids["probe"]="x"
        with self.assertRaises(ValueError):s.empty_own(self.b)
    def test_label_collision(self):
        self.b.d=lambda *a:b"id"
        with self.assertRaises(ValueError):s.empty_own(self.b)
    def test_no_resources(self):
        self.b.d=lambda *a:b""
        s.empty_own(self.b)

class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"save.tar"
        self.tag="example:candidate";self.run="abcdefgh"
        self.cfg={"Labels":{b.LABEL:self.run,b.ROLE:"candidate"},"User":"sandbox","WorkingDir":"/sandbox","Healthcheck":{"Test":["NONE"]}}
        self.layer=b"x"*512
        self.parent=["sha256:"+digest(self.layer),n.EMPTY_DIFF]
    def make(self,extra=True,mutate=None,rogue=False,duplicate=False,hidden=False):
        layers=self.parent+[n.EMPTY_DIFF] if extra else self.parent
        config=json.dumps({"os":"linux","architecture":"amd64","rootfs":{"type":"layers","diff_ids":layers},"config":self.cfg}).encode()
        iid="sha256:"+digest(config)
        record={"Id":iid,"RepoTags":[self.tag],"Os":"linux","Architecture":"amd64","Config":self.cfg,"RootFS":{"Layers":layers}}
        names=["blobs/sha256/"+x[7:] for x in layers]
        cn="blobs/sha256/"+iid[7:]
        files={"manifest.json":json.dumps([{"RepoTags":[self.tag],"Config":cn,"Layers":names}]).encode(),
               cn:config,names[0]:self.layer,names[1]:n.EMPTY}
        if mutate:mutate(files,record)
        if rogue:files["unreferenced"]=b"x"
        with tarfile.open(self.path,"w") as t:
            for name,raw in files.items():
                item=tarfile.TarInfo(name);item.size=len(raw);t.addfile(item,io.BytesIO(raw))
            if duplicate:
                item=tarfile.TarInfo("manifest.json");item.size=1;t.addfile(item,io.BytesIO(b"x"))
        if hidden:
            with self.path.open("ab") as f:f.write(b"x"*512)
        self.path.chmod(0o444)
        return record,iid
    def audit(self,**kw):
        record,iid=self.make(**kw);return n.audit_save(self.path,record,iid,self.tag,self.run,self.parent)
    def test_exact(self):self.assertEqual(self.audit(extra=False)["qualification"],"exact")
    def test_audited_empty(self):
        report=self.audit();self.assertTrue(report["empty_layer_verified"]);self.assertEqual(report["unique_layer_references"],2)
    def test_repeated_positions(self):self.assertEqual(self.audit()["verified_blobs"][1]["positions"],[2,3])
    def test_wrong_empty(self):
        with self.assertRaises(ValueError):self.audit(mutate=lambda f,r:f.update({"blobs/sha256/"+n.EMPTY_DIFF[7:]:b"x"*1024}))
    def test_rogue_member(self):
        with self.assertRaises(ValueError):self.audit(rogue=True)
    def test_duplicate_member(self):
        with self.assertRaises(ValueError):self.audit(duplicate=True)
    def test_hidden_archive(self):
        with self.assertRaises(ValueError):self.audit(hidden=True)
    def test_wrong_prefix(self):
        with self.assertRaises(ValueError):self.audit(mutate=lambda f,r:r["RootFS"]["Layers"].reverse())
    def test_writable_archive(self):
        self.make();self.path.chmod(0o600)
        with self.assertRaises(ValueError):n.archive_identity(self.path)
    def test_symlink_archive(self):
        self.make();link=self.path.with_name("link");link.symlink_to(self.path)
        with self.assertRaises(OSError):n.archive_identity(link)
    def test_wrong_config(self):
        with self.assertRaises(ValueError):self.audit(mutate=lambda f,r:r["Config"].update({"User":"root"}))
    def test_empty_exact(self):n.exact_empty(bytes(1024))
    def test_empty_padded(self):
        with self.assertRaises(ValueError):n.exact_empty(bytes(2048))
    def test_extra_nonempty(self):
        with self.assertRaises(ValueError):n.lineage(self.parent,self.parent+[self.parent[0]])
    def test_missing_prefix(self):
        with self.assertRaises(ValueError):n.lineage(self.parent,self.parent[1:])

class Controller(unittest.TestCase):
    def test_control_prefix(self):
        raw=(IMAGE/"production/CONTROLLED.sha256").read_bytes()
        pin="a"*64
        self.assertEqual(len(probe.parse_controls(raw+(pin+"  repository-observation.json\n").encode(),pin)),22)
    def test_control_prefix_changed(self):
        with self.assertRaises(ValueError):probe.parse_controls(b"bad\n"+b"a"*64+b"  repository-observation.json\n","a"*64)
    def probe_record(self):
        control,observation="a"*64,"b"*64
        args=[control,observation,"c"*64,"d"*64,"0.179.0","1.100.1"]
        raw=(f"Runtime control manifest SHA-256: {control}\nRepository observation SHA-256: {observation}\n"
             "PASS: 22 controlled files and exact qualification helpers\n"
             "PASS: inherited font manifest, exact root-owned font tree and thirteen public TeX wrappers\n"
             "PASS: effective isolated temporary execution policy\nPASS: Codex 0.179.0; Rust and Cargo 1.100.1\n"
             "PASS: RI-DD-56 independent offline pre-install readback; no installer invoked\n").encode()
        return raw,args
    def test_exact_probe(self):
        raw,args=self.probe_record();self.assertEqual(b.validate_probe_report(raw,args)["runtime_sha256"],digest(raw))
    def test_bad_probe(self):
        raw,args=self.probe_record()
        for bad in (raw+b"extra\n",raw.replace(b"1.100.1",b"1.100.2"),raw.replace(b"exact root-owned",b"root-owned"),raw[:-1]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):b.validate_probe_report(bad,args)
    def test_pins(self):
        for name,pin in (("qualified/runtime-execution-policy.py",b.GUARD_SHA),("verify-production-image.py",b.PRODUCTION_SHA),("pre-install-probe.py",b.PROBE_SHA),("checkpoint-identity-policy.py",b.IDENTITY_SHA),("repository-checkpoint.py",b.CHECKPOINT_SHA)):
            self.assertEqual(digest(b.pinned_bytes(IMAGE/"production"/name,pin)),pin)
    def test_wrong_pin(self):
        with self.assertRaises(ValueError):b.pinned_bytes(IMAGE/"production/pre-install-probe.py","0"*64)
    def test_guard_pin(self):
        self.assertIn(b.VERIFIER_SHA,(IMAGE/"production/qualified/runtime-execution-policy.py").read_text())
        self.assertIn(b.GUARD_SHA,(IMAGE/"production/verify-production-image.py").read_text())
    def test_gate_order(self):
        x=b.Build.__new__(b.Build);x.gates=[];x.check_gate=lambda:None
        with self.assertRaises(ValueError):
            with x.gate("installation"):self.fail()
        self.assertEqual(x.gates,[])
    def test_gate_failure_no_advance(self):
        x=b.Build.__new__(b.Build);x.gates=[];x.check_gate=lambda:None
        with self.assertRaises(RuntimeError):
            with x.gate("observation"):raise RuntimeError()
        self.assertEqual(x.gates,[])
    def test_preflight_cannot_create(self):
        x=b.Build.__new__(b.Build);x.readonly_scope=frozenset();x.gates=[]
        with self.assertRaises(ValueError):x.create_network()
    def test_install_without_probe(self):
        x=b.Build.__new__(b.Build);x.readonly_scope=None;x.gates=["observation","foundation"]
        with self.assertRaises(ValueError):x.create_network()
    def test_unbound_verification(self):
        x=b.Build.__new__(b.Build)
        with self.assertRaises(ValueError):x.execute("verification","iid",180)
    def test_empty_diff(self):self.assertEqual(b.verification_policy.records(b""),())
    def test_init_triplet(self):
        raw=b"C /usr\nC /usr/sbin\nA /usr/sbin/docker-init\n"
        self.assertEqual(len(b.verification_policy.records(raw)),3)
    def test_partial_init_triplet(self):
        with self.assertRaises(ValueError):b.verification_policy.records(b"C /usr\n")
    def test_extra_init_path(self):
        with self.assertRaises(ValueError):b.verification_policy.records(b"C /usr\nC /usr/sbin\nA /usr/sbin/docker-init\nA /tmp/file\n")
    def test_duplicate_init_path(self):
        with self.assertRaises(ValueError):b.verification_policy.records(b"C /usr\nC /usr/sbin\nA /usr/sbin/docker-init\nC /usr\n")
    def test_probe_restore_failure(self):
        with tempfile.TemporaryDirectory() as t:
            x=b.Build.__new__(b.Build);x.run=Path(t);x.ids={};x.names={"probe":"probe","verification":"final"}
            x.codex="0.179.0";x.rust="1.100.1";x.save_ids=lambda:None
            old=b.v.VERIFY_CMD
            def fail(*_):
                self.assertEqual(x.names["verification"],"probe")
                self.assertEqual(b.v.VERIFY_CMD,["probe command"])
                raise RuntimeError("fixture failure")
            x.create_container=fail
            with patch.object(b,"probe_arguments",return_value=["probe command"]),self.assertRaises(RuntimeError):
                x.probe("iid",Path(t))
            self.assertEqual(x.names["verification"],"final");self.assertEqual(b.v.VERIFY_CMD,old)
    def test_gate_postcondition_failure(self):
        x=b.Build.__new__(b.Build);x.gates=[]
        calls=iter([None,ValueError("fixture drift")])
        def check():
            result=next(calls)
            if result:raise result
        x.check_gate=check
        with self.assertRaises(ValueError):
            with x.gate("observation"):pass
        self.assertEqual(x.gates,[])
    def test_preflight_scope_escape(self):
        x=b.Build.__new__(b.Build);x.preflight_only=True;x.readonly_scope=None
        with patch.object(b.preflight_policy,"environment"),self.assertRaises(ValueError):
            x.d("image","inspect","unscoped")
    def test_readback(self):
        raw=b"abc";buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode="w") as t:
            item=tarfile.TarInfo("guard.py");item.size=len(raw);item.mode=0o644;t.addfile(item,io.BytesIO(raw))
        self.assertEqual(b.readback_member(buf.getvalue(),"guard.py",digest(raw))["bytes"],3)
        with self.assertRaises(ValueError):b.readback_member(buf.getvalue(),"guard.py","b"*64)

if __name__=="__main__":unittest.main(verbosity=2)
