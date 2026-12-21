#!/usr/bin/python3
"""Synthetic format and bounded-parser controls. No network, GnuPG or installer."""
import hashlib
import importlib.util
import lzma
from pathlib import Path
import tempfile

spec=importlib.util.spec_from_file_location("inspect_metadata",Path(__file__).resolve().parents[1]/"inspect-repository-metadata.py")
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
n=0
def test(label, action, reject=False):
    global n
    try:
        action()
    except (ValueError, OSError, lzma.LZMAError):
        if not reject: raise
    else:
        if reject: raise AssertionError("unexpected acceptance: "+label)
    n+=1
    print(f"ok {n} - {label}",flush=True)
a="A"*40;b="B"*40
manifest=f"{a} {b}\n".encode()
valid=f"[GNUPG:] VALIDSIG {b} 2026-12-20 1797727868 0 4 0 1 10 00 {a}\n".encode()
test("authorized exact VALIDSIG",lambda:m.signature(valid,manifest))
for label,data in (
    ("wrong signer",valid.replace(b.encode(),b"C"*40)),
    ("wrong primary",valid.replace(a.encode(),b"C"*40)),
    ("missing signature",b"[GNUPG:] NEWSIG\n"),
    ("duplicated signature",valid+valid),
    ("expired signature",valid+b"[GNUPG:] SIGEXPIRED 1\n"),
    ("revoked signature",valid+b"[GNUPG:] REVKEYSIG 1\n"),
    ("inconsistent creation date",valid.replace(b"2026-12-20",b"2026-12-19")),
    ("invalid timestamp",valid.replace(b"1797727868",b"oops")),
):
    test("reject "+label,lambda data=data:m.signature(data,manifest),True)
test("reject malformed signer manifest",lambda:m.signature(valid,b"bad\n"),True)
test("reject duplicate authorized signer",lambda:m.signature(valid,manifest+manifest),True)
data=b"name 00texlive.config\nrevision 123\ndepend release/2026\ndepend revision/456\n\nname alpha\nrevision 345\n\n"
digest=hashlib.sha512(data).hexdigest()
line=(digest+"  texlive.tlpdb\n").encode()
test("strict checksum record",lambda:m.signed_checksum(line))
for label,record in (
    ("wrong label",line.replace(b"texlive.tlpdb",b"../texlive.tlpdb")),
    ("two records",line+line),
    ("truncated digest",line[1:]),
):
    test("reject "+label,lambda record=record:m.signed_checksum(record),True)
with tempfile.TemporaryDirectory(prefix="bipp-recon-tests.") as tmp:
    d=Path(tmp)
    archive=d/"database.xz"
    archive.write_bytes(lzma.compress(data))
    test("authenticated bounded database",lambda:m.unpack_verified(archive,d/"db",digest))
    obs=m.config_records(d/"db")
    assert obs["config_revision_dependencies"]==["456"] and obs["config_package_revision_fields"]==["123"] and obs["package_record_count"]==2
    test("exact configuration record",lambda:m.config_records(d/"db"))
    test("reject wrong signed digest",lambda:m.unpack_verified(archive,d/"wrong","0"*128),True)
    test("reject decompression overflow",lambda:m.unpack_verified(archive,d/"limit",digest,limit=32),True)
    archive.write_bytes(lzma.compress(data)+b"x")
    test("reject trailing bytes",lambda:m.unpack_verified(archive,d/"trailing",digest),True)
    archive.write_bytes(lzma.compress(data)[:-4])
    test("reject truncated XZ",lambda:m.unpack_verified(archive,d/"truncated",digest),True)
    (d/"duplicate").write_bytes(data+data)
    test("reject duplicate config",lambda:m.config_records(d/"duplicate"),True)
    (d/"missing").write_bytes(b"name alpha\nrevision 123\n")
    test("reject missing config",lambda:m.config_records(d/"missing"),True)
    (d/"no-revision").write_bytes(data.replace(b"depend revision/456\n",b""))
    assert m.config_records(d/"no-revision")["config_revision_dependencies"]==[]
    test("record absence of revision field",lambda:m.config_records(d/"no-revision"))
url="https://fixture.invalid/tlnet/tlpkg/texlive.tlpdb.xz"
test("direct 200 same URL zero redirects",lambda:m.validate_transfer("200\n"+url+"\n0\n",url))
for label,record in (
    ("HTTP 302", "302\n"+url+"\n0\n"),
    ("HTTP 304", "304\n"+url+"\n0\n"),
    ("HTTP 404", "404\n"+url+"\n0\n"),
    ("same-host redirect", "200\n"+url+"\n1\n"),
    ("different origin", "200\n"+url.replace("fixture.invalid","other.invalid")+"\n0\n"),
    ("different URL path", "200\n"+url+"/other\n0\n"),
    ("extra response record", "200\n"+url+"\n0\nextra\n"),
):
    test("reject "+label,lambda record=record:m.validate_transfer(record,url),True)
print(f"1..{n}")
print(f"PASS: {n} synthetic metadata inspection controls; no live repository accessed")
