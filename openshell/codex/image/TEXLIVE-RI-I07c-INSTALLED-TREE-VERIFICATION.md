# TeX Live RI-I07c — Independent installed-tree verification

**Qualification:** RI-I07c (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; six accepted installer security patches

**Technical qualification date:** 2026-12-18 (Denali local date)

**Status:** Denali fixture qualification passed within its defined scope;
pending permanent evidence preservation, project owner acceptance and Git
baseline commit.

## 1. Purpose and scope

RI-I07c implements the independent installed-tree verification increment
under accepted design decisions RI-DD-23 through RI-DD-28. The verifier is
separate from the controlled installation bootstrap and the Perl installer.
It checks the result of a fresh, completed TeX Live installation against
the original invocation evidence, checks the persisted tree, and exercises
the installed tools through controlled functional probes.

The accepted starting Git baseline is:

```
9d40d066e061140616375c3a8a4b21ea9a17bc4e
Integrate and qualify controlled TeX Live installation invocation
```

RI-I07a qualified source-level installation completion controls; RI-I07b
integrated the sixth patch, ordered completion evidence and supervised
installation invocation. RI-I07c adds only the following proposed baseline
files, relative to `openshell/codex/image/`:

- `verify-texlive-installation.py`
- `tests/test-texlive-installation-verification.py`
- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md`

The existing bootstrap, all six security patches, trust inputs, profile
template and renderer, destination validator, production Dockerfile, build
procedure and OpenShell integration remain unchanged. The candidate
README, manifest, archive, historical runner and original execution log
are qualification evidence retained outside Git.

RI-I07c qualification is ordinary-user, non-installing and fixture-based.
No real TeX Live executable, actual installation or privileged execution
is authorized or qualified by this increment. RI-I07d is the subsequent
actual authenticated unattended installation and installed-tree verification
increment, subject to its own authorization and qualification.

## 2. Fixed verification interface and trust boundary

For the future isolated RI-I07d verification run, the production interface is:

```text
/usr/bin/python3 -I -B /opt/bipp-qualification/verify-texlive-installation.py --evidence-dir /opt/bipp-qualification/evidence
```

The sole permitted argument is one canonical absolute evidence directory.
There are no public CLI overrides for the installation prefix, year,
architecture, expected bootstrap identity, executable paths, trust policy,
ownership, privilege or fixture mode. The fixed production policy is:

| Property | Value |
|---|---|
| Prefix | `/usr/local/texlive` |
| Installed release | `/usr/local/texlive/2026` |
| Architecture | `x86_64-linux` |
| Required bootstrap mode | `--install` |
| Expected bootstrap Git baseline | RI-I07b, `9d40d066e061140616375c3a8a4b21ea9a17bc4e` |
| Expected bootstrap SHA-256 | `61aaa43515f129702bbe6bded9f633a5e2ecce2d2e25aea0d025d58ad95d62a8` |

The future trusted launcher must identify the exact image and invocation,
verify the controlled source, and capture the complete original merged
stdout/stderr stream and actual process exit status. The root-owned
evidence directory must be outside the installed prefix. Required files:

- `installation.log`: the original complete output, including the replay
  of child output after the child exits, supervisor evidence and terminal
  bootstrap completion marker.
- `installation-status.json`: the exact status contract, written after
  the real bootstrap terminates and capture is complete.

The status contract has the following exact keys and value requirements:

| Key | Requirement |
|---|---|
| `schema` | `bipp-texlive-installation-evidence-v1` |
| `bootstrap_baseline` | Exact RI-I07b Git identity above |
| `bootstrap_sha256` | Exact RI-I07b bootstrap SHA-256 above |
| `mode` | `--install` |
| `year` | String `2026` |
| `repository` | Canonical HTTPS URL ending in `/tlnet`, without trailing slash or credentials |
| `exit_status` | Integer zero, not a Boolean |
| `log_sha256` | Actual SHA-256 of the original captured log |

The repository URL is an actual invocation value, not a separate
repository chosen by the verifier. Duplicate JSON keys, extra fields,
incorrect identities, missing evidence or mismatching log digests fail.

The status file and digest are consistency controls, not an independent
signature or proof of origin. Trusted external capture, association with
the exact installation invocation and preservation outside the disposable
container are indispensable. Neither reconstructing a transcript from the
installed database nor using a new repository preflight is acceptable.

## 3. Independent completion-evidence verification

The verifier parses the original log independently of the bootstrap and
requires its ordered installation contract:

1. Exact authenticated repository release 2026 marker.
2. Nonempty, strictly ordered selected package name/revision records.
3. Selected package count and SHA-256 summary, independently recalculated
   over each ASCII name, TAB, revision and LF.
4. Approved profile and destination gate marker.
5. Matching reconciled package count and SHA-256 summary.
6. Installer completion marker.
7. Matching supervisor verification evidence.
8. Final authenticated installation completion marker.

A contradictory result, missing, duplicate, malformed or out-of-order
contract record, explicit failure or observational stop, or nonempty
output following the terminal success marker is rejected. Administrative
records cannot be selected. The expected closure comes from this actual
run's evidence, not from the persisted local database or a fixed earlier
reconnaissance package count.

## 4. Independent structural verification

All structural checks precede execution of installed commands. The
verifier parses the actual persisted TLPDB data independently of the
upstream Perl modules.

### 4.1 Selected packages and administrative metadata

- The selected package names and revisions must reconcile exactly with
  the emitted expected package manifest.
- The two administrative records are checked separately, without payload
  or revision, for release, minimum release, native architecture and
  effective approved database options. The persisted repository must
  match the invocation URL.
- Additional scheme metadata is permitted only for fileless `scheme-*`
  records without actions, with dependencies fully covered by the
  installed selected closure or other fully covered schemes. Uncovered,
  cyclic or additional payload packages fail; the selected full scheme
  must be present. Supplemental schemes are recorded separately.
- The persisted individual `tlpkg/tlpobj/*.tlpobj` records are checked
  semantically against the local database. Required records must exist;
  unrelated records and discrepancies are rejected.

### 4.2 Profile, payload and generated state

The regenerated installation profile is compared semantically against
the approved profile and applicable database settings. It is not expected
to be a byte-for-byte copy of the original template.

Recorded main and binary payload paths must exist and satisfy the path
policy; source and documentation file lists are not permitted under the
approved split, no-source/no-documentation profile. Empty package files
can be legitimate. Critical files must be nonempty.

The required directory layout, architecture, release file, configuration,
database, filename index, language configuration, generated system
formats and font map, and executable permissions must be present. If
ConTeXt is selected, its requisite executable identities are required.

### 4.3 Ownership and confinement

The production prefix and required ancestry must be trusted and root-owned.
The physical tree is inspected without following directory links during
traversal. The checks refuse:

- Group/other-writable regular files or directories, paths modifiable by
  the verification user, and set-id regular files.
- Unapproved file types, invalid paths and residual temporary
  installation directories or databases.
- Dangling or escaping symbolic links and external hard links.
- Invalid, oversized, empty or nonregular critical database, profile
  and evidence inputs.

Internal links and internal hard links are supported when compliant.
Critical evidence and metadata files are opened without following final
symlinks. Required paths and link targets are resolved within boundaries
and checked against the inspected inventory.

The verifier captures path/stat/link-target metadata of the complete
inspected tree and compares it before and after functional verification.
Access times are intentionally excluded. This detects metadata changes,
not cryptographic modification of every file's contents.

## 5. Independent functional verification

### 5.1 External isolation requirement

The actual verifier is intended to run as an ordinary, non-root user
inside a separate disposable verification container:

- No network connection (`--network none`).
- No capabilities (`--cap-drop ALL`).
- No-new-privileges.
- No host mounts, credentials or unrelated services.
- A read-only root filesystem with private writable temporary space is
  recommended.
- No concurrent privileged writers or other users able to modify the
  installed tree or evidence.
- Clean external launcher environment and trusted verifier/base-image
  executable ancestry.

The verifier checks the Linux x86-64 platform, non-root real/effective UID,
loopback-only interfaces, zero effective/permitted/ambient capabilities
and no-new-privileges before processing production installation evidence.
It cannot create its own isolation or retroactively protect interpreter
and loader startup. Those responsibilities remain with the trusted launcher.

### 5.2 Controlled tool execution

The verifier uses absolute installed executable paths, a fixed PATH
(qualified binary directory, then `/usr/bin` and `/bin`), private HOME,
TMPDIR and XDG directories, and no caller TeX environment overrides.
It disables on-demand format generation and does not run repair, update,
remote tlmgr queries or installation commands.

Kpathsea must resolve the expected system and private user paths,
restricted shell-escape configuration, required packages and Latin Modern
OpenType font, generated system LuaLaTeX format and generated system font
map, from the intended installation rather than a host TeX tree.
LuaLaTeX and tlmgr version/installation identity are checked.

The functional document exercises LuaLaTeX, fontspec, biblatex/Biber,
makeindex, glossaries and resolved cross-references. A second fixture
exercises latexmk multipass processing with rc files disabled. Both
documents run with shell escape disabled. The verifier checks required
bibliography/index/glossary results, final logs, cross-reference data,
recorder file inputs, nonempty PDF envelopes and actual PDF text markers
with resolved cross-reference text.

PDF text verification requires the trusted base-image utility
`/usr/bin/pdftotext` in the future disposable qualification container.
This is a qualification-only dependency (for example poppler-utils in a
Debian-derived base image), not a decision to add Poppler to the
Boomaga-IPP application or production image. The fixture suite substitutes
that executable, as it does the TeX executables.

### 5.3 Supervision and terminal result

Commands use bounded execution time and output, closed stdin and
separate process groups. Nonzero exit, interruption, timeouts,
lingering groups, missing or malformed outputs and unacceptable recorder
inputs cause failure. Process groups do not constitute a security sandbox;
container isolation and reaping detached descendants remain launcher
responsibilities.

Private functional resources are removed on ordinary completion, the tree
metadata is compared again and original installation evidence is rechecked.
Only then does the verifier emit:

```text
PASS: independent TeX Live 2026 installed-tree verification completed
```

Intermediate PASS messages are not final acceptance. Failure returns
nonzero; no automatic repair, rollback, deletion, resume or format
regeneration occurs. Abrupt SIGKILL cannot guarantee Python cleanup.

## 6. Denali qualification procedure and results

The qualification runner checks the exact clean accepted Git baseline and
controlled baseline artifact digests before and after execution, verifies
the candidate SHA-256 manifest, validates Python syntax and executes a
private fixture suite as the normal user. The operator also validates
the candidate archive and Bash runner syntax before running the runner.

The harness invokes the verifier via its private Python fixture policy,
not via a production CLI override. The synthetic persisted metadata and
bootstrap evidence are constructed independently. Controlled executable
substitutes exercise the real subprocess supervision and verification
logic; runtime isolation tests use controlled interface/status data. No
normal installation, real TeX executable, live repository acquisition or
privileged execution occurs.

Denali qualification environment:

- Linux x86_64
- Python 3.14.10
- Git 2.56.1
- Ordinary user, private fixture workspaces
- Git `main` synchronized with `origin/main` at the accepted RI-I07b
  starting baseline; no changes before or after qualification

The original transcript reports the following complete sequential groups:

| Tests | Scope | Passed |
|---|---|---:|
| IV-01 | Original log/status, ordered release and completion evidence, digest and trust controls | 45/45 |
| IV-02 | Persisted database record parsing and malformed input rejection | 23/23 |
| IV-03 | Selected package and individual record reconciliation | 7/7 |
| IV-04 | Administrative and additional scheme metadata | 23/23 |
| IV-05 | Layout, required files, trusted ownership and permissions | 11/11 |
| IV-06 | Path, link and residual installation state controls | 12/12 |
| IV-07 | Persisted profile, configuration and generated system formats/maps | 38/38 |
| IV-08 | Functional command and generated-content checks | 19/19 |
| IV-09 | Failure, interruption, timeout, mutation and cleanup | 11/11 |
| IV-10 | Final positive control, runtime isolation and fixed CLI | 11/11 |
| **Total** | **Sequential assertions** | **200/200** |

The original Denali success records are:

```text
1..200
# 200/200 passed; synthetic installed trees and executable substitutes; no actual installation or privileged execution
PASS: 200 sequential assertions; fixture workspaces removed
PASS: RI-I07c independent installed-tree verifier fixture qualification; 200 regression assertions; no actual installation, real TeX invocation or privileged execution
```

The complete test record was checked for consecutive numbering and all
candidate and baseline digests were reverified after testing. Git status
remained unchanged. The pasted Denali assertion labels match the local
candidate qualification record after normalizing the visible TAB/space
differences introduced by terminal text presentation.

## 7. Controlled artifacts and retained evidence

Candidate archive:

```text
1c98c56e744ca337ad708b9be9739b95a15ee58c9aaad2b646ea312690b4f6e0  texlive-RI-I07c-candidate.zip
21500c72ccc0931e7f1490beaa28f54d6f8e8cd40815d1f4194670fdf468a701  SHA256SUMS
```

The exact qualified candidate contents are:

```text
24b5ecaeba13b3ebf287162b51c6f785cbc5c38e9c06f9539a2979b2b3be2508  README.md
6e706f793ad8c19b637daf3f079ad5086704a5394fe68b81290ae43c13e110b4  verify-texlive-installation.py
4b5bf8e04344185ff7ef1558ee2f5f3f559080f3d308edcf8543d8de1b0c51f4  test-texlive-installation-verification.py
fcfdd7ab5f9e6057a6a353bdc1e2ae11d8145b66d364c21b7f7eab20566e52ac  qualify-texlive-RI-I07c.sh
```

Original Denali qualification log:

```text
/tmp/bipp-texlive-RI-I07c.MN8kIRt8.log
```

The log's raw SHA-256 must be obtained from the original file on Denali
during evidence preservation; a pasted terminal transcription does not
establish that raw digest.

Permanent evidence directory outside Git:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/RI-I07c/
```

Retain the archive, original log, verifier, reusable harness, historical
runner, README and SHA256SUMS as byte-verified copies. The preservation
procedure verifies the original completion and sequential assertion
record, checks the controlled artifacts against the accepted candidate
digests and produces the raw evidence digests for baseline identification.

## 8. Qualification disposition and remaining limitations

The Denali result supports acceptance of RI-I07c and implementation of
RI-DD-23 through RI-DD-28 within the defined independent verifier fixture
scope. Project owner acceptance and a separate Git baseline commit are
required.

Important limits:

- The selected package manifest authenticates expected name/revision
  identity through the qualified installation protocol; it is not an
  independently authenticated list of every installed payload file or
  supplemental scheme revision.
- The prior security controls verify authenticated repository package
  containers during installation. RI-I07c checks persisted structure,
  presence and consistency; it does not compute or authenticate every
  installed file's bytes or reject all generated/unlisted files.
- Synthetic database records, executable substitutes and simulated
  isolation status cannot establish compatibility with the actual
  post-installation tree, real TeX programs, PDF output or the actual
  isolated container runtime.
- Actual completion evidence acquisition, provenance, and execution under
  the real isolation conditions remain to be demonstrated.

RI-I07d must qualify the actual authenticated unattended installation in
a dedicated disposable container, preserve the original invocation
evidence and run the independent verifier against the real resulting
tree under its qualified boundary. A failed verification is not an
accepted installation. Any necessary code or policy changes require
controlled review and appropriate regression qualification rather than
weakening or bypassing the verifier.

Actual installation on Denali, production Dockerfile activation, release
image promotion, complete BIPP SRS/UIS builds and OpenShell production
integration remain outside the RI-I07c qualification scope.
