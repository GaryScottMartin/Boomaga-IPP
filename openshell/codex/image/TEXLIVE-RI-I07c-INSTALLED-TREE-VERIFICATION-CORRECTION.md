# TeX Live RI-I07c — Installed-tree verification correction

**Qualification:** RI-I07c-correction (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; six accepted installer security patches

**Technical qualification date:** 2026-12-19

**Status:** Denali corrective qualification passed within its defined scope;
pending project owner acceptance, candidate evidence preservation and Git
baseline commit.

## 1. Purpose and scope

This corrective increment supplements, rather than replaces, the historical
record in `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md`. It corrects a
specific defect in the installed-tree verifier implemented under RI-DD-23
through RI-DD-28. The previously accepted design decisions remain in force.

The starting Git baseline is:

```
970181d029a6b443ff83c8d125ea7c8082638060
Implement and qualify independent TeX Live installed-tree verification
```

Only the following existing implementation artifacts are changed, relative
to `openshell/codex/image/`:

- `verify-texlive-installation.py`
- `tests/test-texlive-installation-verification.py`

This document is proposed as an additional permanent qualification record.
The original qualification document, source history, and historical evidence
are retained. The six installer patches, production profile, destination
validator, secure bootstrap, production verifier invocation restrictions,
installed-tree structural checks and functional probes remain unchanged.

## 2. Defect identification

During RI-I07d, actual authenticated unattended installation completed with
installer and attached-container exit status zero and 5,338 selected packages.
The first run subsequently stopped at AI-Q10 because the snapshot image
retained an executable default command.

The separately controlled first continuation completed metadata-only
normalization, with equality of all 18 image layers, and created the offline
verification container. Independent verification then exited with status one
before structural or functional installed-tree verification. Its runtime log
contained:

```
ERROR: independent installed-tree verification: invalid installation gate
```

The original verifier interpreted every line beginning with
`BIPP installation gate:` as the single final gate-approval record. The
actual installation transcript legitimately contains two records with that
prefix: the selected installed-size record and, subsequently, the final
approval following read-only destination and capacity validation.

The original 200-case synthetic fixture encoded only the final approval,
omitting the intervening size and capacity evidence. The fixture consequently
did not detect this incompatibility between the accepted gate and verifier.

This is a verifier evidence-parser defect. It does not establish a defect in
the completed installation or a successful end-to-end RI-I07d qualification.
Neither historical run is reclassified as passed in its entirety.

## 3. Corrected evidence contract

After the exact selected-package summary and before reconciliation, require
the following seven structured records in sequence:

1. Selected installed bytes, reported by the installation gate.
2. Selected installed-size estimate, identical to the first value.
3. Additional reserve of exactly 1024 MiB.
4. Required capacity equal to
   `(ceil(selected_bytes / 1048576) + 1024) * 1048576`.
5. Available capacity at least equal to the calculated required capacity.
6. Exact successful read-only fresh-destination observation for
   `/usr/local/texlive/2026`.
7. Exact final approved-profile and destination-validation marker.

The parser accepts canonical positive ASCII decimal integers only. It bounds
filesystem byte values by the signed 64-bit maximum, and bounds the selected
byte count to leave room for rounding and the reserve, as in the accepted
destination validator. Required and available capacities are checked for
consistency; missing, malformed, duplicated or out-of-order recognized
records are rejected. Ordinary unrelated installer progress output may
intervene between these records.

The gate requires the full ordered record sequence, not merely that a final
approval line can be found. In particular, a legacy incomplete transcript
containing only the final approval is rejected. The evidence data object
also exposes selected, required and available byte values for the corrective
replay controller; the production invocation interface has not changed.

The release, package identity, selected and reconciled counts and digests,
installer completion and supervisor completion checks are retained.

## 4. Fixture qualification

The positive synthetic transcript was corrected to include the actual gate
record sequence. All 200 original regression scenarios remain represented.
The 53 additional assertions exercise missing, duplicate and reversed
records, invalid and noncanonical values, bounds, inconsistent estimates,
reserve and required capacity, insufficient capacity, exact boundary
capacity, rounding, fresh-destination identity and incomplete legacy
transcripts.

The local development run and a second run from an independently extracted
candidate archive passed 253/253 assertions. Denali subsequently passed all
253 sequential fixture assertions, with private fixture workspaces removed.

## 5. Actual evidence replay

The ordinary-user qualification runner validated the candidate manifest,
exact accepted Git baseline, all previously controlled Git source blobs,
and exact reconstructed correction diffs. It validated both historical
evidence manifests and their complete inventories before replay.

The original and corrected evidence-parsing functions were invoked separately
against the unchanged host-owned sealed installation evidence. For this
read-only host-side evidence test only, the internal fixture policy matches
the ordinary user's ownership boundary. The production verification CLI
and its trust restrictions are not relaxed. Neither verifier's installed-tree
or real-tool verification was invoked during this replay.

The original verifier reproduced the exact previously observed gate
rejection. The corrected verifier independently parsed the actual
installation transcript and returned the following verified identities.

| Observation | Value |
| --- | --- |
| Repository | https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet |
| Expected package count | 5338 |
| Selected installed bytes | 5031833600 |
| Required capacity (rounded plus reserve) | 6105858048 |
| Available capacity | 1406898700288 |
| Installation transcript SHA-256 | `4b5084f5cc620c56c6b369329d14c1dc0b06e9e353c06cbe653e7ce6ab4da1ee` |
| Selected package identity SHA-256 | `c4c189209ba396a710112a3acb1453c1eab08ec6cc090690dc536d83189b83d6` |

These values agree with the original authenticated installation evidence
and recorded supervisor observations. Both historical evidence records,
controlled inputs, candidate files, clean Git baseline and absent host
installation prefix were verified unchanged after qualification.

No actual installation, Docker operation, privileged execution, real TeX
invocation or modification of retained images or containers was performed
by the corrective qualification.

## 6. Controlled source and candidate identity

| Controlled artifact | SHA-256 |
| --- | --- |
| Original accepted verifier | `6e706f793ad8c19b637daf3f079ad5086704a5394fe68b81290ae43c13e110b4` |
| Original accepted regression harness | `4b5bf8e04344185ff7ef1558ee2f5f3f559080f3d308edcf8543d8de1b0c51f4` |
| Corrected verifier | `7f18a697def7b86403ea7f905d66cb100fd148e3183601a644871ee1d321ec1a` |
| Corrected regression harness | `8419f36594d3e4c0de1afb0495757dc3e217e69e4d803d3b07896160d21cc39c` |
| Verifier correction diff | `dd1be1bd0c11bc35079d5290bebd7c0f7d30f451f134c15bf714fefd0625fd1f` |
| Harness correction diff | `7020f6c48c5d869bc446967cefcf122686ce87da4b3f468f3a4a1f93288f6a47` |
| Qualification controller | `2102a224d1770a2f0738de2883dfff7baf603c1158ade42931457c4670b55ab9` |
| Qualification shell runner | `4de7c4f54d493046ab52191bc13e027ced7430933893cbb3700dba420653a95e` |
| Candidate README | `72a05b67db710ac95129328e9e39adec7ad3a8f1390b62dc57e77755fe9e0245` |
| Candidate SHA256SUMS | `f6beb88abb8717217189caebff3b020fd6cd913986186002f08746dbcd8a5d38` |
| Candidate ZIP archive | `22d0cf97826dcc321672664e2497b4976f87225220dd3288b4929109c4c95dcc` |

## 7. Qualification evidence

The actual Denali run is retained outside Git beneath:

```
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/
```

| Evidence directory | EVIDENCE.sha256 digest |
| --- | --- |
| RI-I07d/run.0terczci | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| RI-I07d/continuations/run.2g0yc5q3 | `68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75` |
| RI-I07c-correction/run.sgu1ia_q | `69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434` |

The corrective run records the candidate manifest, both historical evidence
manifest copies, before/after Git baseline identities, complete fixture TAP
log, replay observations and qualification log. The runner sealed these
files with SHA-256 and mode 0444 before emitting its terminal success marker.

The reported Denali completion marker was:

```
PASS: RI-I07c corrective qualification; 253 regression assertions; original actual installation transcript replayed unchanged; no actual installation or real TeX invocation
```

Preserve the exact candidate ZIP and the unpacked candidate artifacts beside
the sealed corrective run, outside Git. The historical sealed evidence
directories must not be modified. Preserve this permanent corrective
qualification document and the two corrected source files in Git after
acceptance, keeping their qualified bytes unchanged.

## 8. Qualification disposition and outstanding work

RI-I07c-correction has passed its defined Denali qualification. It establishes
that the corrected gate parser accepts the authentic, unchanged installation
transcript while retaining strict evidence validation and fixture coverage.
Project owner acceptance and the corrective Git baseline commit remain
separate actions.

RI-I07d remains incomplete. The corrective run did not exercise the real
installed tree's structural or functional checks. The next increment should
be a separately controlled second RI-I07d continuation from the retained
normalized snapshot, using the corrected verifier after acceptance and
baselining. It must independently revalidate retained resources and original
evidence, preserve filesystem-layer identity, use restricted offline
verification, and retain the new evidence. The stopped installation must
not be restarted merely to correct the verifier.

Actual installed-tree verification, final RI-I07d disposition and production
OpenShell image activation remain outside this corrective qualification.
