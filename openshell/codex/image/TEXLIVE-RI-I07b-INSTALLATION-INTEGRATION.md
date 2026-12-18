# TeX Live RI-I07b — Controlled installation integration

**Qualification:** RI-I07b (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; six accepted installer security patches

**Technical qualification date:** 2026-12-18

**Status:** Denali integration qualification passed within its defined scope;
pending preservation of the original qualification log, project owner
acceptance and Git baseline commit.

## 1. Purpose and scope

RI-I07b integrates the RI-I07a installation completion security controls
into the controlled TeX Live installer bootstrap. It implements the
bootstrap integration portion of RI-DD-17 through RI-DD-22.

The preceding accepted Git baseline is:

```
32128eb4e1471ab384f3b6d7d5de038cd39b50db
Implement and qualify TeX Live installation completion controls
```

RI-I06c qualified actual authenticated installation preflight in a
dedicated disposable container using the five-patch installer. RI-I07a
qualified the sixth patch at source and controlled integration level,
including 294 combined assertions. Neither increment qualified actual
unattended installation.

RI-I07b modifies only the following three existing image-directory files:

- `install-texlive.sh`
- `tests/test-texlive-bootstrap.py`
- `tests/test-texlive-runtime.py`

This permanent qualification record is the fourth proposed baseline file.
The six accepted security patches, trust inputs, profile template and
renderer, destination validator, production Dockerfile, image build
procedure and OpenShell integration remain unchanged. The historical
qualification runner, candidate archive, candidate manifest and original
execution log are evidence, retained outside Git.

RI-I07b qualification is intentionally ordinary-user and non-installing.
The new production invocation path is tested by a controlled observer,
not by executing the normal installation child. Its successful qualification
does not authorize an installation on Denali.

## 2. Invocation interface and privilege boundary

The bootstrap accepts exactly three positional arguments:

```text
install-texlive.sh MODE YEAR HTTPS_REPOSITORY
```

| Mode | Behavior |
|---|---|
| `--prepare-only` | Authenticate and extract the upstream installer, apply all six controlled patches and verify the resulting source. No repository package processing or installation. |
| `--installation-preflight-only` | Perform authenticated read-only installation preflight through the controlled installer and destination validator. The production prefix must remain absent. |
| `--install` | Run the controlled strict installer and require source-level completion evidence, zero exit status, expected destination directories and successful private cleanup. |

Only the qualified year 2026 and the constrained HTTPS repository syntax
are accepted. Unsupported modes, extra arguments and unsupported URLs are
rejected. Only the runtime modes require effective UID 0, the exact
controlled PATH, clean launch environment, canonical absolute bootstrap
path, trusted root-owned source ancestry and an absent production prefix.

A trusted launcher must perform the externally clean invocation before
the privileged bootstrap begins. In-script checks cannot undo shell or
loader activity before entry. An ordinary checkout under a user's home
directory is not a trusted root-execution source. No root execution on
Denali is required or authorized by RI-I07b.

The production destination remains `/usr/local/texlive/2026`, beneath
`/usr/local/texlive`. A preexisting prefix, including a dangling symlink,
is refused. This is a fresh-installation policy, not an upgrade, repair
or resume mechanism.

## 3. Six-patch authenticated preparation

All six patch files are pinned by SHA-256 and applied in the accepted
order. The bootstrap verifies the private patch snapshot immediately
before checking applicability and applying it.

| Order | Controlled patch |
|---:|---|
| 1 | `texlive-enforce-installation-security.patch` |
| 2 | `texlive-enforce-repository-release.patch` |
| 3 | `texlive-enforce-package-checksums.patch` |
| 4 | `texlive-enforce-package-preflight.patch` |
| 5 | `texlive-enforce-installation-gate.patch` |
| 6 | `texlive-enforce-installation-completion.patch` |

The RI-I06a authenticated preparation, bounded archive and cleanup
controls are retained. The runtime modes retain the RI-I06b trusted
input acquisition and private snapshot controls.

The complete controlled five-file source state is checked at every
checkpoint:

1. Pristine authenticated installer.
2. After patch 1.
3. After patch 2.
4. After patch 3.
5. After patch 4.
6. After patch 5.
7. After patch 6.
8. Final source state following Perl syntax validation.
9. Runtime-ready source state immediately before controlled invocation
   (runtime modes only).

The final accepted source SHA-256 values are:

```
f04cf1b4f123a0f78791291bbc9a46be10cd62e186728088e6662a49aafdcc74  install-tl
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90  tlpkg/TeXLive/TLPDB.pm
24a694d9b4256b2fdb7fa86e0d7134b9088325ce1708f4dfbdf68610a4cc019a  tlpkg/TeXLive/TLUtils.pm
```

These are the controlled patched files, rather than a digest of every
file in the installer archive. Archive authentication and bounded
extraction remain complementary controls.

## 4. Controlled runtime invocation

Both runtime modes use the same pinned profile template, isolated profile
renderer, validated private output, and pinned destination validator
provisioned at the installer's fixed helper location. The actual rendered
profile remains 705 bytes; the helper remains 10056 bytes. Their SHA-256
values are unchanged from RI-I06b.

The supervisor constructs the child argv from fixed options, rather than
passing through arbitrary caller arguments. The actual-mode argv follows
the absolute Perl interpreter and prepared installer path with:

```text
--no-interaction
--verify-downloads
--no-persistent-downloads
--no-prefetch
--no-continue
--installation
--strict
--repository HTTPS_REPOSITORY
--profile PRIVATE_RENDERED_PROFILE
```

The preflight mode substitutes `--no-installation` and
`--bipp-installation-preflight-only` for `--installation` and
`--strict`. The preflight-only execution still requires both the
installation gate and the upstream observational stop, and an absent
destination.

The child receives an explicit environment: controlled PATH and locale,
private HOME, TMPDIR, XDG_CONFIG_HOME and GnuPG state, the pinned signer
manifest, exact expected repository release, mandatory verification,
curl downloader and disabled resume. The caller's environment does not
become the child environment.

Actual installation does not rely on an earlier observational run.
The authenticated repository, exact release, selected-package metadata,
profile, destination and capacity gate must be checked by the actual
installer before its first persistent destination write. No second
independently resolved package selection is substituted for the source's
pre-write expected inventory.

## 5. Installation completion evidence

RI-I07a produces a canonical selected package manifest from the
authenticated pre-write selection. RI-I07b's supervisor verifies these
records independently of the installer's own digest calculation.

The exact structured records relevant to the supervisor are:

```text
BIPP expected package: NAME<TAB>REVISION
BIPP installation completion: selected N packages; SHA-256 DIGEST
BIPP installation gate: approved profile and destination validated
BIPP installation completion: reconciled N packages; SHA-256 DIGEST
BIPP installation completion: PASS
```

There is one expected-package record per selected package. The canonical
digest input is the concatenation of NAME, a literal tab, REVISION, and a
literal LF for every record, in strictly increasing name order. The
supervisor requires a nonempty inventory, valid package names, canonical
positive decimal revisions, no duplicate identities, and exclusion of
reserved administrative package identities. It uses a streaming SHA-256
digest and count, rather than storing a second full package selection.

The supervisor requires a single selected summary matching its own
count and digest, followed by the successful gate, then a single
reconciliation summary equal to the selected summary, then one exact
completion marker. It rejects malformed structured records, duplicate
records/markers, out-of-order records, missing evidence, incorrect
counts/digests and the exact observational stop in actual mode. Ordinary
non-contract installer log lines may occur between the records and are
not treated as package evidence.

The actual-mode success marker is:

```text
PASS: authenticated installation completed for release 2026; independent installed-tree verification pending
```

This marker additionally requires a zero installer exit status, both
expected installation directories to exist and not be symlinks, and
successful private workspace and GnuPG cleanup. A plausible completion
marker cannot override a nonzero process exit or a failed cleanup.

This checks the evidence contract, not the bytes or functional behavior
of the installed files. The source is authenticated and pinned, and its
selection and reconciliation logic were qualified in RI-I07a. The
independent verifier to be implemented in RI-I07c has a separate scope.

## 6. Supervision and failure disposition

The installer runs in a separately supervised process group. Signals
are forwarded to the child group, waiting for termination and escalating
as necessary. The supervisor rejects a lingering process group after
installer exit. It replays merged stdout/stderr from the private log
after the child exits and validates completion evidence while replaying.

This retains the existing RI-I06b output-buffering arrangement; a
long-running actual installation will not stream detailed installer
progress through this supervisor. Subsequent actual qualification must
capture its complete replayed output for independent verification.

If actual installation fails or is interrupted, the bootstrap preserves
any production destination that has appeared. It neither automatically
deletes nor rolls back that destination and does not resume it. Future
invocations refuse the existing prefix. Private workspace cleanup is
distinct from destination retention. Actual completion success is
reported only after successful private cleanup.

## 7. Denali qualification method

The ordinary-user runner checked the candidate bundle and accepted Git
baseline, including local main and origin/main, clean initial working
tree, absence of the production prefix, and controlled input digests.

It exported the accepted image-directory Git blobs into a private
temporary tree and overlaid the three candidate files. The authenticated
retained installer archive dated 2026-12-13 was checked against its
previously accepted SHA-512 digest and extracted privately.

The first suite used real signed HTTPS test fixtures, a trusted fixture
key and the genuine six-patch application sequence. The second suite
tested the controlled preflight and actual-mode interface, child argv
and environment, trusted-input acquisition, profile and validator
provisioning, supervision, output contract and destination disposition.

The runtime tests intentionally substitute a fixture UID, trust anchor,
TLS trust, private destination and installer-process observer. This
observer is not the normal TeX Live installer. All six real patches and
source integrity checks still execute. The runner did not use the local
structural-only substitution mode.

A separate live ordinary-user preparation invocation used the Princeton
repository without any fixture key or transport substitution. It did not
invoke installation or validate the live package repository year.

Qualification environment recorded in the execution transcript:

| Utility | Version |
|---|---|
| Bash | 5.3.20 |
| Git | 2.56.1 |
| curl | 8.24.0 |
| GnuPG | 2.4.9 |
| OpenSSL | 4.1.1 |
| Python | 3.14.10 |
| Perl | 5.44.0 |

## 8. Qualification results

| Test group | Result |
|---|---:|
| Authenticated bootstrap preparation, BS-Q03 through BS-Q08 | 67/67 |
| Six-patch bootstrap integration, BI-Q02 through BI-Q07 | 58/58 |
| Controlled preflight/runtime regressions, CI-Q02 through CI-Q09 | 65/65 |
| Actual-mode observer additions, IC-Q01 through IC-Q06, including shared final cleanup | 41/41 |
| **Combined** | **231/231** |

The preparation group passed 125 consecutive assertions and the runtime
group passed 106 consecutive assertions. No failed TAP assertions were
present. These results include the sixth patch missing/changed and
application fault cases, source checkpoint faults, actual-mode
invocation and trust controls, and controlled actual-mode evidence.

The actual-mode tests reject missing, duplicate, malformed, unsorted
or invalid expected package records, invalid selection/reconciliation
counts and digests, missing or duplicate gate and completion evidence,
premature completion, observational stop and unterminated records.
They also cover missing/invalid year directories, nonzero or
signal-terminated child exit with apparently valid completion evidence,
cleanup failure, preservation of partial destinations, refusal of
retry, and parent SIGINT/SIGTERM handling.

Final positive controls, private bootstrap directory and GnuPG agent
inventory checks, final Git state and production prefix absence passed.

## 9. Authenticated live preparation

Repository:

```
https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

Observed live installer tree: `install-tl-20261218`.

Authorized signer fingerprints:

```
Primary: C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC
Signing: D8F2F86057A857E42A88106A4CE1877E19438C70
```

The live installer archive SHA-512 observed in the qualification:

```
826b19124159118ef2d5fa5e0fac09301a58424c6faae9df5aef2870968a04e602371ecd9a62c5045cd86b9b4a1cf260a92dc22b85b42c0870261598a6a373b1
```

The recorded GnuPG certification warning reflects the isolated keyring's
lack of web-of-trust certification; authorization rests on the accepted
explicit primary/subkey fingerprint policy and authenticated checksum,
not GnuPG's displayed trust level.

The live check passed all six patch applications, eight complete source
integrity checkpoints and five Perl syntax checks. Preparation completed
without invoking the normal installer. The live package repository release
and package closure were not evaluated by this preparation-only test.

The runner's observed final marker was:

```text
PASS: RI-I07b combined qualification; 231 regression assertions and authenticated live six-patch preparation; no privileged execution or normal installer invocation
```

## 10. Controlled artifact identification and evidence retention

Candidate ZIP SHA-256:

```
6aed62ed41dd17c27c4256a9ecd844599df85d3160a517c316f0480a71df23aa  texlive-RI-I07b-candidate.zip
```

Candidate artifact SHA-256 inventory:

```
27eda97cc6d3d200b4fc54638f5f7baedf65a36362d6795d792c9fd589b4aaa1  README.md
61aaa43515f129702bbe6bded9f633a5e2ecce2d2e25aea0d025d58ad95d62a8  install-texlive.sh
9604ab28a075602f19dbaedb83a257a0222b01f168c2f75cdf595d48287111b8  test-texlive-bootstrap.py
9f2dfb19a2c7bbdae558c67fe2700f50ec3392e1e8ef5d3518442cfe69444c1b  test-texlive-runtime.py
750596d8e2e752d4c6ed3898a9b1e3722cadbe92c7287d71afedfe5fdf60e695  qualify-texlive-RI-I07b.sh
be93c55effad26a60f00945987011dbfac0e5bb233d434c62cb6f8f0b7dcb43c  SHA256SUMS
```

The Denali transcript identifies the original qualification log:

```
/tmp/bipp-texlive-RI-I07b.AaakrPeT.log
```

Permanent external evidence directory:

```
$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/RI-I07b
```

Preserve the original log, exact ZIP, all five candidate artifacts and
the candidate SHA256SUMS manifest as read-only copies; compare copies
against the originals and verify the qualified digests. Recheck the
consecutive TAP sequences, absence of failed assertions, and final
qualification marker from the retained original log.

The raw log SHA-256 is not inferred from the pasted transcript. Compute
it from the actual preserved file and record it in the evidence record
and subsequent acceptance commit. The previously printed live archive
digest identifies the observed upstream archive; the live archive was
removed with the temporary preparation workspace.

## 11. Disposition and remaining qualification

RI-I07b is technically qualified and recommended for project owner
acceptance within the defined non-installing qualification scope.
Establish the Git baseline only after owner acceptance and evidence
preservation, with the exact qualified artifact bytes.

| Increment | Remaining scope |
|---|---|
| RI-I07c | Independent installed-tree verification, expected versus persisted package identity and functional qualification controls. |
| RI-I07d | Actual authenticated unattended installation in a dedicated disposable container, followed by independent verification. |
| Subsequent image integration | Production Dockerfile activation, full BIPP document/toolchain qualification and production OpenShell sandbox qualification. |

The completion-evidence contract is not proof of an actual installed tree.
Neither production installation nor production image activation is
authorized by this qualification record.
