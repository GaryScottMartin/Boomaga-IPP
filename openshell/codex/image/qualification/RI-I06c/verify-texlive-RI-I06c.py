#!/usr/bin/env python3
"""Fail-closed evidence verifier for the RI-I06c disposable Docker preflight."""
import json
import pathlib
import re
import sys

LABEL = "org.bipp.ri-i06c.run"
CMD = ["-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/bin/bash", "--noprofile",
       "--norc", "/opt/bipp-qualification/observe-texlive-RI-I06c.sh"]
PATCHES = ["texlive-enforce-installation-security.patch",
           "texlive-enforce-repository-release.patch",
           "texlive-enforce-package-checksums.patch",
           "texlive-enforce-package-preflight.patch",
           "texlive-enforce-installation-gate.patch"]
INPUTS = ["keys/texlive.gpg", "keys/texlive-authorized-signers.conf",
          "texlive.profile.in", "render-texlive-profile.py",
          "validate-texlive-destination.py"] + ["patches/" + p for p in PATCHES]
CHECKPOINTS = ["pristine"] + ["patch-" + str(i) for i in range(1, 6)] + ["final", "runtime-ready"]


def require(value, message):
    if not value:
        raise ValueError(message)


def obj(filename):
    data = json.loads(pathlib.Path(filename).read_bytes())
    require(isinstance(data, list) and len(data) == 1, "expected one inspect record")
    return data[0]


def image(path, iid, run=None):
    d = obj(path)
    c = d["Config"]
    require(d["Id"] == iid and d["Os"] == "linux" and d["Architecture"] == "amd64",
            "wrong image ID/platform")
    require(not c.get("Volumes") and not c.get("OnBuild"), "image declares volumes or ONBUILD")
    if run is not None:
        require(c["Labels"][LABEL] == run and c["User"] == "0:0", "wrong image owner/user")
        require(not c.get("Entrypoint") and not c.get("Cmd"), "unexpected image default command")
    print("Verified image:", iid, "linux/amd64; no declared volumes or ONBUILD")


def network(path, name, run, initial):
    d = obj(path)
    require(d["Name"] == name and d["Driver"] == "bridge" and d["Scope"] == "local"
            and d["Labels"][LABEL] == run and not d["Internal"] and not d["Ingress"],
            "wrong isolation network")
    # No attachment is expected before create or after removal of the container.
    if initial:
        require(not d.get("Containers"), "network already has attached containers")
    print("Verified dedicated outbound local bridge:", name, d["Id"])


def container(path, iid, name, run, net, phase):
    d = obj(path)
    c, h, s = d["Config"], d["HostConfig"], d["State"]
    require(d["Image"] == iid and d["Name"] == "/" + name and c["Labels"][LABEL] == run,
            "unexpected container identity")
    require(c["User"] == "0:0" and c["WorkingDir"] == "/"
            and c["Entrypoint"] == ["/usr/bin/env"] and c["Cmd"] == CMD
            and not c.get("OpenStdin") and not c.get("Tty"), "unexpected invocation")
    require(h["Privileged"] is False and h["ReadonlyRootfs"] is False
            and h.get("CapDrop") == ["ALL"] and not h.get("CapAdd"),
            "unexpected privileges, capabilities or filesystem mode")
    require(h.get("SecurityOpt") in (["no-new-privileges"], ["no-new-privileges:true"],
                                     ["no-new-privileges=true"]),
            "unexpected security overrides")
    for k in ("Binds", "Mounts", "VolumesFrom", "Devices", "DeviceRequests",
              "DeviceCgroupRules", "PortBindings", "Links", "PublishAllPorts",
              "ExtraHosts"):
        require(not h.get(k), "unexpected HostConfig." + k)
    require(not d.get("Mounts") and not c.get("Volumes"), "unexpected mount")
    require(h["NetworkMode"] == net and h["IpcMode"] == "private"
            and h.get("PidMode", "") in ("", "private")
            and h.get("UTSMode", "") in ("", "private")
            and h["CgroupnsMode"] == "private" and h["Runtime"] == "runc"
            and h.get("Init") is True and h["RestartPolicy"]["Name"] in ("no", ""),
            "unexpected namespaces, runtime or restart policy")
    networks = d["NetworkSettings"].get("Networks") or {}
    require(set(networks) == {net}, "unexpected container networks")
    require(not any(d["NetworkSettings"].get("Ports", {}).values())
            if d["NetworkSettings"].get("Ports") else True, "published ports")
    if phase == "created":
        require(s["Status"] == "created" and not s["Running"], "container already started")
    else:
        require(s["Status"] == "exited" and not s["Running"] and s["ExitCode"] == 0
                and not s["OOMKilled"] and not s["Error"], "container did not exit successfully")
    print("Verified container:", d["Id"], "phase:", phase,
          "root, cap-drop ALL, no-new-privileges, no mounts or published ports, private namespaces")


def runtime(path):
    lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    def one(s):
        require(lines.count(s) == 1, "missing or repeated marker: " + s)
    def capture(pattern):
        found = [m.groups() for line in lines if (m := re.fullmatch(pattern, line))]
        require(len(found) == 1, "missing or repeated field: " + pattern)
        return found[0]
    def sequence(prefix, expected):
        found = [s[len(prefix):] for s in lines if s.startswith(prefix)]
        require(found == expected, "unexpected sequence: " + prefix)
    one("PASS: effective root; zero capabilities; no-new-privileges; seccomp filtering")
    one("PASS: initial container prefix, bootstrap workspaces and GnuPG agents absent")
    sequence("Verified runtime input: ", INPUTS)
    one("Authorized signer: C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70")
    digest, = capture(r"([0-9a-f]{128})  install-tl-unx\.tar\.gz")
    installer, = capture(r"Installer tree: (/tmp/bipp-texlive-bootstrap\.[A-Za-z0-9]+/extracted/install-tl-[0-9]{8})")
    sequence("Applying controlled patch ", [f"{i}/5: {p}" for i, p in enumerate(PATCHES, 1)])
    sequence("Source integrity checkpoint: ", CHECKPOINTS)
    for name in ("install-tl", "tlpkg/TeXLive/TLCrypto.pm", "tlpkg/TeXLive/TLConfig.pm",
                 "tlpkg/TeXLive/TLPDB.pm", "tlpkg/TeXLive/TLUtils.pm"):
        one(name + " syntax OK")
    print("IP-Q04: authenticated installer archive SHA-512:", digest)
    print("IP-Q04: source tree:", installer, "; five ordered patches, eight checkpoints")
    one("Verified rendered profile and provisioned destination validator")
    print("IP-Q05: verified profile and destination validator")
    one("BIPP release policy: authenticated repository release 2026")
    n, main, src, doc = map(int, capture(r"BIPP package preflight: validated ([0-9]+) packages; ([0-9]+) main, ([0-9]+) source, ([0-9]+) doc containers"))
    require(n > 0 and n == main and src == doc == 0, "unexpected selected container inventory")
    print(f"IP-Q06: authenticated release 2026; selected {n} packages and {main} main containers")
    selected, = map(int, capture(r"BIPP installation gate: selected installed bytes ([0-9]+)"))
    estimate, = map(int, capture(r"Selected installed-size estimate: ([0-9]+) bytes"))
    required, = map(int, capture(r"Required capacity \(rounded plus reserve\): ([0-9]+) bytes"))
    available, = map(int, capture(r"Available capacity: ([0-9]+) bytes"))
    one("Minimum additional reserve: 1024 MiB")
    mib = 1048576
    require(selected > 0 and selected == estimate and
            required == ((selected + mib - 1) // mib + 1024) * mib and available >= required,
            "capacity observations inconsistent")
    one("PASS: fresh destination /usr/local/texlive/2026; read-only observation; no installation authorized or attempted")
    print(f"IP-Q07: selected={selected}, required={required}, available={available} bytes")
    one("BIPP installation gate: approved profile and destination validated")
    one("Not doing installation due to --no-installation, terminating here.")
    one("PASS: authenticated installation preflight completed for release 2026; no installation authorized or attempted")
    one("Bootstrap exit status: 0")
    one("PASS: final container prefix, bootstrap workspaces and GnuPG agents absent")
    one("PASS: RI-I06c in-container observation and postconditions")
    require(not any(s.startswith("ERROR:") for s in lines), "error marker in runtime output")
    print("IP-Q08/09: observational completion, successful return and no residual prefix/workspaces/agents")


def changes(path):
    for line in pathlib.Path(path).read_text().splitlines():
        require(re.fullmatch(r"[ACD] /.*", line), "unrecognized docker diff entry")
        p = line[2:]
        for root in ("/usr/local/texlive", "/opt/bipp-texlive", "/opt/bipp-qualification"):
            require(p != root and not p.startswith(root + "/"), "unexpected persistent change: " + line)
    print("Verified final Docker diff: no changes to installation prefix or controlled inputs")


def main():
    action, *args = sys.argv[1:]
    if action == "image":
        image(*args)
    elif action == "network":
        path, name, run = args
        network(path, name, run, True)
    elif action == "container":
        container(*args)
    elif action == "runtime":
        runtime(*args)
    elif action == "changes":
        changes(*args)
    else:
        raise ValueError("unknown validation operation")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        raise SystemExit("ERROR: RI-I06c evidence: " + str(exc))
