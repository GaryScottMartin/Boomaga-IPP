"""Production normalization audit adapted from RI-DD-65b r2; no Docker calls."""
import gzip
import hashlib
import io
import json
import os
import re
import stat
import tarfile

EMPTY = bytes(1024)
EMPTY_DIFF = "sha256:5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef"
DIFF = re.compile(r"sha256:[0-9a-f]{64}")
BLOB = re.compile(r"blobs/sha256/([0-9a-f]{64})")
CHUNK = 1024**2
MAX_STORED = 16*1024**3
MAX_DECODED = 32*1024**3
MAX_ARCHIVE = 64*1024**3
MAX_METADATA = 1024**2

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def pairs(items):
        obj = {}
        for k,v in items:
            need(k not in obj, "duplicate JSON key")
            obj[k] = v
        return obj
    def bad(value):
        raise ValueError("nonfinite JSON value: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def layers_valid(layers):
    return type(layers) is list and bool(layers) and all(
        type(x) is str and DIFF.fullmatch(x) for x in layers)

def lineage(parent, child):
    need(layers_valid(parent) and layers_valid(child) and len(child)<=4096,
         "invalid installed or candidate lineage")
    if child == parent:
        return "exact"
    need(child == parent+[EMPTY_DIFF], "unexpected normalization layer lineage")
    # Classification is not acceptance. audit_save must verify all blobs,
    # including exact uncompressed bytes of the final layer.
    return "empty-layer-pending-audit"

def configuration(config, run):
    labels = config.get("Labels")
    need(type(labels) is dict and labels.get("org.bipp.ri-i08.run")==run
         and labels.get("org.bipp.ri-i08.role")=="candidate"
         and config.get("User")=="sandbox" and config.get("WorkingDir")=="/sandbox"
         and config.get("Entrypoint") in (None,[]) and config.get("Cmd") in (None,[])
         and type(config.get("Healthcheck")) is dict
         and config["Healthcheck"].get("Test")==["NONE"]
         and config.get("Volumes") in (None,{}) and config.get("OnBuild") in (None,[]),
         "candidate configuration differs")

def inspect_candidate(record, iid, tag, run, parent):
    need(type(iid) is str and DIFF.fullmatch(iid) and record["Id"]==iid
         and record["RepoTags"]==[tag] and record["Os"]=="linux"
         and record["Architecture"]=="amd64", "candidate inspection identity differs")
    configuration(record["Config"],run)
    child=record["RootFS"]["Layers"]
    return lineage(parent,child)

def safe_name(name):
    return type(name) is str and bool(name) and not name.startswith("/") and all(
        p not in ("",".","..") for p in name.split("/"))

def digest_stream(stream, limit, retain=False):
    digest=hashlib.sha256()
    total=0
    payload=bytearray()
    while True:
        chunk=stream.read(min(CHUNK,limit-total+1))
        if not chunk:break
        total+=len(chunk)
        need(total<=limit,"blob exceeds byte limit")
        digest.update(chunk)
        if retain:payload.extend(chunk)
    need(total>0,"empty blob")
    return digest.hexdigest(),total,bytes(payload) if retain else None

def exact_empty(raw):
    need(raw == EMPTY and "sha256:"+sha(raw)==EMPTY_DIFF,
         "normalization layer is not exactly 1024 zero bytes")
    # Independent tar interpretation, not merely an assertion about its diff ID.
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
        need(t.getmembers()==[], "normalization layer contains archive members")

def archive_identity(path):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC),"rb") as stream:
        st=os.fstat(stream.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1
             and stat.S_IMODE(st.st_mode)==0o444 and 0<st.st_size<=MAX_ARCHIVE,
             "unprotected normalization archive")
        pin,n,_=digest_stream(stream,MAX_ARCHIVE)
        after=os.fstat(stream.fileno())
        need(file_identity(st)==file_identity(after)==file_identity(path.lstat()) and n==st.st_size,
             "archive identity changed")
        return {**file_identity(st),"sha256":pin}

def file_identity(st):
    return {k:getattr(st,"st_"+k) for k in ("dev","ino","mode","uid","gid","nlink","size","mtime_ns","ctime_ns")}

def audit_save(path, record, iid, tag, run, parent):
    before=archive_identity(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC),"rb") as stream:
        need(file_identity(os.fstat(stream.fileno()))=={k:v for k,v in before.items() if k!="sha256"},
             "archive descriptor changed before audit")
        report=_audit(stream,record,iid,tag,run,parent)
        need(file_identity(os.fstat(stream.fileno()))=={k:v for k,v in before.items() if k!="sha256"},
             "archive descriptor changed during audit")
    need(archive_identity(path)==before,"archive changed after audit")
    return {**report,"archive_identity":before}

# RI-DD-70: narrowly admit the observed Docker legacy compatibility graph.
# The filesystem layer and OCI/config checks above remain mandatory.
_LEGACY_HEX=re.compile(r"[0-9a-f]{64}")
_LEGACY_BOOL={"AttachStderr","AttachStdin","AttachStdout","OpenStdin","StdinOnce","Tty",
              "ArgsEscaped","NetworkDisabled"}
_LEGACY_STRING={"Hostname","Domainname","Image","User","WorkingDir","MacAddress","StopSignal"}
_LEGACY_LIST={"Cmd","Entrypoint","Env","OnBuild","Shell"}
_LEGACY_MAP={"Volumes","ExposedPorts","Labels"}
_LEGACY_EXTRA={"AttachStderr","AttachStdin","AttachStdout","Cmd","Domainname","Entrypoint",
               "Hostname","Image","OpenStdin","StdinOnce","Tty","Volumes"}

def _json_equal(a,b):
    return json.dumps(a,sort_keys=True,separators=(",",":"),allow_nan=False)==json.dumps(b,sort_keys=True,separators=(",",":"),allow_nan=False)

def _legacy_default(key,value):
    if key in _LEGACY_BOOL:return value is False
    if key in _LEGACY_STRING:return type(value) is str and value==""
    if key in _LEGACY_LIST:return value is None or type(value) is list and not value
    if key in _LEGACY_MAP:return value is None or type(value) is dict and not value
    if key in {"Healthcheck","StopTimeout"}:return value is None
    return False

def _legacy_time(value):
    # Compare the instant, retaining all nanosecond digits. The observed
    # root timestamp is Unix epoch rendered with the local -08:00 offset.
    from datetime import datetime
    need(type(value) is str,"invalid legacy timestamp")
    m=re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)",value)
    need(m is not None,"invalid legacy timestamp")
    dt=datetime.fromisoformat(m[1]+("+00:00" if m[3]=="Z" else m[3]))
    need(dt.tzinfo is not None,"missing legacy timezone")
    return int(dt.timestamp()),int((m[2] or "").ljust(9,"0"))

def _legacy_raw_fields(raw):
    # Go's legacy ID hashes a sorted top-level map of raw JSON values.
    # Preserve the original raw nested encodings and reject duplicate
    # JSON members, including nested members, before using any values.
    value=strict_json(raw)
    need(type(value) is dict,"invalid legacy metadata object")
    text=raw.decode("utf-8");decoder=json.JSONDecoder()
    need(text.startswith("{") and text.endswith("}"),"noncompact legacy metadata")
    fields={};pos=1
    while text[pos]!="}":
        key,pos=decoder.raw_decode(text,pos)
        need(type(key) is str and key not in fields and text[pos]==":","invalid legacy metadata field")
        start=pos+1
        _,pos=decoder.raw_decode(text,start)
        fields[key]=text[start:pos].encode("utf-8")
        if text[pos]=="}":break
        need(text[pos]==",","invalid legacy metadata separator")
        pos+=1
    need(pos==len(text)-1 and set(fields)==set(value),"legacy metadata framing differs")
    return value,fields

def _legacy_encoded(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")

def _legacy_metadata(extras,small,row,oci,repos,obj,child,verified,tag):
    need(set(row)=={"Config","Layers","RepoTags","LayerSources"} and
         type(oci) is dict and type(repos) is dict,
         "legacy metadata requires bound Docker/OCI/repository records")
    need(len(extras)==len(child) and len(child)>0,"legacy metadata count differs")
    sources=row["LayerSources"]
    need(type(sources) is dict and set(sources)==set(child),"legacy LayerSources inventory differs")
    by_blob={item["archive_reference"]:item for item in verified}
    for diff,name,desc in zip(child,row["Layers"],oci["layers"],strict=True):
        need(type(desc) is dict and set(desc)=={"digest","mediaType","size"} and
             _json_equal(sources[diff],desc),"legacy LayerSources descriptor differs")
        info=by_blob[name]
        media={"application/vnd.oci.image.layer.v1.tar","application/vnd.docker.image.rootfs.diff.tar"} if info["encoding"]=="raw" else {"application/vnd.oci.image.layer.v1.tar+gzip","application/vnd.docker.image.rootfs.diff.tar.gzip"}
        need(desc["mediaType"] in media and desc["digest"]=="sha256:"+info["stored_sha256"]
             and type(desc["size"]) is int and desc["size"]==info["stored_bytes"],
             "legacy layer descriptor encoding or content differs")
    repository,version=tag.rsplit(":",1)
    need(repos=={repository:{version:row["Layers"][-1].rsplit("/",1)[1]}},"legacy repository terminal layer differs")
    records={}
    for name in sorted(extras):
        need(BLOB.fullmatch(name) is not None,"unexpected non-blob compatibility member")
        raw=small(name)
        need(sha(raw)==BLOB.fullmatch(name)[1],"legacy metadata content address differs")
        value,fields=_legacy_raw_fields(raw)
        identifier=value.get("id")
        need(type(identifier) is str and _LEGACY_HEX.fullmatch(identifier) is not None and identifier not in records,
             "invalid or duplicate legacy image ID")
        records[identifier]=(name,value,fields)
    previous=None;chain=None;visited=set();proof=[];root_defaults=None;defaults=[]
    for position,diff in enumerate(child,1):
        successors=[identifier for identifier,(_,value,_) in records.items() if value.get("parent")==previous]
        need(len(successors)==1,"legacy parent chain not unique and complete")
        identifier=successors[0]
        need(identifier not in visited,"cyclic legacy parent chain")
        visited.add(identifier)
        name,value,fields=records[identifier]
        terminal=position==len(child)
        keys={"container_config","created","id","os"}
        if previous is not None:keys.add("parent")
        if terminal:keys.update(("architecture","config"))
        need(set(value)==keys and value["os"]==obj["os"] and
             (previous is None or value["parent"]==previous),"unexpected legacy metadata shape or platform")
        cc=value["container_config"]
        need(type(cc) is dict and all(_legacy_default(k,v) for k,v in cc.items()),
             "nondefault legacy container configuration")
        if root_defaults is None:root_defaults=cc
        else:need(_json_equal(cc,root_defaults),"legacy container configuration shape differs")
        if terminal:
            need(value["architecture"]==obj["architecture"] and
                 _legacy_time(value["created"])==_legacy_time(obj.get("created")),
                 "legacy terminal platform or creation time differs")
            top=value["config"];main=obj["config"]
            need(type(top) is dict and type(main) is dict and set(main)<=set(top) and
                 all(_json_equal(top[k],main[k]) for k in main),
                 "legacy terminal candidate configuration differs")
            defaults=sorted(set(top)-set(main))
            need(set(defaults)<=_LEGACY_EXTRA and all(_legacy_default(k,top[k]) for k in defaults),
                 "unexpected legacy terminal configuration default")
        else:
            need(_legacy_time(value["created"])==(0,0),"legacy intermediate creation time differs")
        chain=diff if chain is None else "sha256:"+sha((chain+" "+diff).encode("ascii"))
        fields=dict(fields);del fields["id"]
        if not terminal:del fields["os"]
        fields["layer_id"]=_legacy_encoded(chain)
        if previous is not None:fields["parent"]=_legacy_encoded("sha256:"+previous)
        material=b"{"+b",".join(_legacy_encoded(k)+b":"+fields[k] for k in sorted(fields))+b"}"
        need(sha(material)==identifier,"legacy ID does not bind ordered filesystem chain")
        proof.append({"position":position,"archive_reference":name,"legacy_id":identifier,
                      "parent_legacy_id":previous,"diff_id":diff,"chain_id":chain})
        previous=identifier
    need(visited==set(records),"unaccounted legacy metadata record")
    return {"metadata_count":len(proof),"layer_sources_verified":True,
            "unique_layer_sources":len(sources),"repository_terminal_layer_verified":True,
            "terminal_config_defaults":defaults,"ordered_legacy_mapping":proof}

def _audit(stream, record, iid, tag, run, parent):
    mode=inspect_candidate(record,iid,tag,run,parent)
    child=record["RootFS"]["Layers"]
    extra=mode!="exact"
    meta=os.fstat(stream.fileno())
    need(stat.S_ISREG(meta.st_mode) and 0<meta.st_size<=MAX_ARCHIVE,
         "invalid saved archive file or size")
    with tarfile.open(fileobj=stream, mode="r:") as tar:
        members={}
        for item in tar:
            need(len(members)<4096 and safe_name(item.name) and item.name not in members,
                 "unsafe or duplicate archive member")
            need(not item.pax_headers and (item.isdir() or (item.type in (tarfile.REGTYPE,tarfile.AREGTYPE)
                                  and not item.linkname and not item.sparse)),
                 "unsupported saved archive member")
            members[item.name]=item
        end=tar.offset
        need(meta.st_size-end>=1024 and meta.st_size%512==0,"incomplete archive end")
        tar.fileobj.seek(end)
        while chunk:=tar.fileobj.read(CHUNK):
            need(chunk.count(0)==len(chunk),"hidden trailing archive payload")
        def regular(name,limit):
            need(safe_name(name) and name in members,"missing or unsafe blob")
            item=members[name]
            need(item.type in (tarfile.REGTYPE,tarfile.AREGTYPE) and not item.linkname
                 and not item.sparse and 0<item.size<=limit,"invalid saved blob")
            return item
        def small(name):
            item=regular(name,MAX_METADATA)
            with tar.extractfile(item) as stream:raw=stream.read(MAX_METADATA+1)
            need(len(raw)==item.size,"truncated saved metadata")
            return raw
        manifest=small("manifest.json")
        rows=strict_json(manifest)
        need(type(rows) is list and len(rows)==1 and type(rows[0]) is dict,
             "unexpected save image inventory")
        row=rows[0]
        need(row["RepoTags"]==[tag] and type(row["Layers"]) is list
             and len(row["Layers"])==len(child),"saved tag or ordered layer count differs")
        need(row["Config"]=="blobs/sha256/"+iid[7:],"saved configuration path differs")
        config=small(row["Config"])
        need("sha256:"+sha(config)==iid,"saved configuration digest differs")
        obj=strict_json(config)
        need(obj["os"]=="linux" and obj["architecture"]=="amd64"
             and obj["rootfs"]=={"type":"layers","diff_ids":child},
             "saved platform or exact diff IDs differ")
        configuration(obj["config"],run)
        # The image ID binds all saved configuration bytes. Independently
        # compare every field involved in candidate admission to inspect.
        for key in ("Labels","User","WorkingDir","Healthcheck"):
            need(obj["config"].get(key)==record["Config"].get(key),
                 "saved/inspected configuration field differs: "+key)
        # Null, absent, and exact empty list/map are the admitted no-command/
        # no-volume/no-trigger representations. Both configurations were checked.
        groups={}
        mapping=[]
        for position,(name,diff) in enumerate(zip(row["Layers"],child),1):
            need(type(name) is str and BLOB.fullmatch(name),"invalid content-addressed layer reference")
            need(name!=row["Config"],"layer refers to image config")
            regular(name,MAX_STORED)
            group=groups.setdefault(name,{"diff_id":diff,"positions":[]})
            need(group["diff_id"]==diff,"repeated blob has conflicting diff IDs")
            group["positions"].append(position)
            mapping.append({"position":position,"archive_reference":name,"diff_id":diff})
        verified=[]
        empty_verified=False
        for name,group in groups.items():
            final=extra and len(child) in group["positions"]
            member=regular(name,MAX_METADATA if final else MAX_STORED)
            with tar.extractfile(member) as stream:magic=stream.read(4)
            need(magic!=b"\x28\xb5\x2f\xfd","unsupported zstd layer encoding")
            compressed=magic.startswith(b"\x1f\x8b")
            with tar.extractfile(member) as stream:
                stored,n,raw=digest_stream(stream,MAX_METADATA if final else MAX_STORED,
                                           retain=final and not compressed)
            need(n==member.size and stored==BLOB.fullmatch(name)[1],"stored blob digest differs")
            if compressed:
                with tar.extractfile(member) as stream:
                    with gzip.GzipFile(fileobj=stream,mode="rb") as decoded:
                        diff,size,raw=digest_stream(decoded,1024 if final else MAX_DECODED,retain=final)
            else:
                diff,size=stored,n
                need(size<=(1024 if final else MAX_DECODED),"decoded layer exceeds byte limit")
            need("sha256:"+diff==group["diff_id"],"uncompressed layer diff ID differs")
            if final:
                exact_empty(raw)
                empty_verified=True
            verified.append({"archive_reference":name,"positions":group["positions"],
                             "stored_sha256":stored,"stored_bytes":n,"encoding":"gzip" if compressed else "raw",
                             "uncompressed_bytes":size,"diff_id":group["diff_id"]})
        need(empty_verified==extra,"missing independently audited empty normalization layer")
        # A modern Docker save can include one OCI index/manifest alongside
        # the Docker manifest; accept only its bound graph, not arbitrary blobs.
        expected={"manifest.json",row["Config"],*groups}
        repos=None;oci=None;legacy=None
        if "repositories" in members:
            repos=strict_json(small("repositories"))
            repository,version=tag.rsplit(":",1)
            need(type(repos) is dict and set(repos)=={repository}
                 and type(repos[repository]) is dict and set(repos[repository])=={version}
                 and type(repos[repository][version]) is str
                 and re.fullmatch(r"[a-f0-9]{64}",repos[repository][version]),
                 "unexpected legacy repository mapping")
            expected.add("repositories")
        if "index.json" in members or "oci-layout" in members:
            need(strict_json(small("oci-layout"))=={"imageLayoutVersion":"1.0.0"},"unexpected OCI layout")
            index=strict_json(small("index.json"))
            need(type(index) is dict and index.get("schemaVersion")==2 and
                 type(index.get("manifests")) is list and len(index["manifests"])==1,
                 "unexpected OCI index")
            desc=index["manifests"][0]
            def descriptor(d, name, media=None):
                need(type(d) is dict and name.startswith("blobs/sha256/")
                     and d.get("digest")=="sha256:"+name.rsplit("/",1)[1]
                     and type(d.get("size")) is int and d["size"]==members[name].size
                     and (media is None or d.get("mediaType") in media)
                     and not d.get("urls") and not d.get("data"),"OCI descriptor differs")
            need(type(desc) is dict and type(desc.get("digest")) is str and DIFF.fullmatch(desc["digest"]),
                 "invalid OCI manifest descriptor")
            mn="blobs/sha256/"+desc["digest"][7:]
            mraw=small(mn);descriptor(desc,mn,{"application/vnd.oci.image.manifest.v1+json","application/vnd.docker.distribution.manifest.v2+json"})
            need(sha(mraw)==mn.rsplit("/",1)[1],"OCI manifest digest differs")
            oci=strict_json(mraw)
            need(type(oci) is dict and oci.get("schemaVersion")==2 and not oci.get("subject")
                 and not oci.get("artifactType") and type(oci.get("layers")) is list
                 and len(oci["layers"])==len(child),"unexpected OCI manifest")
            descriptor(oci["config"],row["Config"])
            for d,name in zip(oci["layers"],row["Layers"]):
                descriptor(d,name)
            expected.update(("index.json","oci-layout",mn))
        files={name for name,item in members.items() if not item.isdir()}
        directories={name for name,item in members.items() if item.isdir()}
        need(expected<=files and directories <= {"blobs","blobs/sha256"},
             "unexpected archive member inventory")
        extras=files-expected
        if extras:
            legacy=_legacy_metadata(extras,small,row,oci,repos,obj,child,verified,tag)
            expected.update(extras)
        need(files==expected,"unexpected archive member inventory")
    return {"candidate":iid,"tag":tag,"installed_layers":parent,"candidate_layers":child,
            "qualification":"exact" if not extra else "exact-prefix-and-audited-empty-layer",
            "extra_layer":EMPTY_DIFF if extra else None,"empty_layer_verified":empty_verified,
            "empty_layer_bytes":1024 if extra else None,"empty_layer_members":0 if extra else None,
            "manifest_sha256":sha(manifest),"configuration_sha256":sha(config),
            "ordered_layer_mapping":mapping,"verified_blobs":verified,
            "legacy_compatibility_metadata":legacy,
            "physical_members_unique":True,"layer_references":len(mapping),
            "unique_layer_references":len(verified)}
