#!/usr/bin/python3
"""Bounded read-only inspection of an independently authenticated TeX Live TLPDB."""
import argparse
import hashlib
import json
import lzma
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

MAX_COMPRESSED = 64 * 1024**2
MAX_DATABASE = 256 * 1024**2
MAX_SMALL = 65536
REJECT = {
    "BADSIG", "ERRSIG", "NO_PUBKEY", "EXPSIG", "EXPKEYSIG", "REVKEYSIG",
    "KEYEXPIRED", "SIGEXPIRED", "KEYREVOKED", "FAILURE", "ERROR",
    "NODATA", "BADARMOR",
}

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def small(path):
    with path.open("rb") as f:
        data = f.read(MAX_SMALL + 1)
    need(0 < len(data) <= MAX_SMALL, "invalid bounded input: " + path.name)
    return data

def signature(status, authorized):
    pairs = set()
    for line in authorized.decode("ascii").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.fullmatch(r"\s*([A-F0-9]{40})[ \t]+([A-F0-9]{40})\s*", line)
        need(m, "malformed authorized signer manifest")
        need(m.groups() not in pairs, "duplicate authorized signer")
        pairs.add(m.groups())
    need(pairs, "empty authorized signer manifest")
    valid = []
    for line in status.decode("ascii").splitlines():
        fields = line.split()
        need(len(fields) >= 2 and fields[0] == "[GNUPG:]",
             "unexpected signature status record")
        need(fields[1] not in REJECT, "rejected signature status: " + fields[1])
        if fields[1] == "VALIDSIG":
            need(len(fields) == 12 and (fields[11], fields[2]) in pairs,
                 "unauthorized signer pair")
            need(re.fullmatch(r"[0-9]{1,12}", fields[4]) and
                 re.fullmatch(r"[0-9]{1,12}", fields[5]), "invalid signature timestamp")
            valid.append(fields)
    need(len(valid) == 1, "expected exactly one authorized VALIDSIG")
    f = valid[0]
    epoch = int(f[4])
    need(epoch > 0, "zero signature timestamp")
    try:
        created = datetime.fromtimestamp(epoch, timezone.utc)
        expiration = (datetime.fromtimestamp(int(f[5]), timezone.utc).isoformat()
                      if int(f[5]) else None)
    except (OverflowError, OSError, ValueError) as exc:
        raise ValueError("invalid signature date") from exc
    need(created.date().isoformat() == f[3], "inconsistent VALIDSIG date")
    return {
        "primary_fingerprint": f[11],
        "signing_fingerprint": f[2],
        "signature_created_epoch": epoch,
        "signature_created_utc": created.isoformat(),
        "signature_expiration_epoch": int(f[5]),
        "signature_expiration_utc": expiration,
        "public_key_algorithm": f[8],
        "hash_algorithm": f[9],
        "signature_class": f[10],
    }

def signed_checksum(data):
    # Interpret the signed record as data, never as an arbitrary filename
    # passed to sha512sum. Record its actual label for later policy review.
    m = re.fullmatch(
        rb"([a-fA-F0-9]{128}) [ *]([^\r\n\x00]+)\n?", data)
    need(m is not None, "unexpected signed checksum format")
    name = m[2].decode("ascii")
    need(name in ("texlive.tlpdb", "tlpkg/texlive.tlpdb", "./texlive.tlpdb",
                  "./tlpkg/texlive.tlpdb"), "unexpected signed database label")
    return m[1].decode("ascii").lower(), name

def unpack_verified(source, output, wanted, limit=MAX_DATABASE):
    need(0 < source.stat().st_size <= MAX_COMPRESSED, "compressed database size exceeds bound")
    digest = hashlib.sha512()
    count = 0
    # Read with strict limits. No TeX Live code is executed. Do not parse
    # an unverified database even if decompression succeeds.
    with source.open("rb") as raw, output.open("xb") as dest:
        dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128*1024**2)
        while not dec.eof:
            block = raw.read(65536) if dec.needs_input else b""
            if dec.needs_input:
                need(block, "truncated compressed database")
            out = dec.decompress(block, max_length=min(65536, limit-count+1))
            count += len(out)
            need(count <= limit, "uncompressed database size exceeds bound")
            digest.update(out)
            dest.write(out)
        need(not dec.unused_data and not raw.read(1), "unexpected trailing compressed bytes")
    need(count > 0 and digest.hexdigest() == wanted, "authenticated database SHA-512 mismatch")
    return count

def config_records(path):
    config = []
    names = []
    section = []
    with path.open("rb") as stream:
        for raw in stream:
            need(len(raw) <= 1024**2, "oversized database line")
            line = raw.rstrip(b"\n")
            if line.startswith(b"name "):
                name = line[5:]
                if section:
                    config.append(section)
                    section = []
                if name == b"00texlive.config":
                    section = [raw]
                names.append(name)
            elif section:
                if line:
                    section.append(raw)
                else:
                    config.append(section)
                    section = []
        if section:
            config.append(section)
    need(len(config) == 1, "expected exactly one 00texlive.config")
    lines = [x.decode("utf-8", "strict").rstrip("\n") for x in config[0]]
    # Use literal-prefix removal for each field. Record whether revision/
    # actually exists; absence is an observation, not invented metadata.
    release = [x.removeprefix("depend release/") for x in lines if x.startswith("depend release/")]
    revisions = [x.removeprefix("depend revision/") for x in lines if x.startswith("depend revision/")]
    package_revs = [x.removeprefix("revision ") for x in lines if x.startswith("revision ")]
    need(len(release) == 1 and re.fullmatch(r"[0-9]{4}", release[0]),
         "unexpected release dependency")
    need(names.count(b"00texlive.config") == 1, "duplicate configuration record")
    return {
        "release": release[0],
        "config_revision_dependencies": revisions,
        "config_package_revision_fields": package_revs,
        "package_record_count": len(names),
        "config_record": lines,
    }

def validate_transfer(record, expected):
    need(record.splitlines()==["200",expected,"0"],
         "direct HTTP 200 and exact URL required")

def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--check-transfer":
        path=Path(sys.argv[2]); expected=sys.argv[3]; limit=int(sys.argv[4])
        validate_transfer(path.with_name(path.name+".transfer").read_text(),expected)
        need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=limit,
             "invalid bounded response: " + path.name)
        print(f"PASS: direct HTTP 200, zero redirects: {path.name}; {path.stat().st_size} bytes")
        return
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--capture", type=Path, required=True)
    p.add_argument("--authorized-signers", type=Path, required=True)
    p.add_argument("--observed-epoch", type=int, required=True)
    a = p.parse_args()
    d = a.capture
    sig = signature(small(d/"signature.status"), small(a.authorized_signers))
    checksum, label = signed_checksum(small(d/"texlive.tlpdb.sha512"))
    out = d/"texlive.tlpdb"
    size = unpack_verified(d/"texlive.tlpdb.xz", out, checksum)
    config = config_records(out)
    observations = {
        "observed_epoch": a.observed_epoch,
        "observed_utc": datetime.fromtimestamp(a.observed_epoch,timezone.utc).isoformat(),
        "signature_age_seconds": a.observed_epoch-sig["signature_created_epoch"],
        "signature": sig,
        "database_sha512": checksum,
        "signed_database_label": label,
        "database_uncompressed_bytes": size,
        **config,
        "freshness_policy_applied": False,
        "installer_executed": False,
    }
    with (d/"repository-observations.json").open("x",encoding="utf-8") as f:
        json.dump(observations,f,indent=2)
        f.write("\n")
    print(json.dumps(observations,indent=2))
    print("PASS: authorized signature and exact authenticated repository database verified")
    print("PASS: signed repository freshness observations recorded; no age or revision policy assumed")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, UnicodeError, lzma.LZMAError) as exc:
        sys.exit("ERROR: repository metadata: " + str(exc))
