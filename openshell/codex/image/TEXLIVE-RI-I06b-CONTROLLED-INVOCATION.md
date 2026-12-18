# TeX Live RI-I06b — Controlled installer invocation

**Qualification:** RI-I06b (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; accepted five-patch installer source baseline

**Technical qualification date:** 2026-12-18

**Status:** Denali qualification passed within the defined scope; pending acceptance and Git baseline commit.

## 1. Purpose and scope

RI-I06b integrates the previously qualified bootstrap, profile renderer,
destination validator and installation gate into a controlled observational
runtime. It implements accepted design decisions RI-DD-09 through RI-DD-12.

The preceding accepted baseline is:

```text
eaeb4753cb3660978f896dfe1646a1051e575050
Integrate and qualify five-patch TeX Live bootstrap
```

The increment preserves the prepare-only mode while adding a separate
installation-preflight-only mode. It does not enable normal installation,
activate the bootstrap in the production Dockerfile, or authorize execution
against Denali's native TeX Live environment.

The ordinary-user Denali qualification used real signed HTTPS bootstrap
fixtures and an instrumented runtime observer. Actual privileged execution
of the patched installer and live authenticated installation preflight
remain the responsibility of RI-I06c.

## 2. Controlled invocation modes

The public interface accepts exactly three arguments:

```text
install-texlive.sh --prepare-only 2026 HTTPS_REPOSITORY
install-texlive.sh --installation-preflight-only 2026 HTTPS_REPOSITORY
```

Only TeX Live 2026 and the approved HTTPS repository URL grammar are
supported. The runtime branch prohibits an existing production installation
prefix, including a dangling symbolic link. There is no generic argument
passthrough or supported actual-installation mode.

The prepare-only branch retains the RI-I06a authentication, archive
extraction, patch application and source integrity checks. It does not
render a profile or invoke the installer for repository processing.

The observational runtime requires effective UID 0 on Linux x86-64,
a canonical absolute bootstrap path, a controlled PATH and an externally
clean launch environment. The source path, source files and directory
ancestry must be root owned and protected against group and other write
access. Symbolic links, nonregular controlled files, multiple hard links,
unexpected special mode bits and unsafe path components are rejected.

The trusted launcher must establish the clean environment before invoking
Bash without startup files. Checking the process environment inside the
script cannot undo shell or dynamic-loader activity that occurred before
the script began. Root-owned trusted execution infrastructure is within
the assumed trust boundary; this mode is not a privilege-escalation
mechanism. No privileged launch was performed on Denali for RI-I06b.

## 3. Controlled source snapshots and preparation

The runtime takes private snapshots of ten controlled inputs before
network activity:

| Controlled input | SHA-256 |
| --- | --- |
| keys/texlive.gpg | 2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877 |
| keys/texlive-authorized-signers.conf | 0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa |
| texlive.profile.in | 7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff |
| render-texlive-profile.py | 0bdd7610cf231882a59331ee7ca985760e7b9a45f31e6779640d569cd73e2c58 |
| validate-texlive-destination.py | 3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647 |
| patches/texlive-enforce-installation-security.patch | ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f |
| patches/texlive-enforce-repository-release.patch | 698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed |
| patches/texlive-enforce-package-checksums.patch | aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252 |
| patches/texlive-enforce-package-preflight.patch | 975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec |
| patches/texlive-enforce-installation-gate.patch | 7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd |

Directory-descriptor-based traversal and no-follow file opens protect
the source walk. Each snapshot is bounded, checked against its exact
approved SHA-256, and written exclusively in the private workspace.
The root-only runtime uses these snapshots instead of reopening the
original checkout inputs.

The private bootstrap authenticates the installer archive using the pinned
keyring and authorized signer pairs, verifies the signed SHA-512 checksum,
enforces the existing bounded archive policy, applies the five accepted
patches in order, verifies the complete intermediate source states and
performs Perl syntax checks. No security patch was changed for RI-I06b.

The final five controlled source digests are:

| Source | SHA-256 |
| --- | --- |
| install-tl | 3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10 |
| tlpkg/TeXLive/TLCrypto.pm | 0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd |
| tlpkg/TeXLive/TLConfig.pm | ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e |
| tlpkg/TeXLive/TLPDB.pm | a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90 |
| tlpkg/TeXLive/TLUtils.pm | 9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23 |

The prepare-only path retains the seven RI-I06a integrity checkpoints.
The runtime adds a complete runtime-ready source recheck after profile
and validator provisioning and before installer invocation.

## 4. Profile and destination validator integration

The pinned RI-I05a renderer executes against the private approved
template with an explicit environment. The resulting profile must be:

- A regular, single-link file owned by the effective UID.
- Exactly 705 bytes.
- Mode 0600.
- SHA-256
  `a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd`.

The profile is placed at WORK/profile/texlive.profile, separate from the
authenticated installer tree.

The exact 10,056-byte accepted RI-I05b destination validator is
provisioned in a newly created private directory inside the installer
tree at bipp/validate-texlive-destination.py. Any existing entry at
the bipp directory location is refused. The helper is verified again
after provisioning.

The RI-I05c installation gate is responsible for validating the real
effective profile, authenticated package closure and destination
constraints during actual observational installer execution. RI-I06b
qualifies the integration boundary, including the helper bytes and
location, not the actual privileged execution of that gate.

## 5. Restricted installer environment and argument list

The supervisor constructs the following complete environment instead of
inheriting the caller's environment. WORK denotes the generated private
workspace.

| Variable | Value |
| --- | --- |
| PATH | /usr/bin:/bin |
| LC_ALL | C |
| HOME | WORK/home |
| TMPDIR | WORK/tmp |
| XDG_CONFIG_HOME | WORK/xdg |
| GNUPGHOME | WORK/gnupg |
| TL_GNUPGHOME | WORK/gnupg |
| TL_GNUPG | /usr/bin/gpg |
| TL_GNUPGARGS | --no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never |
| BIPP_TEXLIVE_REQUIRE_VERIFICATION | 1 |
| BIPP_TEXLIVE_EXPECTED_YEAR | 2026 |
| BIPP_TEXLIVE_AUTHORIZED_SIGNERS | WORK/inputs/texlive-authorized-signers.conf |
| TEXLIVE_DOWNLOADER | curl |
| TEXLIVE_INSTALL_NO_RESUME | 1 |

The exact installer argument vector is:

```text
/usr/bin/perl
INSTALLER/install-tl
--no-interaction
--verify-downloads
--no-persistent-downloads
--no-prefetch
--no-continue
--no-installation
--bipp-installation-preflight-only
--repository
HTTPS_REPOSITORY
--profile
WORK/profile/texlive.profile
```

INSTALLER denotes the private authenticated and patched installer tree.
The child executes with that tree as its working directory and stdin
connected to /dev/null. No shell expansion of the argument vector occurs.

A successful process exit alone is insufficient. The observer must
report both exact completion lines:

```text
BIPP installation gate: approved profile and destination validated
Not doing installation due to --no-installation, terminating here.
```

The wrapper checks that the production prefix remains absent. An
unexpected prefix causes failure and is not removed automatically. A
successful observational result does not authorize a subsequent
installation, produce an installation token, or retain a prepared
installer tree.

## 6. Process lifecycle and isolation

The runtime launches the installer under a separate process group and
captures combined output in private storage. The supervisor forwards
termination, escalates to SIGKILL after the bounded grace period for a
nonexiting direct child, waits for the direct child and propagates the
exit result. The script's own SIGINT and SIGTERM handlers request
supervisor termination and wait before ordinary workspace cleanup.

The bootstrap checks for a lingering child process group, requests
termination if one is found, and treats an unexpected lingering group
on a normal exit as a failure. GnuPG cleanup targets the private GnuPG
home, and the bootstrap removes its temporary workspace.

These controls address the detached installer process group and
catchable signals under the trusted-installer assumption. They do not
constitute a general-purpose process containment sandbox, prove that
arbitrary descendants cannot establish independent sessions, or
guarantee cleanup after SIGKILL, power loss or host failure.

## 7. Denali qualification

The historical runner was executed as the ordinary Denali user, without
sudo. It verified the clean accepted Git baseline, candidate digests,
retained authenticated archive, all five accepted patches, keyring,
signer manifest, renderer, template and validator.

The archived source fixture was:

```text
install-tl-20261213/install-tl-unx.tar.gz
SHA-512:
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

The runner exercised the unchanged 120-case RI-I06a regression harness
against the candidate, then the 64-case controlled runtime harness.
The latter uses a private fixture UID, trust anchor, destination, real
fixture signer and trusted localhost TLS certificate. The actual
bootstrap authentication, patch applications and Perl syntax validation
execute; only the normal installer child is replaced with an observer
that records the exact invocation and simulates success and failures.
Production CLI rejection tests use unmodified bootstrap source.

| Qualification group | Covered objective | Result |
| --- | --- | --- |
| CI-Q01 | Unchanged prepare-only security and five-patch regression | 120/120 |
| CI-Q02/03 | CLI restrictions and trusted execution boundary | Pass |
| CI-Q04 | Missing, changed or unsafe controlled inputs; snapshot isolation | Pass |
| CI-Q05 | Profile, helper and final-source integrity | Pass |
| CI-Q06 | Exact argument vector, environment and file state | Pass |
| CI-Q07/08 | Child exit, signals, missing completion evidence and prefix rejection | Pass |
| CI-Q09 | Parent signal forwarding, final positive control and workspace cleanup | Pass |
| CI-Q02–09 combined | Signed HTTPS controlled runtime regression | 64/64 |
| **Total** | **Combined ordinary-user Denali qualification** | **184/184** |

The runner verified sequential TAP results, no failed assertions,
unchanged bootstrap workspace and GnuPG agent inventories, unchanged
Git state, and continued absence of /usr/local/texlive.

The historical transcript reports the following final record:

```text
PASS: RI-I06b combined qualification; 184 regression assertions; no privileged execution or normal installer invocation
```

Qualification environment:

| Component | Version |
| --- | --- |
| Bash | 5.3.20(1)-release |
| Git | 2.56.1 |
| curl | 8.24.0 |
| GnuPG | 2.4.9 |
| libgcrypt | 1.12.5 |
| OpenSSL | 4.1.1 |
| Python | 3.14.10 |
| Perl | 5.44.0 |

The preliminary 64-case structural run in the development workspace
substituted transport and signature fixtures because its GnuPG agent
could not start. That run is not formal evidence; the successful real
signed-HTTPS Denali run supersedes it for RI-I06b fixture qualification.

## 8. Configuration identification and evidence

Proposed Git baseline artifacts, relative to openshell/codex/image:

| Artifact | SHA-256 |
| --- | --- |
| install-texlive.sh | ff241be1c287cfc26dc547581d19d9b5354ea2101484c3190d51270673122a18 |
| tests/test-texlive-runtime.py | f544edbe18ab8b773485a54038af65954264d089843ee1092c9d231036500df4 |
| This document | Identified by the accepted Git commit |

The existing five security patches, profile template, renderer, validator,
signer trust inputs and 120-case bootstrap harness remain unchanged.

Retain the historical evidence outside Git under:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I06/RI-I06b/
```

| Evidence artifact | SHA-256 |
| --- | --- |
| texlive-RI-I06b-candidate.zip | 6ce54c26b790fcfdab171f2aa84c1a46dd769b1b97c2a0350b6f6ef6362aa767 |
| install-texlive.sh | ff241be1c287cfc26dc547581d19d9b5354ea2101484c3190d51270673122a18 |
| test-texlive-runtime.py | f544edbe18ab8b773485a54038af65954264d089843ee1092c9d231036500df4 |
| qualify-texlive-RI-I06b.sh | 9b26383597b14e30bae80e7868f132b92019ac31f32f401ff44ea916f7f027f9 |
| README.md (candidate-only) | 680919a484d868dd72e982f23155c4a49a79dc20ed4cb29933352e92fb011dc2 |
| SHA256SUMS | 182b42dcdb2e708d660e1f150dd8f970a09061d8f76a9ced2b5458bdc1bf81b6 |
| bipp-texlive-RI-I06b.WTRg3sJ0.log | Compute on Denali when preserving the original log |

The log's exact bytes are not available in the development workspace;
only its submitted terminal transcript has been reviewed. Record the
original log SHA-256 with the retained evidence before baselining.
Do not substitute a digest of the pasted transcript for that of the
original log.

The historical runner, candidate-only README, candidate ZIP, digest
manifest and execution log are retained outside Git. Only the qualified
bootstrap, reusable runtime regression harness and permanent
qualification document are proposed for this increment's Git baseline.

## 9. Qualification disposition and next increment

RI-I06b is technically qualified within the ordinary-user fixture scope,
subject to project owner acceptance and preservation of the qualification
evidence. The qualification does not establish that the complete real
installer, running as root, can authenticate a live repository and pass
the installation gate.

RI-I06c will address that outstanding observation in a disposable,
trusted image environment using the accepted RI-I06b production
bootstrap without test-only substitutions. The target must remain
absent and no normal installation invocation may be issued.

Unattended installation, installation postconditions, image activation
and eventual OpenShell sandbox qualification remain separate subsequent
increments.
