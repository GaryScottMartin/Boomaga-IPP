# TeX Live RI-I07c — Structural verification correction

**Qualification:** RI-DD-40 and RI-DD-41 (supplementary RI-I07c;
OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026, reviewed December 19, 2026 upstream installer
content and six accepted installer security patches

**Qualification record date:** 2026-12-20 (conversation date)

**Status:** Denali supplementary qualification passed within the defined
fixture and transcript-replay scope; pending project owner acceptance of
the qualified implementation and this documentation, candidate evidence
preservation, and Git baseline commit. Actual independent installed-tree
verification remains incomplete.

## 1. Purpose and scope

This increment supplements rather than supersedes the historical
qualification records:

- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md`
- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION-CORRECTION.md`
- `TEXLIVE-RI-I07c-EVIDENCE-IDENTITY-MAINTENANCE.md`
- `TEXLIVE-RI-UPSTREAM-20261219.md`

The accepted starting Git baseline is
`8e53a0a2288d012d9915a679261324fb27ec9b09`
(Maintain qualified TeX Live verifier evidence identities).
The fixed bootstrap source identity remains
`462642dec38ef7b98e7fe0c9595a3154132be5f9`, with bootstrap SHA-256
`d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a`.
No change is made to those evidence identity pins, the authenticated
bootstrap, trust anchors, six security patches, installation profile,
renderer, destination safeguards, or controlled installation invocation.

The only existing Git implementation files proposed for modification,
relative to `openshell/codex/image/`, are:

- `verify-texlive-installation.py`
- `tests/test-texlive-installation-verification.py`

This supplementary record is proposed as a new permanent document.
The historical qualification documents and records remain unchanged.

## 2. Actual failure and diagnostic basis

The renewed RI-I07d run, `RI-I07d/renewed/run.67t84g6q`, completed the
actual authenticated installation of 5,339 selected packages. It also
completed metadata-only snapshot normalization with exact 18-layer
equality. The retained normalized image identity is
`sha256:a8fef752ccded2869efea7bbfae6b13da09dce3c48ca4e5ff5f60857ee4bb9bf`.
The verification container was offline and unprivileged with a read-only
root filesystem, all capabilities dropped and no-new-privileges set.

Actual independent verification exited with status 1 during the
installed-tree traversal. The error identified the absent path
`/usr/local/texlive/2026/texmf-dist/doc/man`. The failed verifier did not
modify its container filesystem. The installation tree, image and failed
container were retained, as were the earlier historical resources.

Two subsequent read-only, offline diagnostic runs against the normalized
image, neither of which executed installed TeX software, established the
following observed facts:

| Observation | Result |
| --- | ---: |
| Selected package manifest | 5,339 packages |
| Installed database records | 5,350 |
| Supplemental scheme records | 9 |
| Administrative records | 2 |
| Total symbolic links | 327 |
| Resolved symbolic links | 326 |
| Unresolved symbolic links | 1 |
| Recorded payload paths | 188,361 |
| Payload paths with resolution or readability rejection | 1 |
| Observed required structural files present | 10 of 10 |

The sole unresolved symbolic link is the literal relative alias
`bin/x86_64-linux/man -> ../../texmf-dist/doc/man`, relative to the
installed release root. Its recorded package owner is
`texlive-scripts.x86_64-linux`; there is no recorded manual or Info
payload beneath the omitted documentation targets. The approved profile
and persisted installation options exclude documentation files. There
was no unresolved Info alias. The absent directory is not in itself
evidence of a corrupt package container.

The installed database parser rejected nine records for an unresolved
relocation flag. Each was a supplemental Scheme record with the exact
flag `relocated 1`, no selected-package identity, no file list or payload
paths, no package actions, and no independently installed `.tlpobj`.
The affected records were:

- scheme-basic
- scheme-context
- scheme-full
- scheme-gust
- scheme-infraonly
- scheme-medium
- scheme-minimal
- scheme-small
- scheme-tetex

The retained upstream source distinguishes actually installed relocatable
packages, whose flags and prefixes are cleared in `_post_install_pkg`,
from fully covered scheme records copied directly into the installed
database from the source database. Fileless packages are treated as
relocatable by upstream TeX Live. In the diagnostic only, an in-memory
interpretation of the nine flags allowed package reconciliation and
persisted-profile validation to proceed; it did not rewrite the database
or constitute a production verification pass.

The all-payload diagnostic rejected only the recorded manual-page alias.
Both diagnostics removed only their dedicated containers without
filesystem changes and reported the unchanged Git baseline. This evidence
motivates the following two narrowly scoped corrections; it is not a
substitute for an independent verification of the actual installed tree.

## 3. RI-DD-40 — Controlled optional manual-page alias

The existing strict filesystem inventory rejects unresolved links by
default. In full verification, the scan collects one possible exception
only for the observed path, exact relative link spelling and missing
target component. The link must meet the established trusted-owner
policy; its existing ancestors and the target's real existing parent
are checked using the trusted-directory policy. A different link
spelling, wrong path, escaping or cyclic link, nonexistent target parent,
or dangling target symbolic link is not the accepted observation.

A provisional physical observation is not authorization. The structural
phase independently requires successful database and profile validation,
selected-package reconciliation, and installed package-object equality.
It then requires exactly one owner/section pair for the recorded alias:
`texlive-scripts.x86_64-linux`, in its binary file list, with that package
in the authenticated selected-package manifest. Both the database and
persisted profile must confirm documentation exclusion. No recorded
payload may be the missing target or lie below the target or alias.
The precise physical observation is checked again after reconciliation.

Only this verified alias is excluded from the regular-file target
requirement for recorded payload paths. It remains in the filesystem
inventory and recorded payload count. All other links and recorded
payloads remain subject to their existing mandatory checks. The
authorization is explicitly visible in the verification output:

```text
Accepted optional manual-page alias: bin/x86_64-linux/man -> ../../texmf-dist/doc/man; recorded owner texlive-scripts.x86_64-linux; documentation excluded; target absent
```

The subsequent unchanged-tree test compares both the complete inventory
and the provisional exception set before accepting functional verification.
The correction does not authorize a generic dangling link, an omitted
required payload, a second architecture, an Info link, or an existing
directory target as a new payload type. Different future upstream
behavior requires separate review rather than a broader exception.

## 4. RI-DD-41 — Fileless supplemental scheme relocation metadata

The installed database parser provisionally recognizes the exact flag
`relocated 1` only in a record with category Scheme, a scheme- name, no
file-list sections and no package actions. The parsed record retains the
original flag. The production verifier does not strip or rewrite the
flag, replace the database, or modify the installed tree.

During package reconciliation, a flagged record must be an unselected
supplemental scheme and satisfy the existing validity and dependency
closure checks. An associated separate installed package object is
prohibited; standalone package-object parsing remains strict. Each
accepted supplemental scheme relocation flag is reported individually:

```text
Accepted supplemental scheme relocation metadata: scheme-full
```

The previous rejection of unresolved relocation in ordinary or selected
packages, file-bearing records, invalid flag values and RELOC payload
paths remains in force. Unknown, cyclic, duplicate or uncovered scheme
dependencies are not accepted by the exception.

No change is made to the expected installation transcript grammar or
bootstrap identity requirements. All existing structural and independent
functional verification requirements remain in effect.

## 5. Fixture regression and qualification results

The corrected regression harness retains all 256 accepted assertion
labels and their exact order. The 49 additions exercise the observed
manual alias and nine flagged schemes, including a combined positive
fixture, explicit exception evidence, duplicate or incorrect record
ownership, missing/disagreeing package objects, unauthorized documentation
policy, required descendants, wrong link spellings and targets, unrelated
dangling links, unsafe target ancestry, installed-tree mutation, selected
and file-bearing scheme rejection, invalid relocation flags, actions,
dependency closure and separate package-object rejection.

| Regression group | Denali result |
| --- | ---: |
| Previously accepted assertions | 256/256 passed |
| Supplementary RI-DD-40 and RI-DD-41 assertions | 49/49 passed |
| Combined sequential fixture assertions | 305/305 passed |

The complete TAP result is retained in the sealed run record. Fixtures
use synthetic installed trees and executable substitutes, not an actual
installation, real TeX executables or privileged execution. Private
fixture workspaces were removed.

The supplied Denali execution record reports:

- Exact candidate archive, manifest and all seven candidate files verified.
- Historical, renewed and both sealed diagnostic records verified.
- Exact accepted Git inputs and both source diffs verified.
- All 256 accepted assertion labels and order retained.
- 305 sequential fixture assertions passed; private fixture workspaces
  removed.
- The exact renewed actual transcript interpreted identically by the
  maintained and corrected verifiers; the historical bootstrap identity
  remained rejected.
- Historical and renewed evidence, diagnostics, controlled inputs and host
  baseline unchanged.

The ordinary-user qualification controller did not invoke Docker, perform
an actual installation or execute real TeX. It independently checked the
host native executable identities and the absent native installation prefix.

## 6. Read-only actual installation evidence replay

The maintained and corrected verifiers both parsed the same unchanged
renewed actual installation transcript and status record under the
established host-fixture policy. Their complete parsed evidence objects
were equal. The runner required these exact observations:

| Observation | Value |
| --- | --- |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |
| Selected packages | 5,339 |
| Selected-package manifest SHA-256 | `783b2403c40d9a90f25f8285b6a686e83c1e7913deddc32b54ebc0b9c3f80e4f` |
| Installation log SHA-256 | `179a09397fdec7d29305fb051d187f07470da9569140be990477fbe7c427c953` |
| Selected installed bytes | 5,007,253,504 |
| Required capacity (bytes) | 6,081,740,800 |
| Available capacity (bytes) | 1,416,899,694,592 |

Both verifiers continued to reject the original historical RI-I07d
evidence at the expected bootstrap-baseline identity check. No old
evidence was reclassified or modified.

The replay checks the evidence interpreter, not the corrected production
verifier against the actual installed database or filesystem. In
particular, the two new exception authorizations have been qualified on
fixtures; their independent application to the retained actual image,
all remaining actual structural checks, and real functional TeX probes
remain outstanding.

## 7. Artifact identities and evidence

| Path relative to `openshell/codex/image/` | Accepted maintained SHA-256 | Corrected SHA-256 |
| --- | --- | --- |
| `verify-texlive-installation.py` | `9cdcd0d572ea0f95ad2632aff8a719ca210d1f4c5e60bde5b4b0c97204b1721c` | `fba9c6d02bd7ddbda4fbfba989e20aa1b63fb7ed0a6641936622bd3f22ea4f65` |
| `tests/test-texlive-installation-verification.py` | `e9a76a302aeadfcee8a24325e792f804770df4b93b58cf509b444535077b547c` | `a170473a91c4f5e1c91e905e3e45b42eab961b1535e3fc79ab346afe5b048d21` |

All paths below are relative to
`Qualification/TeX-Live/2026/RI-I07/` in the Boomaga-IPP project.

| Artifact or evidence manifest | SHA-256 |
| --- | --- |
| `RI-I07c-structural-correction/texlive-RI-I07c-structural-correction.zip` (to preserve) | `94b01a71ea28702c2d2a9fee8b58f2327f92bb28853732d42fe3a046a9a40660` |
| Candidate `SHA256SUMS` (to preserve) | `17fce001ab8de62bbb2c6e8748ef4a2ebd5d76d7fe7020d28bfc0727c2991d39` |
| `RI-I07c-structural-correction/run.c7451u3d/EVIDENCE.sha256` | `0bd0943348d7d35528a34a4a6362b8e79e0ed49e48c66a1db3e3c2e9c6a322cb` |
| `RI-I07d/renewed/run.67t84g6q/EVIDENCE.sha256` | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| `RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-symlinks.nwdUAn4T.log` | `ce7350cd7af63f9c85b114fe7c2e813ebd6fa2938ce1d2d670e57c11c82be609` |
| `RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-database.3mdPFeQ0.log` | `4afe40dc78c58a1663fec30c676226b19e89a33c5dd299ccee4114c4e718b3f2` |

The runner revalidated seven historical and renewed evidence manifests:

| Run directory | Evidence manifest SHA-256 |
| --- | --- |
| RI-I07d/run.0terczci | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| RI-I07d/continuations/run.2g0yc5q3 | `68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75` |
| RI-I07c-correction/run.sgu1ia_q | `69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434` |
| RI-I07d/continuations/run.3r6ws1i5 | `1269590a31452b47d6bf3f7367f42ab265ffac470c121f51455c165bdc4c0787` |
| RI-upstream-20261219/container-preflight/run.xh3JZwpE | `72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047` |
| RI-I07c-maintenance/run.y4o0hwhs | `5b23da670bf4fedbc498696529379330f4119b40ba62dc74e7f7f6fb53bb4814` |
| RI-I07d/renewed/run.67t84g6q | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |

The final reported qualification marker is:

```text
PASS: RI-DD-40--41 supplementary structural verifier qualification; 305 regression assertions; renewed evidence replayed unchanged; no Docker, actual installation or real TeX invocation
```

The sealed run must remain unchanged. Preserve the exact archive, its
seven files and candidate manifest beside the run, outside Git.
Retain the earlier diagnostic records in their existing locations.

## 8. Disposition and follow-on qualification

RI-DD-40 and RI-DD-41 were accepted by the project owner before
implementation. The Denali result supports acceptance of the resulting
supplementary RI-I07c correction within the stated scope and a separate
Git baseline commit containing only the qualified verifier, the reusable
regression harness and this permanent record. The existing bootstrap
identity must not be changed to match the later commit.

RI-I07d remains open. The next increment must verify a separately
controlled verifier-only overlay of the retained renewed normalized image,
with exact parent-layer equality and an audited single replacement
verifier layer, then repeat the unprivileged read-only offline structural
and functional checks. No reinstallation, mutation of the installed
tree, repair of its database, restart of failed containers, or removal
of retained historical resources is authorized by this supplementary
qualification. Any later resource cleanup must be explicitly scoped and
supported by the outcome of the actual qualification.

Passing fixture tests and identical interpretation of the actual
installation transcript do not establish actual independent structural
or functional verification. Production image activation remains outside
this increment.
