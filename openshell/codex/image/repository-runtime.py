#!/usr/bin/python3
"""Production integration helper for private root-owned runtime snapshots.

No standalone installer invocation; intended to be provisioned and pinned
by the consolidated bootstrap before use. Any nonzero status is fatal.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import stat
import re
import sys
import time

HERE=Path(__file__).resolve().parent
def module():
    spec=importlib.util.spec_from_file_location("bipp_repository_policy",HERE/"repository-policy.py")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
p=module()

def context(directory):
    fd=p.secure_dir(directory,private=True,allow_root_tmp=True)
    try:
        for name in ("repository-authorization.json","repository-observation.json"):
            f=os.open(name,p.FILE_FLAGS,dir_fd=fd)
            try:
                data=p.read_fd(f,p.MAX_SMALL,(os.getuid(),),mode=0o600)
            finally:
                os.close(f)
            if name=="repository-authorization.json":
                auth=p.authorization(data)
            else:
                record=data
        obj=p.decode(record)
        p.need(type(obj) is dict,"invalid runtime observation")
        # Structural/age check of host expectation. Actual digest and
        # signature file pins are checked on downloads and DB at the gate.
        repo=obj.get("repository")
        p.validate_runtime_record(record,auth,repo,int(time.time()),
                                  obj.get("identity"),obj.get("expiration"),
                                  obj.get("checksum_sha256"),obj.get("signature_sha256"))
        return auth,record,obj
    finally:
        os.close(fd)

def verify_db(record,auth,repository,dbfile,revision):
    # Called only after upstream TLPDB's existing signer verification.
    obj=p.decode(record)
    p.need(type(revision) is str and re.fullmatch(r"[1-9][0-9]{0,18}",revision),"malformed runtime revision")
    f=os.open(dbfile,p.FILE_FLAGS)
    try:
        s=os.fstat(f)
        p.need(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1
               and not s.st_mode&0o7022 and 0<s.st_size<=p.MAX_DB,"untrusted runtime database")
        with os.fdopen(os.dup(f),"rb") as stream:
            digest=hashlib.file_digest(stream,"sha512").hexdigest()
        s2=os.fstat(f)
        p.need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
               (s2.st_dev,s2.st_ino,s2.st_size,s2.st_mtime_ns,s2.st_ctime_ns),"runtime DB changed during digest")
    finally:
        os.close(f)
    actual={**obj["identity"],"revision":int(revision),"database_sha512":digest}
    p.validate_runtime_record(record,auth,repository,int(time.time()),actual,obj["expiration"],
                              obj["checksum_sha256"],obj["signature_sha256"])
    print("BIPP repository policy: authorized authenticated 2026 database; revision "
          +revision+"; SHA-512 "+digest+"; signature epoch "+str(obj["identity"]["signature_epoch"]),flush=True)

def verified_fetch(auth,obj,url,dest):
    repository=obj["repository"]
    # Only metadata changes are pinned during transport; package bytes
    # continue to be verified by the previously qualified package checks.
    path=url[len(repository)+1:] if url.startswith(repository+"/") else ""
    if path in ("tlpkg/texlive.tlpdb.sha512","tlpkg/texlive.tlpdb.sha512.asc"):
        which="signature_sha256" if path.endswith(".asc") else "checksum_sha256"
        # Keep unapproved bytes away from upstream's destination even if
        # a later guard fails. Temp directory is in the private workspace.
        import tempfile
        with tempfile.TemporaryDirectory(prefix=".bipp-meta-",dir=dest.parent) as tmp:
            target=Path(tmp)/"response"
            p.fetch(auth,repository,url,target)
            p.need(hashlib.sha256(target.read_bytes()).hexdigest()==obj[which],"repository signed object changed since host authorization")
            if os.path.lexists(dest):
                s=dest.lstat()
                p.need(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1
                       and not s.st_mode&0o7022,"untrusted metadata destination")
            os.replace(target,dest)
    else:
        p.fetch(auth,repository,url,dest)

def main(argv):
    p.need(os.geteuid()==0 and len(argv)>=2,"controlled root runtime only")
    action,directory,*args=argv
    directory=Path(directory)
    auth,raw,obj=context(directory)
    if action=="authorize" and len(args)==1:
        p.need(args[0]==obj["repository"],"repository selection differs from approved exact URL")
    elif action=="fetch" and len(args)==2:
        verified_fetch(auth,obj,args[0],Path(args[1]))
    elif action=="verify-db" and len(args)==3:
        verify_db(raw,auth,args[0],Path(args[1]),args[2])
    elif action=="recheck" and len(args)==1:
        p.need(args[0]==obj["repository"],"repository changed before installation gate")
        # context() applies the current freshness check.
    else:
        raise ValueError("invalid repository runtime operation")

if __name__=="__main__":
    try:
        main(sys.argv[1:])
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,p.subprocess.SubprocessError) as exc:
        sys.exit("ERROR: BIPP repository runtime: "+str(exc))
