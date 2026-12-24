"""RI-DD-61: report-bound, read-only verification diff acceptance."""
import hashlib

INIT = frozenset((b"C /usr", b"C /usr/sbin", b"A /usr/sbin/docker-init"))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def records(raw):
    need(type(raw) is bytes, "verification diff must be bytes")
    if raw == b"":
        return ()
    # No whitespace normalization, path normalization, duplicates, partial
    # matches, extra entries, other operations or CRLF.
    need(raw.endswith(b"\n"), "unterminated verification diff")
    lines = raw[:-1].split(b"\n")
    need(len(lines) == 3 and set(lines) == INIT,
         "unexpected verification filesystem changes")
    return tuple(sorted(lines))


def check_state(build, v, iid, phase):
    cid = build.ids["verification"]
    state = build.own_container("verification")
    v.container(state, cid, iid, build.names["verification"],
                build.suffix, "verification", build.network, phase)
    h = state["HostConfig"]
    need(h["Init"] is True and h["ReadonlyRootfs"] is True
         and h["NetworkMode"] == "none", "verification isolation differs")
    return state


def verify(build, v, iid, timeout, validate_report, *, phase):
    """Run the exact inherited lifecycle; admit only after report and readback.

    Caller creates the exact container first. Single-threaded controller only.
    The inherited installation diff policy is never modified outside this call.
    """
    need(phase in ("probe", "final") and callable(validate_report),
         "report-bound verification phase required")
    out = build.run / "verification-diff-disposition.json"
    need(not out.exists() and not out.is_symlink(), "duplicate verification disposition")
    created = check_state(build, v, iid, "created")
    image = build.inspect("image", iid)
    need(image["Id"] == iid, "verification image identity differs")
    cid = build.ids["verification"]
    old_changes = v.changes
    admitted = []

    def scoped_changes(raw, role):
        need(role == "verification" and not admitted, "unexpected lifecycle diff callback")
        stopped = check_state(build, v, iid, "exited")
        need(stopped["Id"] == created["Id"] == cid, "verification container identity differs")
        parsed = records(raw)
        # This is provisional only; no disposition is written here.
        admitted.append((parsed, raw, stopped))

    try:
        v.changes = scoped_changes
        runtime = v.Run.execute(build, "verification", iid, timeout)
    finally:
        v.changes = old_changes
    need(len(admitted) == 1, "missing inherited verification diff callback")
    parsed, raw, exited = admitted[0]
    evidence = build.run / "verification-diff.txt"
    need(evidence.read_bytes() == raw, "recorded verification diff differs")
    report = validate_report(runtime)
    # Report validator is required to raise on rejection; explicitly reject
    # False as well. The existing probe validator returns None on success.
    need(report is not False, "verification report rejected")
    stopped = check_state(build, v, iid, "exited")
    need(stopped == exited, "stopped verification state changed")
    live = build.d("diff", cid, timeout=240)
    need(records(live) == parsed, "verification diff changed after report")
    need(evidence.read_bytes() == raw, "verification diff evidence changed")
    need(build.inspect("image", iid) == image, "verification image changed")
    v.json_file(out, {
        "policy": "RI-DD-61", "phase": phase, "container": cid, "image": iid,
        "empty": not raw, "exact_init_artifacts": bool(parsed),
        "records": [x.decode("ascii") for x in parsed],
        "recorded_diff_sha256": digest(raw), "readback_diff_sha256": digest(live),
        "runtime_sha256": digest(runtime), "init_enabled": True,
        "readonly_rootfs": True, "network": "none",
        "runtime_verified": True, "postconditions_verified": True,
    })
    return report
