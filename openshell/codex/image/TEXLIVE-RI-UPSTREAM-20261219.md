# TeX Live 2026 upstream baseline maintenance and RI-I07b correction

**Design decisions:** RI-DD-35 through RI-DD-38

**Technical qualification date:** 2026-12-19

**Status:** Denali ordinary-user and actual authenticated container installation
preflight qualification passed; pending acceptance and Git baseline.

## 1. Purpose and scope

This increment incorporates the RI-I07b installation-child permission
correction, and establishes the authenticated December 19, 2026 TeX Live
installer source inventory as the controlled baseline. It supplements the
existing qualification documentation rather than rewriting its historical
records.

The starting Git baseline is
`c21780301902e861ed0528dd6c67bf4c109c5ac3`, which contains the corrected
RI-I07c independent installed-tree verifier. That verifier and its regression
harness are unchanged. All six accepted installation security patches,
authorized signing key material, profile, renderer and destination validator
retain their accepted bytes. The production Dockerfile and image build
procedure are unchanged.

The qualification is limited to the corrected bootstrap, its regression
harnesses, authenticated installer preparation, and authenticated installation
preflight in a restricted container. It does not establish the correctness
of a new complete installed tree, qualify a normal installation using the
corrected bootstrap, or activate the BIPP production image.

## 2. RI-I07b permission correction

The original RI-I07d installation passed the authenticated installation and
installation-completion checks for 5338 selected packages, but subsequent
independent verification did not complete. The first offline verifier exposed
an installation-gate transcript interpretation defect, corrected separately
in RI-I07c. The corrected verifier was able to parse the original transcript
but the second continuation encountered permission denied at
`/usr/local/texlive`.

The preserved, read-only installed-tree diagnostic identified restrictive
permission modes on root-owned persistent directories and regular files.
The bootstrap and observer had both used umask 077; the installer child
inherited that mask even for an actual installation. Shared installation
directories must be traversable and installed files readable by ordinary
users while bootstrap private resources remain protected.

The correction explicitly selects the child-process umask in the supervised
Python subprocess launch:

```python
umask=0o022 if actual else 0o077
```

Only the actual installer child uses 022; the bootstrap, supervisor, private
workspace creation and preflight child retain 077. This does not change the
caller's umask, relax the independent verifier, perform a recursive permission
repair, or modify any retained installation. Files created by the actual
installer inside the private workspace can have more permissive individual
mode bits but remain protected by its mode-0700 ancestry.

The qualified runtime harness includes six mode/caller-umask assertions
covering both runtime modes with caller masks 000, 022 and 777. These are
fixture tests, not execution of an actual installation. A fresh actual
installation and independent unprivileged verification are required to
demonstrate persistent tree permissions and functionality.

The original permission diagnostic is retained under:

```text
Qualification/TeX-Live/2026/RI-I07/RI-I07d/diagnostics/permissions/
bipp-texlive-RI-I07d-permissions.nLJ6Zx9c.log
SHA-256 af255d7b0ecfffccb4069f3258713653bc5ffddab6611273552b012bca8a3845
```

## 3. Upstream installer source inventory

The December 19 authenticated upstream archive was independently reviewed
against the authenticated December 13 reference. Five source files changed:
`tlpkg/TeXLive/TLPDB.pm`, `tlpkg/TeXLive/TLPOBJ.pm`,
`tlpkg/TeXLive/TLDownload.pm`, `tlpkg/installer/ctan-mirrors.pl` and
`texmf-dist/scripts/texlive/tlmgr.pl`.

All six patches apply without alteration. Only the TLPDB module advances a
previously controlled patch checkpoint digest. The catalogue serialization
change omits descriptive catalogue fields from the main database. A
round-trip probe verified preservation of the tested package identities,
revisions, dependencies, container sizes and SHA-512 checksums, file
inventory, and administrative records. The probe and source review bundle
are retained as qualification evidence outside Git.

The bootstrap now embeds a canonical full relative source manifest of
84 regular files, with expected SHA-256 digests and owner-executable bits.
The corresponding 13 directories are derived from these paths. It checks
presence, types, ownership, prohibited modes and links, contents, and
unexpected files or directories. The source manifest is not obtained from
the network or dynamically authorized. The controlled expected digests of
the five patch-modified files advance at the predetermined patch boundaries.
The release-specific security patches themselves remain pinned.

Eight complete checkpoints cover pristine, patch-1 through patch-6, and
final, and a ninth runtime-ready checkpoint permits solely the pinned
nonexecutable destination validator and its containing directory (85 files,
14 directories). Seven Perl syntax checks cover the five patch-modified source files
(including the installer) and the additional reviewed support modules
TLPOBJ and TLDownload.

The security boundary is controlled relative content and owner-executable
state, not archive timestamp, root directory name, compression metadata,
or exact group/other read and execute bits. Rewrapping identical authorized
content is permitted only after authenticating the actual fetched archive.
New content, unexpected or absent entries, disallowed file types,
unexpected directories, prohibited mode bits, or incorrect executable state
must fail closed. The December 13 archive is a superseded source fixture,
not an alternative authorized production baseline. Authenticating a newly
signed upstream archive does not by itself authorize changed source content.

The qualified archive SHA-512 observed in both live runs is:

```text
bc7b26d7f0e713bd306c9d6903e0b406039a217a757d5cc8aeb001c4206873186205f1a4aa61571d4b732d1ec62e997820fb643cf2ecc2d1960a0ce2a3671374
```

Authorized signer pair:

```text
C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC
D8F2F86057A857E42A88106A4CE1877E19438C70
```

## 4. Ordinary-user regression qualification

The Denali runner independently authenticated the retained archive,
reconstructed the six-patch source sequence, and verified the exact
reference content and intermediate manifests. It used private copies of
the four historical standalone harnesses that depend on the TLPDB digest,
updating only the appropriate source digest literal; the historical
harness logic and committed inputs were not edited. The expanded bootstrap
tests retain applicable earlier cases and add complete-content and
runtime-ready checks, including unexpected paths, modes, supporting module
mutations and rejection of superseded source content.

| Suite | Passed |
| --- | ---: |
| Historical cryptographic verification | 104 |
| Secure downloader | 20 |
| Historical cryptographic integration | 18 |
| Repository release enforcement | 36 |
| Package checksum enforcement | 44 |
| Authenticated repository integration | 30 |
| Selected-package preflight | 80 |
| Installation gate | 75 |
| Installation completion | 109 |
| Complete-source bootstrap | 153 |
| Controlled runtime including permission correction | 116 |
| Total | 785 |

All 785 sequential assertions passed across eleven TAP groups. The two
local HTTPS fixture server BrokenPipeError messages occurred during
negative TLS tests; the associated assertions passed. They are retained
in the original log. The genuine live installer archive was successfully
authenticated, six patches and eight complete inventory checkpoints
passed, and no installer invocation for installation or preflight occurred
during this live prepare-only test.

The runner verified historical qualification evidence and preserved the
host prefix and Git baseline. The ordinary-user log is retained as
read-only evidence with the complete candidate ZIP, input manifests,
source review archive, exact diffs, and historical runner.

## 5. Actual authenticated container preflight

The subsequent qualification completed RI-DD-38 using the same exact
qualified bootstrap and eleven unchanged controlled input files on
December 19, 2026. The qualification image extended the previously
qualified immutable Ubuntu-based OpenShell linux/amd64 base:

```text
ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e
base image ID: sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf
qualification image ID: sha256:c73aab8a932d35e47dde89ce6243d7c3d29f7be48fdfdf00265323bfda323c82
container ID: 65222b004f737b13b77ad58102d7ccd7da3db3db3e0d09b03ba354263f70234d
```

The qualification runner passed all 42 synthetic evidence-verifier
assertions, then verified the actual image identity and isolation before
starting the container. Actual execution used effective root with all
capabilities dropped, no-new-privileges, default seccomp filtering,
private namespaces, no host mounts, no published ports and a dedicated
local outbound bridge. APT dependencies were recorded but not frozen;
the bridge is not a destination allowlist. The container root filesystem
was writable for private temporary state and actual capacity observation.

The only installer operation was the controlled bootstrap invocation:

```bash
/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C \
    /bin/bash --noprofile --norc /opt/bipp-texlive/install-texlive.sh \
    --installation-preflight-only 2026 \
    https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

| Actual preflight observation | Result |
| --- | --- |
| Authorized installer signature and archive SHA-512 | Passed; same archive as ordinary-user live preparation |
| Ordered patch applications | 6 of 6 |
| Complete inventory checkpoints | 9 of 9 |
| Perl syntax checks | 7 of 7 |
| Controlled profile and destination validator | Verified; 21 profile settings |
| Repository release | Authenticated 2026 |
| Selected packages | 5339 |
| Required main containers | 5339 |
| Required source/doc containers | 0 / 0 |
| Selected installed bytes | 5007253504 |
| Required capacity including 1024 MiB reserve | 6081740800 bytes |
| Available capacity | 1416985309184 bytes |
| Destination | Fresh; absent before and after |
| Installer and attached Docker exit | 0 / 0 |
| Private workspaces and GnuPG agents | Absent after execution |
| Controlled inputs and host native executable identities | Unchanged |
| Git baseline and working tree | Unchanged |
| Dedicated qualification resources | Removed |

The increase from 5338 to 5339 packages is a live repository observation;
the package closure count is not pinned to a stale snapshot. Required
container metadata is verified against the actual authenticated repository.
The read-only preflight is not a package download, extraction, installation,
completion or installed-tree functionality test.

The final Docker diff contained only the Docker init executable and parent
directory changes. There were no persistent changes beneath the installation
prefix or the control directories. The historical RI-I07d resources were
not used by this run. The runner reported:

```text
PASS: RI-DD-38 actual authenticated container installation preflight; qualified 20261219 complete source content; no normal installation invoked; dedicated resources removed
```

## 6. Controlled candidate artifacts and evidence

Proposed Git changes are restricted to these implementation artifacts and
this supplementary document:

| Path relative to openshell/codex/image | SHA-256 |
| --- | --- |
| install-texlive.sh | d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a |
| tests/test-texlive-bootstrap.py | 99c4d6a050d7deffb8eca5904b5b3bb172896b45aca52495fe769da9e9d44263 |
| tests/test-texlive-runtime.py | 1260018aa7c684f4f4d698add16e656f1b184b7080608dcf56b49d6f90f3d49a |

Preserved evidence root, relative to the Boomaga-IPP project directory:

```text
Qualification/TeX-Live/2026/RI-I07/RI-upstream-20261219/
```

| Evidence | SHA-256 |
| --- | --- |
| texlive-RI-upstream-20261219-candidate.zip | b84572c0df9bf093daee7b7be947184ef1c91ebdec07999b35b67a0b659479c6 |
| bipp-texlive-RI-upstream-20261219.EYzLFIpq.log | 430665414ea10ebc52d7dd1977285059bcd09eee4bf333fff102e1d6252956c6 |
| SHA256SUMS | ef82e2b1fd4f17dd6aab95c5b1ec7a865b755ecf311535ba7ae4f788570a9f92 |
| UPSTREAM-CONTENT.sha256 | 61bf8bda4688aff5ebc9e1d2b1d98ffe5c3ff5954a408e1198f8bbbedce2e7cf |
| CHECKPOINTS.sha256 | 98be141e7ed6da44d296c3fa1d68541f43b25c42f01363054ef82ffdd91cbc70 |
| texlive-upstream-20261219-review.zip | 97e8cd07eed3f34e3567d84be560023701204c4aad5ca27ff00f152c90c333eb |
| texlive-RI-upstream-20261219-preflight.zip | aad6e65e45987181a291415ea84e86d4ef933a87a52f124ad881ce461567b63f |
| Preflight candidate SHA256SUMS | ebc39ba3984f3043ecfce984af46ed7c6228fc423e71270ceb313f22084e555a |
| container-preflight/run.xh3JZwpE/EVIDENCE.sha256 | 72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047 |
| container-preflight/run.xh3JZwpE/runtime.log | 03593fa401bf20f535398f8ddb69e9d7b7822901eeaf0f0871ed84c387aeb353 |

Keep exact historical ZIPs, reports, checkpoint manifests, source review,
qualification runners, probe, raw logs, and the complete run evidence
outside Git. The preflight archive is to be preserved alongside the
preflight run, not inside the hashed run evidence inventory.

## 7. Disposition and remaining qualification

The ordinary-user and actual authenticated container-preflight evidence
supports acceptance of RI-DD-35 through RI-DD-38 within their defined scope.
It supports baselining the corrected and reviewed bootstrap and updated
regression harnesses after explicit acceptance.

The actual installation-child umask correction remains qualified at the
fixture/regression and integrated preflight level, not by a corrected
actual installation. A new, separately controlled RI-I07d installation
followed by independent offline installed-tree verification as an
unprivileged user is required. Do not repair or resume the old restrictive
installation to claim successful qualification. Retain prior failure records
and resources for explicit disposition. The new actual installation must
use an authenticated source matching the reviewed complete inventory; a
further upstream content change requires review, not bypass of the
source integrity policy.

Production OpenShell image activation and BIPP specification-development
environment qualification remain outside this increment.
