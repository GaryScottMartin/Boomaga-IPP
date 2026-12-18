# TeX Live RI-I06c — Authenticated installation preflight

**Qualification:** RI-I06c (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; accepted five-patch installer and controlled invocation

**Technical qualification date:** 2026-12-18

**Status:** Denali qualification passed within the defined scope; evidence preserved; pending project owner acceptance and Git baseline commit.

## 1. Purpose and scope

RI-I06c implements accepted design decisions RI-DD-13 through RI-DD-16
and closes the outstanding actual authenticated installation-preflight
observation from RI-I06b. It exercises the unmodified accepted bootstrap
as effective root in a dedicated, disposable Linux AMD64 container
constructed from the intended OpenShell base image.

The preceding accepted Git baseline is:

```text
d02883da7b99f8ef8eca328859649f7157f777ce
Implement and qualify controlled TeX Live installer invocation
```

The qualification uses the genuine TeX Live distribution signer,
live HTTPS repository, authenticated installer archive, five security
patches, production profile template, renderer and destination validator.
No fixture signer, substituted installer, source instrumentation or
alternate destination is used. The accepted bootstrap and all its
production inputs remain unchanged.

The scope is limited to observational installation preflight. Normal
installation, package-container download and installation qualification,
installation postconditions, inclusion in the production Dockerfile,
production image activation and eventual OpenShell sandbox qualification
remain outside this increment. A preflight pass is not authorization
to perform an installation.

## 2. Dedicated qualification build (RI-DD-13)

The historical runner executes as the ordinary Denali user with existing
access to the local Docker daemon. It is not run using sudo. Access to
the Docker daemon itself remains privileged; this qualification does
not establish the security of Docker as a general-purpose sandbox.

Before building, the runner verifies the candidate manifest, exact
local HEAD and origin/main references, clean Git status, and absence of
the native installation prefix. It extracts the eleven controlled files
directly from the accepted Git commit into a private build context,
rather than copying potentially modified checkout files. Each extracted
blob must match the exact SHA-256 in CONTROLLED.sha256.

The locally reconnoitered base tag was resolved to one matching full
repository digest and image ID:

```text
ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e
sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf
```

The runner checked that the digest and local tag identified the same
Linux AMD64 image, with no declared volumes or ONBUILD instructions.
It used the digest-qualified reference, local Docker driver and explicit
Linux AMD64 platform, not a mutable base tag. Build steps were run with
no cache reuse. The dedicated Dockerfile installed or updated required
utilities from the base's configured APT repositories and tested the
Python and Perl prerequisites. It copied the controlled files as
root-owned image data with protected ancestry.

The actual build generated this dedicated image and tag:

```text
openshell/bipp-texlive-ri-i06c:1SgtOhPP
sha256:0c669d4c6dc7a43ef94f744dff659cfc2570b6cce99933b8ee90552448cc3068
```

The base image identity is fixed for this run. APT repository snapshots
are not fixed, so byte-identical future image builds are not asserted.
The complete build log and runtime package inventory are preserved.
The existing production Dockerfile, image build procedure and deployed
OpenShell resources were not modified by the qualification runner.

## 3. Restricted container execution (RI-DD-14)

The local Docker client is launched with a private CLI configuration
and explicit local Unix socket. The qualification runtime is created
before starting it so its inspected configuration can be verified.

The verifier requires the expected image, container and run-label
identities; effective UID/GID 0:0; a nonprivileged container; all Linux
capabilities dropped; no-new-privileges; private PID, IPC and cgroup
namespaces; the dedicated local bridge; no host data mounts, Docker
socket, device assignments or published ports; and the exact observer
argument vector. The root filesystem remains writable for the
bootstrap's private temporary files and real destination observation.

The dedicated local bridge is not a strict network destination
allowlist. Docker-managed system files and init infrastructure are not
host data mounts supplied by the qualification runner.

The actual container was:

```text
3ddf41b291507dbd032729158b03332492b5a3a85e963744f3eeb79b05c2d48f
```

Its observed Linux process restrictions were:

```text
Uid:          0 0 0 0
Gid:          0 0 0 0
CapInh:       0000000000000000
CapPrm:       0000000000000000
CapEff:       0000000000000000
CapBnd:       0000000000000000
CapAmb:       0000000000000000
NoNewPrivs:   1
Seccomp:      2
```

The observer verifies controlled input hashes, root ownership, regular
file types, link counts and protected ancestry before and after the
bootstrap. It records the initial and final absence of the installation
prefix, bootstrap workspaces and live GnuPG agents.

## 4. Actual accepted bootstrap invocation (RI-DD-15)

The only actual bootstrap operation during the qualification is:

```bash
/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C \
    /bin/bash --noprofile --norc /opt/bipp-texlive/install-texlive.sh \
    --installation-preflight-only 2026 \
    https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

The RI-I06b bootstrap controls the installer arguments and environment,
including the strict no-installation mode. The separate observer and
evidence verifier do not modify the accepted bootstrap, security
patches or installer sources.

The actual installer archive was extracted into install-tl-20261218.
Its authenticated SHA-512 was:

```text
826b19124159118ef2d5fa5e0fac09301a58424c6faae9df5aef2870968a04e602371ecd9a62c5045cd86b9b4a1cf260a92dc22b85b42c0870261598a6a373b1
```

The accepted signer pair was:

| Fingerprint | Value |
| --- | --- |
| Primary key | C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC |
| Signing subkey | D8F2F86057A857E42A88106A4CE1877E19438C70 |

The five accepted patches were applied in the established order:

1. texlive-enforce-installation-security.patch
2. texlive-enforce-repository-release.patch
3. texlive-enforce-package-checksums.patch
4. texlive-enforce-package-preflight.patch
5. texlive-enforce-installation-gate.patch

All eight complete source-integrity checkpoints passed: pristine,
patch-1 through patch-5, final and runtime-ready. All five controlled
Perl sources passed syntax validation.

The approved profile renderer validated 21 settings and produced the
expected rendered profile digest:

```text
a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd
```

The accepted destination validator was provisioned and verified.
The actual installer authenticated the repository metadata and
confirmed the exact expected TeX Live 2026 repository release.

## 5. Actual selected-package and destination observations

The live metadata and container filesystem observations were:

| Observation | Result |
| --- | --- |
| Repository release | 2026 (authenticated) |
| Platform | x86_64-linux |
| Selected packages | 5338 |
| Required main containers | 5338 |
| Required source containers | 0 |
| Required documentation containers | 0 |
| Selected installed-size estimate | 5031833600 bytes |
| Additional reserve | 1024 MiB |
| Rounded requirement plus reserve | 6105858048 bytes |
| Available capacity | 1405049249792 bytes |
| Installation destination | /usr/local/texlive/2026 |
| Destination validator | Pass; read-only observation |

The required capacity is about 5.69 GiB, compared with about 1308.55 GiB
available in the actual container filesystem at observation time.
The package count and capacity are recorded observations, not fixed
constants expected from future live repository runs.

The installer reported:

```text
BIPP installation gate: approved profile and destination validated
Not doing installation due to --no-installation, terminating here.
PASS: authenticated installation preflight completed for release 2026; no installation authorized or attempted
Bootstrap exit status: 0
```

Docker's attached start returned zero and its final inspected state
was exited, ExitCode 0, OOMKilled false, with no recorded error.
The container timestamps were 2026-12-18T20:24:39.840229101Z
(start) and 2026-12-18T20:24:44.467772472Z (finish).

## 6. Qualification results (RI-DD-16)

The candidate digest, Bash syntax checks and all 28 synthetic verifier
tests passed on Denali before execution of the actual qualification.
The synthetic tests cover verifier inputs and negative cases; they are
not live installer tests and are not counted as live qualification
assertions.

| Group | Qualification objective | Result |
| --- | --- | --- |
| IP-Q01 | Exact clean accepted baseline, candidate and controlled Git input digests; initial host prefix absent | Pass |
| IP-Q02 | Digest-qualified local base, dedicated image and actual tool/dependency environment | Pass |
| IP-Q03 | Inspected runtime isolation and actual root, capability and seccomp observations | Pass |
| IP-Q04 | Authentic installer, signer authorization, five patches, eight source integrity checkpoints and Perl syntax validation | Pass |
| IP-Q05 | Approved profile and destination validator provisioning | Pass |
| IP-Q06 | Authentic exact repository release and selected package closure metadata | Pass |
| IP-Q07 | Fresh destination and validated capacity estimate plus reserve | Pass |
| IP-Q08 | Strict no-installation completion, successful exit, no OOM or residual installation prefix | Pass |
| IP-Q09 | Controlled inputs preserved, workspace and agent cleanup, host prefix and Git unchanged, dedicated resources removed | Pass |

The historical runner reported:

```text
PASS: RI-I06c actual authenticated container installation preflight; no normal installation invoked; dedicated resources removed
```

The host and container installation prefixes remained absent.
The final controlled input digests matched. The observer reported
no residual bootstrap directories or running GnuPG agents. The Docker
diff contained only:

```text
A /usr/sbin/docker-init
C /usr
C /usr/sbin
```

No change to the installation prefix or controlled input directories
was reported. Final filesystem absence and Docker diff alone do not
prove absence of transient writes; the actual qualified observational
installer branch and destination gate form part of the completion
evidence.

The dedicated container and bridge were removed. The dedicated image
was untagged and deleted. The resource inventory verified absence of
the dedicated names; Git HEAD, origin/main and the working tree were
unchanged. Build cache, the base image and unrelated Docker resources
were not subject to pruning.

## 7. Qualification environment and nonblocking observations

| Component | Observed version |
| --- | --- |
| Denali host OS | Arch Linux |
| Docker client/server | 29.10.2 |
| Docker Buildx | 0.39.1 |
| Docker containerd | 2.4.3 |
| Docker runc | 1.6.1 |
| Container OS | Ubuntu 24.04.3 LTS (Noble Numbat) |
| Bash | 5.2.21(1)-release |
| curl | 8.5.0 |
| OpenSSL (curl backend) | 3.0.13 |
| GnuPG and gpgconf | 2.4.4 |
| libgcrypt | 1.10.3 |
| Git | 2.43.0 |
| Python | 3.12.3 |
| Perl | 5.38.2 |
| XZ Utils | 5.4.5 |

The build log includes the mutable base APT dependency resolution, and
the runtime log includes the installed Debian package inventory.

The following observations do not invalidate this qualification:

- Docker emitted InvalidDefaultArgInFrom because the Dockerfile does
  not provide a default BASE_IMAGE. The runner supplied the verified
  full digest reference for the actual successful build; no unpinned
  default was used.
- GnuPG reported that the distribution key was not certified through
  its trust database. The approved policy requires the pinned keyring,
  valid signature and explicit authorized primary/signing fingerprint
  pair, rather than relying on web-of-trust certification. The
  signature and signer authorization checks both passed.
- The Docker diff includes docker-init and its parent directory
  metadata, consistent with the requested Docker init mechanism.
  This is not an installation-prefix or controlled-source change.

The qualification is specific to the environment, inputs, signer and
repository observed in this run. It is not an exhaustive qualification
of Docker security, image supply-chain reproducibility, package
installation, interruption recovery or production OpenShell operation.

## 8. Configuration identification

For permanent configuration control, the proposed Git baseline is a
dedicated subdirectory under openshell/codex/image:

```text
qualification/RI-I06c/
```

It contains the exact eight candidate files without rewriting historical
qualification scripts or manifests. The original candidate README
continues to describe the prequalification state as it existed when
issued; this document records the subsequent result. The runner binds
to the historical accepted RI-I06b commit and is intentionally not
a generic runner for a later HEAD. Any future replay must respect the
original baseline guard or be separately reviewed and qualified. The
production Dockerfile and installation bootstrap are not altered.

| Candidate artifact | SHA-256 |
| --- | --- |
| Dockerfile.RI-I06c | a267de1b361c1f20384c17e1f007263c5143dc33465c33258f5d5ad504daa0ba |
| CONTROLLED.sha256 | 9abb308e5e58fa828667da4a8b13e07b3a5b20b98aa8d10a0fe2718b46736a5a |
| observe-texlive-RI-I06c.sh | ce7c3a92cbe80c2c811981146b2b5dd49502b46b92df9ed20259e2692a8549f4 |
| qualify-texlive-RI-I06c.sh | b94ed5ee5354e71640b9866c1aa246000f106935a248169f7eda2add9058a0e7 |
| verify-texlive-RI-I06c.py | 6fdf683601df6557daffbcc9855b1d402b21c4ee9f3dce3bd7cc66031d9de4b8 |
| test-verify-texlive-RI-I06c.py | 54711a06ffe75c93b2c5271b2f879132ba2d80aab886433c1f8580612f714cde |
| README.md | 5c6a72c7d70f0fcde35e9d428eb9ee8194662a6aa1cba0b19e07bbf492cd8470 |
| SHA256SUMS | 3bd97f87dcd8abfe44096f607e6e2486c188bac2b76d8dae3aac854d08f19fe8 |

This permanent qualification document is proposed at the image
directory's top level and will be identified by its accepted Git
commit. The qualified ZIP, runtime evidence, build logs and container
records remain outside Git.

## 9. Preserved qualification evidence

The original run was retained on Denali under:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I06/RI-I06c/run.1SgtOhPP/
```

All eleven recorded evidence files were successfully checked against
EVIDENCE.sha256. The original candidate ZIP was verified and preserved
in the parent RI-I06c qualification directory.

| Evidence artifact | SHA-256 |
| --- | --- |
| CONTROLLED.sha256 | 9abb308e5e58fa828667da4a8b13e07b3a5b20b98aa8d10a0fe2718b46736a5a |
| SHA256SUMS | 3bd97f87dcd8abfe44096f607e6e2486c188bac2b76d8dae3aac854d08f19fe8 |
| base-identity.txt | 86e88dd8167852490196fb41da90357e6b8ae436a32ff2c848bb852fa0ddc342 |
| build.log | df9d73796906785576af96f7507873093a4d89413dedbb890e7c350411c6dba0 |
| builder.txt | 99b44cc406e587030714d6bc9db2de1c9affdf19db9465d64b40fbd3f6c7a0a9 |
| container-configuration.json | 6144f835976edfbf93624974037fd69eec959089eba0c995b2d56a8b448e4b08 |
| container-diff.txt | b0857d4c6245706bb93ddcdd186d43362c08ac166cb39a38b51eea1a25d4ac56 |
| container-state.json | 94c47d1d2d12e1b011cc52e9b5c836a1f575893ca98fa4b40a7b808a7219eba8 |
| image-identity.txt | 59b504b20632e807bcdc19f92e69e74665aeff9208f5d040316ba164e12363e0 |
| qualification.log | 7397963ec4d58a4c7e8d5011af0405fec907e0f4916cb042adac158a8260d717 |
| runtime.log | 642ffb4f59107ef57ad5f058d1e5f51035bb52bbe0fd604af7fd536f89be3b0d |
| EVIDENCE.sha256 | e8f76391a7743cd67d353b17cc6b6b012f837fd6d2358abe601accd7639915d5 |
| ../texlive-RI-I06c-candidate.zip | 043a09dfc75722f38ad07e3717545c618834b711bc12474884181bca2457fa3d |

The evidence digests above are the original Denali file digests
reported by the successful preservation command, not hashes of pasted
terminal transcripts. The transcripts were reviewed in the authoring
environment, and the original evidence files were verified on Denali.
No independent download or rehash of the original Denali log files
was performed in the authoring environment.

## 10. Qualification disposition and next increment

RI-I06c is technically qualified within the defined actual authenticated
installation-preflight scope, subject to explicit project owner acceptance
and Git baseline commit. The qualification demonstrates the integrated
security controls operating together, without fixture substitutions,
against the live TeX Live 2026 repository in an isolated, root-executing
Ubuntu-based qualification container.

The next increment should address controlled actual unattended installation
as a separate design and qualification activity. That activity must define
the installation invocation boundary, fresh destination and capacity
requirements, behavior on a partial or failed installation, installation
postconditions, verification evidence, and production activation boundaries.
It must not infer installation authorization from this observational pass.
