"""Exact read-only command scope for a new run; no historical resource IDs."""
import json
import re

DOCKER = ("/usr/bin/docker", "--host", "unix:///var/run/docker.sock")
LABEL = "org.bipp.ri-i08.run"
HEX = re.compile(r"sha256:[a-f0-9]{64}")

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def protected_refs(pairs):
    result = {}
    for ref, iid in pairs:
        need(type(ref) is str and ref and type(iid) is str and HEX.fullmatch(iid), "invalid protected reference")
        need(ref not in result or result[ref] == iid, "conflicting protected reference: " + ref)
        result[ref] = iid
    return result

def scope(build, refs):
    result = {("buildx", "inspect", "default"), ("info", "--format", "{{.OSType}}/{{.Architecture}}"),
              ("info", "--format", "{{.DockerRootDir}}")}
    result.update(("image", "inspect", ref) for ref in refs)
    result.update(("container","ls","-a","--filter","name=^/"+name+"$","--format","{{.Names}}")
                  for name in build.names.values())
    result.add(("network","ls","--filter","name=^"+build.network+"$","--format","{{.Name}}"))
    result.update(("image","ls","--filter","reference="+tag,"--format","{{.Repository}}:{{.Tag}}")
                  for tag in build.tags.values())
    for kind in ("container","image","network"):
        result.add(label_listing(kind, build.suffix))
    return frozenset(result)

def label_listing(kind, suffix):
    need(kind in ("container","image","network"), "unknown resource kind")
    return (kind,"ls",*(("-a",) if kind=="container" else ()),"--filter","label="+LABEL+"="+suffix,
            "--no-trunc","--format","{{.ID}}")

def environment(build):
    need(tuple(build.docker)==DOCKER and build.env == {
        "PATH":"/usr/bin:/bin","LC_ALL":"C","HOME":str(build.work/"cli-home"),
        "DOCKER_CONFIG":str(build.work/"docker-config")}, "unexpected Docker endpoint/environment")

def admit(build, args, timeout, allowed):
    environment(build)
    need(type(timeout) is int and 0<timeout<=240 and args in allowed, "command outside exact read-only scope")
    with (build.run/"preflight-docker-commands.jsonl").open("a",encoding="ascii") as f:
        f.write(json.dumps(list(args),separators=(",",":"))+"\n")

def empty_own(build):
    need(not build.ids, "preflight acquired resource identities")
    for kind in ("container","image","network"):
        need(not build.d(*label_listing(kind,build.suffix)).strip(), "run-labelled resource already exists")
