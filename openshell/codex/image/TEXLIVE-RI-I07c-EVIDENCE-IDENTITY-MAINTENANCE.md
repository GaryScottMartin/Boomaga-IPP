# TeX Live RI-I07c — Evidence identity maintenance

**Qualification:** RI-DD-39 (supplementary RI-I07c;
OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026, reviewed December 19, 2026 upstream installer
content and six accepted installer security patches

**Qualification record date:** 2026-12-20 (conversation date)

**Status:** Denali supplementary qualification passed within its defined
scope; pending project owner acceptance of this documentation and qualified
implementation, candidate evidence preservation, and Git baseline commit.

## 1. Purpose and scope

This maintenance increment supplements the accepted historical qualification
records:

- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md`
- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION-CORRECTION.md`
- `TEXLIVE-RI-UPSTREAM-20261219.md`

RI-DD-35 through RI-DD-38 corrected the actual installer subprocess
permissions and qualified the December 19, 2026 upstream source baseline.
Those changes require corresponding maintenance of the independently
controlled bootstrap evidence identities in the RI-I07c verifier.

The exact starting Git baseline and renewed bootstrap source identity are:

```text
462642dec38ef7b98e7fe0c9595a3154132be5f9
Correct TeX Live installation permissions and qualify upstream baseline
```

The historical corrected verifier remains retrievable from the accepted
correction baseline:

```text
c21780301902e861ed0528dd6c67bf4c109c5ac3
Correct and qualify TeX Live installation-gate evidence verification
```

The previous identity pair was correct for its originally qualified
bootstrap. Continuing to use it for a different bootstrap would make
otherwise valid new installation evidence fail the expected identity check.
The maintenance is configuration control, not another relaxation or
correction of the installation-gate evidence parser.

The only existing implementation files proposed for modification, relative
to `openshell/codex/image/`, are:

- `verify-texlive-installation.py`
- `tests/test-texlive-installation-verification.py`

This document is proposed as an additional permanent qualification record.
The accepted bootstrap, patches, profile template and renderer, destination
validator, and all other implementation artifacts remain unchanged.

## 2. RI-DD-39 — Fixed evidence identity pair

The independent production verifier retains its exact-match policy for
the two fields in the installation evidence status record:

| Evidence field | Historical value | Renewed value |
| --- | --- | --- |
| `bootstrap_baseline` | `9d40d066e061140616375c3a8a4b21ea9a17bc4e` | `462642dec38ef7b98e7fe0c9595a3154132be5f9` |
| `bootstrap_sha256` | `61aaa43515f129702bbe6bded9f633a5e2ecce2d2e25aea0d025d58ad95d62a8` | `d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a` |

The production verifier differs from the historical corrected verifier
only by replacing those two literal constants. Qualification independently
reconstructed that exact byte substitution from accepted Git source bytes
and verified the complete candidate and both reported source diffs.

The new bootstrap identity identifies the commit introducing the accepted
bootstrap bytes. It is not a dynamically determined HEAD, a reference to
the future commit containing this maintenance increment, or a caller
selection. The renewed RI-I07d qualification must separately identify
the Git baseline containing the maintained verifier and confirm that its
bootstrap bytes match the fixed source identity above.

The verifier continues to allow a single exact authorized pair. Neither
the historical pair nor any mixture of historical and renewed identities
is authorized by this maintained verifier. No command-line switch,
environment variable, or other runtime bypass is added.

All the other existing controls are retained without modification:
authenticated release and package evidence, the corrected ordered gate
sequence and capacity checks, selected and reconciled package identities,
installation completion evidence, structural checks, functional TeX
probes, runtime isolation, and private-workspace cleanup.

## 3. Fixture qualification

The reusable fixture harness retains the 253 previously accepted scenarios
with independent literal fixture identities updated to the renewed pair.
Three additional rejection scenarios exercise the old and mixed pairs.

| Qualification group | Denali result |
| --- | --- |
| Previously qualified fixture scenarios | 253 passed |
| Historical baseline and historical digest | Rejected |
| Historical baseline and renewed digest | Rejected |
| Renewed baseline and historical digest | Rejected |
| Total sequential fixture assertions | 256 of 256 passed |

The ordinary-user fixture qualification used synthetic installed trees
and executable substitutes, not a real TeX Live installation or privileged
execution. The complete TAP record is retained as `fixture-tap.log`.
Temporary fixture workspaces were removed.

## 4. Read-only historical actual installation evidence replay

The qualification controller verified the immutable historical manifests
and their recorded files, including the original RI-I07d run, the first
continuation, the RI-I07c corrective qualification, and the second
continuation. It also verified the accepted upstream maintenance and
actual container preflight qualification records. Exact historical
installation log and status copies were compared.

The historical corrected verifier and the maintained verifier were
imported and used to parse the same unchanged historical installation
evidence under the established host-fixture policy. This was a
parser-only replay; it did not execute the independent production CLI,
inspect a live installed tree, or run real TeX commands.

The historical corrected verifier successfully parsed the original
actual 5,338-package installation transcript. The controller required the
following exact observations:

| Historical observation | Value |
| --- | --- |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |
| Selected packages | 5,338 |
| Selected-package manifest SHA-256 | `c4c189209ba396a710112a3acb1453c1eab08ec6cc090690dc536d83189b83d6` |
| Installation log SHA-256 | `4b5084f5cc620c56c6b369329d14c1dc0b06e9e353c06cbe653e7ce6ab4da1ee` |
| Selected installed bytes | 5,031,833,600 |
| Required capacity (bytes) | 6,105,858,048 |
| Available capacity (bytes) | 1,406,898,700,288 |

The maintained verifier rejected the same evidence specifically with
`invalid evidence status: bootstrap_baseline`, before proceeding to
interpret installation transcript contents. This confirms the new
configuration fails closed on valid historical material rather than
misidentifying it as newly authorized evidence.

The historical evidence was not changed, repaired, or reclassified.
The actual installed-tree verification in the earlier RI-I07d run and
continuations remains incomplete. The earlier corrected verifier is
retained for historical evidence interpretation.

## 5. Denali supplementary qualification result

The user-reported Denali qualification transcript records all of the
following successful observations:

- Candidate archive, manifest and all seven candidate files verified.
- Historical and new upstream qualification records verified.
- Exact Git source identities, two-pin verifier change and source diffs
  verified.
- All 256 sequential fixture assertions passed and private fixture
  workspaces removed.
- Historical corrected verifier accepted unchanged original actual
  installation evidence.
- Maintained verifier rejected unchanged historical evidence at the
  bootstrap identity check.
- Historical evidence, controlled inputs, candidate, and host Git
  baseline unchanged; the native installation prefix remained absent.

The controller emitted the final marker:

```text
PASS: RI-DD-39 independent verifier evidence identity maintenance; 256 regression assertions; historical actual evidence unchanged; no actual installation or real TeX invocation
```

The reported run completed without invoking Docker, performing a new
installation, running real TeX commands, modifying the Git repository,
or changing the retained installation resources.

## 6. Controlled artifact identities and preserved evidence

The proposed Git implementation artifacts have these SHA-256 identities:

| Path relative to `openshell/codex/image/` | Accepted corrected bytes | Maintained bytes |
| --- | --- | --- |
| `verify-texlive-installation.py` | `7f18a697def7b86403ea7f905d66cb100fd148e3183601a644871ee1d321ec1a` | `9cdcd0d572ea0f95ad2632aff8a719ca210d1f4c5e60bde5b4b0c97204b1721c` |
| `tests/test-texlive-installation-verification.py` | `8419f36594d3e4c0de1afb0495757dc3e217e69e4d803d3b07896160d21cc39c` | `e9a76a302aeadfcee8a24325e792f804770df4b93b58cf509b444535077b547c` |

The qualification evidence root, relative to the project directory, is:

```text
Qualification/TeX-Live/2026/RI-I07/RI-I07c-maintenance/
```

| Evidence | SHA-256 |
| --- | --- |
| `texlive-RI-I07c-maintenance.zip` | `a42ff1d0c1b3def78f46dc432153a1cbcdd3fc342674adfd4f012c3292253fca` |
| Candidate `SHA256SUMS` | `47ca5f0f6218da9dbaef82b5dda3d9ee8d6fcf6132edf8bfcc6948eed96435da` |
| `run.y4o0hwhs/EVIDENCE.sha256` | `5b23da670bf4fedbc498696529379330f4119b40ba62dc74e7f7f6fb53bb4814` |

The run directory includes the exact candidate manifest
(`candidate-SHA256SUMS`), the copied historical and upstream preflight
evidence manifests, the before and after baseline records, controlled
identities, fixture TAP log, replay observations, and qualification log.
Preserve the sealed run unchanged. Retain the qualified candidate archive
and candidate files alongside it, outside the sealed run and outside Git.

The previous evidence records remain controlled by the following manifest
digests, which the supplementary qualification reverified:

| Evidence directory relative to `Qualification/TeX-Live/2026/RI-I07/` | Manifest SHA-256 |
| --- | --- |
| `RI-I07d/run.0terczci` | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| `RI-I07d/continuations/run.2g0yc5q3` | `68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75` |
| `RI-I07c-correction/run.sgu1ia_q` | `69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434` |
| `RI-I07d/continuations/run.3r6ws1i5` | `1269590a31452b47d6bf3f7367f42ab265ffac470c121f51455c165bdc4c0787` |
| `RI-upstream-20261219/container-preflight/run.xh3JZwpE` | `72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047` |

## 7. Disposition and remaining qualification

The reported qualification supports acceptance of RI-DD-39 and the
supplementary RI-I07c maintenance within their defined scope. Following
explicit project owner acceptance and verification of the preserved
candidate and run evidence, baseline the maintained verifier, maintained
harness and this document. Historical source and qualification records
remain available under their original identities.

A new, separately controlled actual RI-I07d installation and independent
offline unprivileged installed-tree verification are required. The renewed
qualification must use the accepted December 19 upstream source inventory
and corrected installer subprocess permissions, verify the exact bootstrap
identity, and use the maintained independent verifier. The original
restrictive-permissions installation and unsuccessful verification
containers must not be resumed or repaired to claim a new qualification
success. Resource disposition remains a separate explicit decision.

This supplementary qualification does not establish successful actual
installation under the corrected permissions, successful actual
independent structural and functional verification, production OpenShell
image activation, or BIPP specification-development environment
qualification.
