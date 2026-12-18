# RI-I06c — actual privileged authenticated installation preflight

Candidate for qualification on Denali; not an accepted baseline.

## Scope and baseline

Implements the qualification arrangement for accepted RI-DD-13 through
RI-DD-16. Uses Git commit
`d02883da7b99f8ef8eca328859649f7157f777ce` (accepted RI-I06b)
without modifying any production source, security patches, profile, tests,
Dockerfile, OpenShell sandbox, or image build procedure.

The host runner requires the current local `main` and `origin/main` reference
to identify that commit and a clean working tree. It exports exactly the
eleven Git blobs identified in CONTROLLED.sha256 and verifies all hashes.
No working-tree inputs, private keys, host credentials, Docker socket,
repository mounts, host paths, or fixtures are supplied to the runtime
container.

## Execution environment

Use the normal Denali account with existing Docker access. Do not use sudo
or run the runner as root. The Docker client is directed to the local Unix
socket using a freshly created private CLI configuration (no inherited user
registry/proxy configuration). Docker daemon access itself is privileged;
this is a qualification of the controlled installer, not a qualification of
Docker or a general untrusted-code sandbox.

The dedicated image is constructed on the same locally reconnoitered base,
`ghcr.io/nvidia/openshell-community/sandboxes/base:latest`, with image ID
prefix `65fa5d3d598a`. The runner requires a unique matching full registry
digest already associated with that local image and verifies that the
digest and tag identify the same image. It builds from that digest, not the
mutable tag. If there is no matching digest, stop and report the evidence;
do not silently pull a different base or change the ID constraint.

The qualification build is linux/amd64, local Docker driver, no cache reuse
for build steps, and installs the required tools with the base's configured
APT repositories. The base and dependency versions are recorded; the APT
repositories are not frozen, so this is not a claim of bit-reproducible
image builds. BuildKit may retain build cache. No production image is rebuilt
or retagged. The build requires Python 3.12+ and Perl Digest::SHA.

The runtime container is created with effective UID/GID 0:0, all Linux
capabilities dropped, no-new-privileges, default seccomp filtering, no
privileged mode, private PID/IPC/cgroup namespaces, no host mounts,
devices, Docker socket or published ports, and a new dedicated local
outbound bridge. Docker's own system mounts (including its init process)
remain normal. The bridge is not a strict network destination allowlist.
No user Docker config or user credentials are passed to the container.
The root filesystem is writable to permit the actual private bootstrap
workspace and authentic capacity observation. The image's inputs are
protected by root ownership, non-writable ancestry and exact hashes.

## Run

After verifying the ZIP digest provided separately and extracting into a
fresh directory, run from the extracted candidate directory:

    sha256sum --check --strict SHA256SUMS
    bash -n qualify-texlive-RI-I06c.sh
    bash -n observe-texlive-RI-I06c.sh
    python3 -IB test-verify-texlive-RI-I06c.py
    bash qualify-texlive-RI-I06c.sh

The synthetic verifier tests are optional development checks; the proof of
RI-I06c is the subsequent actual run. Use the runner's printed exit status
and complete qualification evidence; do not infer PASS from selected log
lines. The runner takes no arguments.

The only actual bootstrap operation is:

    /usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C \
      /bin/bash --noprofile --norc /opt/bipp-texlive/install-texlive.sh \
        --installation-preflight-only 2026 \
        https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet

It uses the genuine mirror and actual installer, authorized TeX Live keys,
all five accepted patches, the accepted profile renderer and destination
validator. No signature fixture or source instrumentation is used. The
release/package count and available capacity are observations of the live
repository and container filesystem at the time of execution; the package
count is not frozen to a prior day's count.

## Qualification evidence

| Check | Required evidence |
|---|---|
| IP-Q01 | Exact clean baseline; candidate and all controlled Git blob hashes match; host prefix initially absent. |
| IP-Q02 | Pinned local base ID/digest, linux/amd64, dedicated image ID, build log, runtime OS and dependency versions. |
| IP-Q03 | Inspect before start verifies restricted container and dedicated bridge; actual process verifies zero capabilities, no-new-privileges and seccomp. |
| IP-Q04 | Genuine installer archive SHA-512 and authorized signer, five ordered patch applications, eight runtime source checkpoints, Perl syntax validation. |
| IP-Q05 | Controlled profile and destination validator provisioning verified. |
| IP-Q06 | Authenticated exact repository release 2026 and positive selected main-container closure; source/doc containers zero as prescribed. |
| IP-Q07 | Selected installed byte estimate, matching rounded requirement plus 1024 MiB reserve, available capacity sufficient, fresh destination observation. |
| IP-Q08 | Strict no-installation completion, accepted bootstrap exit zero, Docker exit zero, no OOM or residual destination. |
| IP-Q09 | Controlled input hashes unchanged, final workspace/agent inventory clean, Docker diff contains no persistent changes at the prefix or control directories, host prefix/Git unchanged, dedicated named resources removed. |

Successful completion requires a zero runner exit, the final PASS marker,
and a complete evidence inventory. Neither final filesystem absence
nor Docker diff alone establishes the absence of transient writes; the
actual qualified no-installation branch and destination gate are also
required. Metadata preflight is not package download or installation
qualification.

The evidence directory is created outside Git at:

    ~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I06/RI-I06c/run.XXXXXXXX/

It includes qualification.log, build.log, runtime.log, identities,
container configuration and final state, Docker diff, the candidate and
controlled manifests, and EVIDENCE.sha256. In case of a failure earlier
in the run some later records will not exist. Diagnostic logs are retained
on both success and failure. The runner cleans up only its own labeled
container, network and image tag; it does not prune unused images, volumes
or caches. An interrupted or failed cleanup is a failed qualification,
not an authorization to remove unrelated resources.

A live bootstrap source or trust mismatch is a meaningful fail-closed
result. Do not adjust any accepted hashes or patch compatibility checks to
obtain a pass.

## Local development validation and limitations

Bash syntax, Python parsing and 28 synthetic evidence-verifier tests were
checked in the authoring environment. This environment had no Docker or
Podman executable. The actual image build, runtime isolation and real
network repository qualification must therefore be exercised on Denali.
No privileged preflight, normal installation or production image activation
has been performed by the authoring environment. RI-I06c acceptance and
baseline commit are explicitly deferred until the formal evidence is reviewed.
