# TeX Live RI-I07d — Actual authenticated unattended installation qualification

**Qualification:** RI-I07d, OSQ-03.4d.1 repository-integrity implementation

**Design decisions:** RI-DD-29 through RI-DD-34; incorporating accepted
subsequent refinements RI-DD-35 through RI-DD-45 and the separately
authorized AI-Q15 cleanup scope.

**Qualification record date:** 2026-12-20

**Disposition:** All AI-Q01 through AI-Q16 execution objectives passed
within their defined scope. Final scoped cleanup completed. This record
is proposed for project owner acceptance and subsequent documentation
baselining; it does not itself authorize a Git commit or production image
activation. The final execution manifest was reported by Denali; a
separate read-only sealed-evidence readback is requested before baselining.

## 1. Purpose and qualification boundary

RI-I07d establishes that the accepted secure TeX Live 2026 bootstrap
can perform an actual authenticated unattended installation in a
dedicated controlled container, and that the resulting installed tree
can be independently verified structurally and functionally in a
separate restricted offline container. It also establishes exact scoped
qualification-resource removal and preservation of the native host,
unrelated resources and historical qualification evidence.

This is a consolidated closure record, not a new implementation or an
attempt to change the provenance of historical evidence. Previous failed
and incomplete records are retained as such. Qualification-only
Dockerfiles, controllers, tests and runners remain distinct from the
production image implementation and are retained as controlled
qualification artifacts outside Git. This document is proposed for
`openshell/codex/image/`.

Earlier source-level, profile/destination, controlled invocation,
authenticated preflight, completion and independent verifier
qualifications remain applicable within their accepted scopes.
The successful actual installation uses the reviewed upstream installer
content dated 20261219 and all six accepted security patches. It is not a
claim about later unreviewed installer archives, arbitrary TeX Live years,
other architectures or repository states, or production image activation.

## 2. Controlled identities and actual installation

The renewed installation and later verification have distinct source
provenance. Their identities must not be conflated.

| Controlled identity | Value |
| --- | --- |
| Original actual installation baseline | `970181d029a6b443ff83c8d125ea7c8082638060` |
| Renewed installation qualification Git baseline | `8e53a0a2288d012d9915a679261324fb27ec9b09` |
| Renewed bootstrap source commit recorded in installation evidence | `462642dec38ef7b98e7fe0c9595a3154132be5f9` |
| Renewed bootstrap SHA-256 (same bytes at both renewed commits) | `d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a` |
| Final functional verifier and cleanup Git baseline | `30f0fd859d6e481f14124f526c7b13e0a0eea77d` |
| Final independent verifier SHA-256 | `6715825a80b5b0cd736e23a2800b8def504a721b0140109833de91397239b694` |
| Final verifier regression harness SHA-256 | `2aeb033fbfccc18c794f0d37a12effa9cc58ce4e2d60e25e82604b7c2fc07afd` |
| Qualified local linux/amd64 base image ID | `sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf` |
| Pinned base reference | `ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e` |

The bootstrap authenticated the live installer using the authorized
signer policy, checked the complete reviewed source inventory and
ordered security patch checkpoints, and required mandatory Perl syntax
validation. The six patches enforce installation security, exact
repository release, package checksums, selected-package preflight,
installation gate and installation completion. The controlled profile
renderer and production destination validator remained mandatory.

The dedicated actual installation container ran as root inside the
container, with all capabilities dropped, no-new-privileges and
controlled namespaces, no host mounts/devices or published ports, and a
dedicated bridge for the approved outbound HTTPS repository access.
No host installation was performed. The unattended effective profile
selected scheme-full, x86_64-linux, TeX Live 2026, with source and
documentation containers excluded, and the approved destination under
/usr/local/texlive/2026 inside the container.

The corrected actual installer child uses umask 022; the bootstrap
private resources and preflight child retain 077. This makes persistent
root-owned installed directories and files accessible to the subsequent
ordinary-user verifier without a recursive permission repair or a
relaxation of verifier trust requirements.

The actual renewed installation completed in
`RI-I07d/renewed/run.67t84g6q`.

| Actual renewed observation | Result |
| --- | --- |
| Installation container ID | `2a725db108d6f28a3fc557ed6786861fd7ea0705c68e8c864dbc6e0b9a271677` |
| Qualification image ID | `sha256:eecc3fdbac0065aeec57c4c0eeea228fd0c0442aea181ce4e6182fbea80fc652` |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |
| Selected packages | 5,339 |
| Selected installed-byte estimate | 5,007,253,504 |
| Observed available capacity | 1,416,899,694,592 bytes |
| Attached installation exit status | 0 |
| Actual installation container exit status | 0 |
| Authenticated installation and original evidence | PASS (AI-Q04–09) |

Actual authenticated installer archive SHA-512:

```text
bc7b26d7f0e713bd306c9d6903e0b406039a217a757d5cc8aeb001c4206873186205f1a4aa61571d4b732d1ec62e997820fb643cf2ecc2d1960a0ce2a3671374
```

The 5,339-package observation applies to this particular authenticated
repository state and profile; it is not a fixed success constant. The
earlier installation selected 5,338 packages. The qualification validates
the actual selection and exact package/revision manifest, required
container metadata, capacity gate, installation reconciliation and
completion. Selected install size is an estimate, not a measured size
of all retained Docker layers.

## 3. Historical failures, corrections and continuity

The following records establish why qualification was continued rather
than prematurely declared successful. Each incomplete run remains
sealed and is not rewritten or reclassified as a complete pass.

| Historical record (relative to RI-I07d/) | Observed disposition and resolution |
| --- | --- |
| `run.0terczci` | Original authenticated 5,338-package unattended installation completed with both exits zero. AI-Q10 rejected the raw snapshot's executable default command. |
| `continuations/run.2g0yc5q3` | Metadata-only normalization proved exact 18-layer equality and removed the executable default. The independent verifier rejected the original installation-gate transcript. |
| `continuations/run.3r6ws1i5` | Corrected gate verifier parsed the unchanged transcript, but unprivileged verification failed with permission denied at /usr/local/texlive. |
| `renewed/run.67t84g6q` | Fresh authenticated installation of 5,339 packages and exact 18-layer normalization passed. Verifier rejected the absent target of an optional documentation symlink. |
| `renewed/run.aboxr0jq` | Audited structural-verifier-only overlay advanced verification; functional verification failed at engine-specific Kpathsea format resolution. |
| `renewed/run.ak271s68` | Audited functional-verifier-only overlay passed structural, Kpathsea and version checks. Biber startup failed when the temporary interpreter could not execute (EACCES). |
| `renewed/run.57ff8lje` | First execution-policy continuation failed closed at AI-Q01 on a historical diagnostic Docker lifecycle-metadata comparison; no new resource was created. |
| `renewed/run.mtug_xzw` | Corrected execution-policy continuation: actual independent structural and functional verification completed with both exit statuses zero. All resources deliberately retained pending separately authorized cleanup. |
| `AI-Q15/recon.2skuet2a` | Read-only exact 21-resource scope and dependency reconnaissance passed. No mutation authorization. |
| `AI-Q15/prep.4cuiy0yz` | Exact scope cleanup preparation passed with 224 regression assertions; no mutation authorization. |
| `AI-Q15/cleanup.10ahpmix` | Explicitly authorized removal of all 21 resources passed, including final AI-Q16 preservation. |

The installation-gate evidence interpretation correction is documented
in the accepted supplementary RI-I07c record. It retained the structural
and functional trust restrictions and required the complete ordered
gate evidence, including selected bytes, capacity reserve and approval.
Actual historical evidence was replayed without modification.

RI-DD-35–38 incorporated the actual-install child umask correction,
reviewed refreshed upstream 20261219 source contents, retained all six
patches and source integrity checkpoints, and qualified the maintained
bootstrap through actual authenticated container preflight. A fresh
normal installation was then performed only under the renewed RI-I07d
scope. RI-DD-39 maintained the independent verifier's pinned bootstrap
and evidence identities. Earlier installation evidence remained
historically valid and was correctly rejected by the maintained verifier
when the new bootstrap identity was required.

RI-DD-40–41 qualified only the controlled optional absent manual-page
alias and the exact fileless supplemental scheme relocation records.
The structural verifier retained rejection of other invalid/missing
payload paths, unauthorized or escaping symlinks and malformed
database records. RI-DD-42–43 corrected engine-specific system-format
resolution and retained fail-closed functional command diagnostics.

RI-DD-44–45 qualified an explicit executable private temporary mount
for the offline verifier, confirmed an effective runtime policy rather
than merely requested Docker mount options, executed a copied trusted
temporary binary and required the unchanged independent verifier to
run in that same isolated container. The original execution-policy
continuation's metadata-comparison defect was corrected only for the
two exact historical Biber diagnostic create/exit records: JSON false
at creation to JSON null at exit for HostConfig.OomKillDisable.
Other compared fields and exited-to-live comparisons remained strict.
The runtime guard was unchanged by R2.

The detailed accepted records remain authoritative for each design
decision, correction, regression boundary and diagnostic procedure:

- TEXLIVE-RI-I07a-INSTALLATION-COMPLETION.md
- TEXLIVE-RI-I07b-INSTALLATION-INTEGRATION.md
- TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md
- TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION-CORRECTION.md
- TEXLIVE-RI-UPSTREAM-20261219.md
- TEXLIVE-RI-I07c-EVIDENCE-IDENTITY-MAINTENANCE.md
- TEXLIVE-RI-I07c-STRUCTURAL-VERIFICATION-CORRECTION.md
- TEXLIVE-RI-I07c-FUNCTIONAL-VERIFICATION-CORRECTION.md
- TEXLIVE-RI-I07d-EXECUTION-POLICY-QUALIFICATION.md

The supplementary execution-policy document was accepted by the project
owner; its SHA-256 is
`7cc83a8696800fa6e1b92a8394bf6f389c6022fc3f874cdd8d0b3751c896302e`.

## 4. Independent verification of the actual renewed installation

The stopped installation's writable layer was committed to a raw
snapshot. Metadata-only normalization removed executable default
commands without changing the exact 18-layer filesystem sequence.
Each later verifier-only overlay was audited to contain exactly one
additional layer over the same normalized parent. The successful
execution-policy continuation reused the previously audited
functional-verifier overlay; it performed no new build, installation,
or modification of the original installed tree.

Successful verifier image:
`sha256:30c59b1900abc3e25cc234878e454b30483b0e953c3c5a46c8059fa16bb658b2`.

Successful verifier container:
`78657c56b37fa300632ac33c99bf58bcc2d61352f6b01eb348585679d8facc2c`.

The independent verifier operated with numeric UID/GID 65534, no
network, read-only root filesystem, all capabilities dropped,
no-new-privileges, active seccomp, no host mounts or devices, and a
bounded private /tmp tmpfs with explicit exec, rw, nosuid, nodev,
2 GiB and mode 1777. The actual runtime guard independently checked
the effective mount and performed a real temporary-binary execution
probe. This narrowly scoped runtime policy permits Biber's
self-extracting executable to operate; it is not a relaxation of the
installation/bootstrap security policy or a global host mount change.

The actual offline verification completed in
`RI-I07d/renewed/run.mtug_xzw`.

| Actual observation | Result |
| --- | --- |
| Persisted selected-package identity | 5,339 packages |
| Supplemental scheme records | 9 |
| Recorded payload paths | 188,361 |
| Installed inventory entries | 203,088 |
| Structural verification | PASS |
| Kpathsea and installed version resolution | PASS |
| LuaLaTeX, tlmgr, latexmk, fontspec | PASS |
| Bibliography, index and glossary processing | PASS |
| PDF-content verification | PASS |
| Functional workspace removal and unchanged installed inventory | PASS |
| Attached and actual verifier exit statuses | 0 and 0 |
| Persistent verifier container filesystem diff | Empty |

| Qualified evidence identity | SHA-256 |
| --- | --- |
| Original renewed installation transcript | `179a09397fdec7d29305fb051d187f07470da9569140be990477fbe7c427c953` |
| Selected package/revision manifest | `783b2403c40d9a90f25f8285b6a686e83c1e7913deddc32b54ebc0b9c3f80e4f` |
| Persisted database | `026529072d35a17c864711e88ee9b355bb0d3a660060dde5373a167c90f45456` |
| Persisted profile | `f5596e8d506c8545a3d67799f0e69e3b78d7c3e2587662bf525afcd4306bfe83` |
| Supplemental scheme structural identity | `ded05d27a6a1ac1a6de385ee6409719e394564759878739fe02aa61cc9a1d20d` |
| Installed inventory metadata identity | `a055b9e4dc382860332638a2606c900526f94097ee9d0a95f18b91305d1eec27` |

The supplemental records are distinct from the selected package manifest.
The authorized absent manual-page target is restricted to
`bin/x86_64-linux/man -> ../../texmf-dist/doc/man`, recorded owner
`texlive-scripts.x86_64-linux`, with documentation excluded and target
absent. The installed inventory identity covers verifier-defined
metadata, not a cryptographic content digest of every installed file.
Mandatory SHA-512 package-container verification is a separate
authenticated installation control.

## 5. Regression qualification

The successful renewed installation executed 180 qualification-control
and 256 maintained-verifier fixture assertions. The successful R2
actual independent verification continuation executed the following
regressions, retaining the accepted earlier case labels and sequence:

| Suite | Passed |
| --- | ---: |
| Renewed qualification controls | 180 |
| Accepted corrected independent verifier | 328 |
| Functional-continuation controls | 132 |
| Execution-policy R2 continuation controls | 178 |
| Combined | 818 |

The actual final cleanup execution repeated the unchanged 86
reconnaissance-control and 138 cleanup-control tests (224 sequential
assertions). Both also passed in cleanup preparation. These counts
represent assertions within their individual suites and runs;
repeated overlapping suites are not represented as distinct cumulative
requirements or tests. The offline fixtures and mocked Docker operations
supplement rather than substitute for the actual installation,
verification and actual authorized cleanup observations.

## 6. AI-Q15 scope, explicit authorization and actual cleanup

Following successful actual independent verification, the project owner
accepted the execution-policy documentation, authorized read-only
reconnaissance, accepted the resulting exact scope, authorized cleanup
preparation, reviewed the successful preparation and separately
authorized actual cleanup. The proposed-scope digest and exact sealed
preparation manifest were supplied to the execution runner.

The reconnaissance established an exact 21-resource inventory derived
from sealed original resource records and current global read-only
Docker observations. All ten containers were stopped. No external
container dependency on the proposed images or bridges and no
external image dependency blocker was identified. All unrelated
resources, the shared NVIDIA base image, all volumes and builder caches
were specifically excluded. All fourteen historical evidence
manifests and six additional pinned artifacts were reverified.

| Resource group | Containers | Images | Networks |
| --- | ---: | ---: | ---: |
| Original historical qualification and continuations | 3 | 4 | 1 |
| Renewed installation and initial verification | 2 | 3 | 1 |
| Structural continuation | 1 | 1 | 0 |
| Functional continuation and two Biber diagnostic controls | 3 | 1 | 0 |
| Successful execution-policy continuation | 1 | 0 | 0 |
| Total authorized | 10 | 9 | 2 |

Cleanup preparation retained an explicit no-authorization disposition,
ran both regression suites and repeated all observations without
modifying resources. In the actual invocation the runner reverified
the exact sealed preparation, accepted scope, candidate bytes, host,
historical records, daemon and complete global observed projection.

Only a separate explicitly authorized mode could enable the sequential
removal boundary. A persistent exclusive execution claim prevents
automatic execution replay or resume. Before every individual command,
the runner compared a fresh observation to the accepted projected
inventory minus only preceding verified removals. It wrote a durable
intent record before invocation, checked the actual exit status and
hashed command output, then re-observed all resources to establish
exact absence without collateral changes before advancing.

The actual sequence used single exact full-ID container removals with
no force or volume removal, followed by exact full-ID network removals
with no force or disconnect, then ordered full-ID image removals with
no force and --no-prune. No global prune, rebuild, installation or other
unscoped mutation was performed.

Observed actual execution record:
`RI-I07d/AI-Q15/cleanup.10ahpmix`.

| Step | Resource kind | Verified removed identity |
| ---: | --- | --- |
| 01 | Container | `2a725db108d6f28a3fc557ed6786861fd7ea0705c68e8c864dbc6e0b9a271677` |
| 02 | Container | `558f5ecb9cf731a93b238f019b530330e94c259e71f5325e60733e38cebef5fe` |
| 03 | Container | `616852b56b00e378f278871679f27801d054551b353f6b23058d37c9b42d1782` |
| 04 | Container | `640d74d0184fee1673679f083ef303e2ccc779d8bcda1be308ddd2e18c75ff93` |
| 05 | Container | `78657c56b37fa300632ac33c99bf58bcc2d61352f6b01eb348585679d8facc2c` |
| 06 | Container | `a831419be2ac06f4f13829ebc7189faf8f8471f9b414dc6975a5676d02293b23` |
| 07 | Container | `ab63f06d57aad149418e6c313030003ce441ebec27edafc26f03580a0f923e13` |
| 08 | Container | `c8bdb9f81fcb21de910a8d6746549f48c9a735684bb7b164f9dd5de004942628` |
| 09 | Container | `dd17a6458d2fbba0e16d78319bcf0491ed73382761c4ef012bb0063cb7c04b52` |
| 10 | Container | `e7e8a09dbba702dc3edeb4dea92fc48d97c1289c84e3d170b597e8475c544501` |
| 11 | Network | `5cd58b9ae5d319d9a9e2448c20bbf97b4ab159f5aac0ddf10d60e909412eba77` |
| 12 | Network | `d5f545c9bde449fcc26a4c620519e61b3b082b7b8dece61f6defce7e07d8f8a1` |
| 13 | Image | `sha256:30c59b1900abc3e25cc234878e454b30483b0e953c3c5a46c8059fa16bb658b2` |
| 14 | Image | `sha256:fa8dffcd6051c4aec6f05b69f2b0a9523a5674ae5c8a050a043b58e7fcea8892` |
| 15 | Image | `sha256:c3363b520c2bdc31792db75f289b01a78514eb29919a0f16c36a5ba275b888f1` |
| 16 | Image | `sha256:a8fef752ccded2869efea7bbfae6b13da09dce3c48ca4e5ff5f60857ee4bb9bf` |
| 17 | Image | `sha256:fb6d33429b8d584cfd652eed798543b330e50eeb9027d6dc121c581a1cfff492` |
| 18 | Image | `sha256:64e610871fe59434d39ad39ed7e376df4ff384fb758dcf5fc8d11ab62de8f9b9` |
| 19 | Image | `sha256:3cc1e894e8fc57542ff72c9aeca46cc77aacf317efaee3ed6d96cc9787c07efb` |
| 20 | Image | `sha256:eecc3fdbac0065aeec57c4c0eeea228fd0c0442aea181ce4e6182fbea80fc652` |
| 21 | Image | `sha256:4d1a46b1fa1418e3d0e8b7995334c310699f115f7bcf923d4eafc0e806794340` |

All 21 ordered scoped removal markers passed. The protected observed
global inventory projection, native host, Git baseline and preserved
evidence checks passed. The counts implied by the accepted inventory
and exact successful removals are:

| Resource kind | Initial count | Removed | Remaining |
| --- | ---: | ---: | ---: |
| Containers | 28 | 10 | 18 |
| Images | 114 | 9 | 105 |
| Networks | 9 | 2 | 7 |
| Named/listed volumes | 25 | 0 | 25 |

These are the qualification-time inventory counts derived from the
accepted inventory and verified exact removals; they are not a claim
about later unrelated daemon activity. The projection covers relevant
resource identities, metadata and dependencies, not the contents of
all unrelated filesystem trees, volumes or caches. Docker inspection
and removal are not a single atomic transaction; the fail-closed
controller checks before and after every command. No cleanup
interruption or partial result was reported.

The successful terminal marker was:

```text
PASS: AI-Q15 scoped cleanup and AI-Q16 host/evidence preservation; 10 containers, 2 networks, 9 images removed
```

The qualification containers and runnable images, including the
actual installed trees, were deliberately disposed of. The shared base
image and documentary evidence remain; qualification-layer images are
not production deliverables.

## 7. Qualification evidence identities

All following paths are relative to
`$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/`
on Denali. The evidence is controlled outside Git. Historical source
records and manifests are not rewritten or superseded in place.

### 7.1 Historical and successful execution records

| Sealed evidence manifest | SHA-256 |
| --- | --- |
| RI-I07d/run.0terczci/EVIDENCE.sha256 | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| RI-I07d/continuations/run.2g0yc5q3/EVIDENCE.sha256 | `68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75` |
| RI-I07d/continuations/run.3r6ws1i5/EVIDENCE.sha256 | `1269590a31452b47d6bf3f7367f42ab265ffac470c121f51455c165bdc4c0787` |
| RI-I07c-correction/run.sgu1ia_q/EVIDENCE.sha256 | `69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434` |
| RI-upstream-20261219/container-preflight/run.xh3JZwpE/EVIDENCE.sha256 | `72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047` |
| RI-I07c-maintenance/run.y4o0hwhs/EVIDENCE.sha256 | `5b23da670bf4fedbc498696529379330f4119b40ba62dc74e7f7f6fb53bb4814` |
| RI-I07d/renewed/run.67t84g6q/EVIDENCE.sha256 | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| RI-I07c-structural-correction/run.c7451u3d/EVIDENCE.sha256 | `0bd0943348d7d35528a34a4a6362b8e79e0ed49e48c66a1db3e3c2e9c6a322cb` |
| RI-I07d/renewed/run.aboxr0jq/EVIDENCE.sha256 | `80f7bbcd97ac7b10ee6b06ac9edbdba310e5a2d089103f75d158661c37956021` |
| RI-I07c-functional-correction/run.sqfirod5/EVIDENCE.sha256 | `7810ea7b78296b6bfd8adb784331c34660df826d65e40d52800ff4a3ec0921e3` |
| RI-I07d/renewed/run.ak271s68/EVIDENCE.sha256 | `734abd6d41108af96bddf0294c15119245ec9b7f300cdde085fe230e9a0b5cfb` |
| RI-I07d/renewed/diagnostics/biber-execution.Jbge62HY/EVIDENCE.sha256 | `228d65f53ea7f91df13f80ca50ff2a538dd00fae3632147ee91759d92bcf6877` |
| RI-I07d/renewed/run.57ff8lje/EVIDENCE.sha256 | `0b9385ad172856557d9c6413fd7fbd919ec451206c9def8958cfaa3a60ff9a87` |
| RI-I07d/renewed/run.mtug_xzw/EVIDENCE.sha256 | `5de0c34f323065d6fbdacc74b8406fcc70fc87edd3db718235da59c0f0284a94` |
| RI-I07d/AI-Q15/recon.2skuet2a/EVIDENCE.sha256 | `ed1db92f618635259393fbf63e891af58754233e7f19a4fa6f31993e1a24ffda` |
| RI-I07d/AI-Q15/prep.4cuiy0yz/EVIDENCE.sha256 | `190189f2643127455a765bfcb5e07c2e74fb5249c7293ad269bdad59c9385cc8` |
| RI-I07d/AI-Q15/cleanup.10ahpmix/EVIDENCE.sha256 | `9fae057c1b53bb6a459aab7302f8f713a9a2b4dcf554087434d82fcb5e39e02c` |

### 7.2 Additional pinned historical artifacts

| Artifact | SHA-256 |
| --- | --- |
| RI-I07d/diagnostics/permissions/bipp-texlive-RI-I07d-permissions.nLJ6Zx9c.log | `af255d7b0ecfffccb4069f3258713653bc5ffddab6611273552b012bca8a3845` |
| RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-symlinks.nwdUAn4T.log | `ce7350cd7af63f9c85b114fe7c2e813ebd6fa2938ce1d2d670e57c11c82be609` |
| RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-database.3mdPFeQ0.log | `4afe40dc78c58a1663fec30c676226b19e89a33c5dd299ccee4114c4e718b3f2` |
| RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-kpathsea.GvuUaPac.log | `634156919e26e1b4148044ec57e1a7e8c09dd86f3cf52059abe841d10ffde09a` |
| RI-I07d/renewed/execution-policy/texlive-RI-I07d-execution-policy-continuation.zip | `fc9c38c2ec9c6b86cd63420892eb58273bda815eb492ec2699d1747066af1d95` |
| RI-I07d/renewed/execution-policy/texlive-RI-I07d-execution-policy-continuation-r2.zip | `c15ecbfd8c7dfdfcf3c47e9b4e86b29a77471d75cdec308bd86b925001b4bb8a` |

### 7.3 Closure-specific evidence and preserved candidate identities

| Artifact (relative to RI-I07d/) | SHA-256 |
| --- | --- |
| AI-Q15/texlive-RI-I07d-AI-Q15-reconnaissance.zip | `9e5479c149de9f1f7f387d1217121c335fcd735e6699b1ae959b26d8e0bc4211` |
| AI-Q15/SHA256SUMS | `13205ee14d622cd6cb7f25f4caeb4beafec117ed6b9af86d9e34ad2a014f5c6a` |
| AI-Q15/recon.2skuet2a/proposed-scope.json | `d4fb15ac9ad675f51443120668a4e37942850ef6dd52fdf32769559137821702` |
| AI-Q15/cleanup-candidate/texlive-RI-I07d-AI-Q15-cleanup.zip | `31eb42858b24777d3d73607d15c4cb23392f67885f4cb2b72bfd1c0c733d5394` |
| AI-Q15/cleanup-candidate/SHA256SUMS | `f7be3a2cc4aadb4de28bbde0a30abef04892d6ec382138f6957e360e57783543` |
| AI-Q15/prep.4cuiy0yz/disposition.json | `56b508213d39c461e2013f6fd82c9b46a4b600d20669fd608af663082b23badb` |
| AI-Q15/prep.4cuiy0yz/removal-plan.json | `36b798f1bcbcfae42e83a9d77b69fd24b19d1dd34d69066da737f608ae73c097` |
| AI-Q15/prep.4cuiy0yz/qualification.log | `86254c447fc792551a1e142036088da99daf4073ffebdc530aeeab5154cfc566` |
| AI-Q15/cleanup.10ahpmix/EVIDENCE.sha256 | `9fae057c1b53bb6a459aab7302f8f713a9a2b4dcf554087434d82fcb5e39e02c` |

The final cleanup execution directory was sealed by the actual
runner; its manifest digest was reported in the terminal transcript.
It contains the candidate manifest, exact authorized scope/preparation
record, regression control logs, original plan, before/after live
projection, host and historical evidence observations, step-by-step
intent/receipt/before/after/verified records, terminal log and final
disposition. Retain the exclusive execution claim without alteration.
The final evidence readback must verify the manifest and all members,
and confirm the exact 21-step execution records and final disposition
before accepting the documentation baseline.

The qualification document author reviewed the supplied Denali
execution and preservation transcripts and the controlled candidate
source bytes in the authoring workspace; the author did not
independently inspect the live Denali daemon or directly read Denali
execution evidence files. The reported digests identify the evidence
to be verified on Denali rather than constituting independent remote
measurements.

## 8. Consolidated qualification control matrix

| Control | Qualified evidence and outcome | Result |
| --- | --- | --- |
| AI-Q01 | Exact accepted Git and controlled input identities, candidate manifests and sequential regression controls revalidated for actual installation, verification and cleanup; native executable observations. | PASS |
| AI-Q02 | Local daemon, pinned base image and dedicated image identity and storage capacity verified for renewed installation. | PASS |
| AI-Q03 | Inspected dedicated restricted root-identity installation container and dedicated bridge before start; no host mounts or privileged container. | PASS |
| AI-Q04 | Actual in-container invocation restrictions, fresh destination and private bootstrap resources controlled, AI-Q04–09 actual success marker. | PASS |
| AI-Q05 | Signed installer authentication, signer authorization, six security patch applications, reviewed 20261219 content and complete source checkpoints and syntax gates. | PASS |
| AI-Q06 | Authenticated release 2026 and selected-package preflight, actual reconciled 5,339-package manifest identity. | PASS |
| AI-Q07 | Mandatory profile, fresh-destination and capacity gate; selected byte estimate and available capacity verified. | PASS |
| AI-Q08 | Successful actual installer completion, exact package reconciliation and bootstrap terminal success rather than observational stop. | PASS |
| AI-Q09 | Both actual and attached installer exits zero, original digest-bound log and status evidence retained, controlled inputs and private bootstrap cleanup verified. | PASS |
| AI-Q10 | Stopped installation snapshot; exact 18-layer metadata normalization, audited verifier-only overlay; exact original installation evidence matched. | PASS |
| AI-Q11 | Separate restricted offline ordinary-user container; actual effective execution-policy guard passed. | PASS |
| AI-Q12 | Actual installed-tree structural verification, persisted database/profile and package identity, path/payload and metadata controls passed. | PASS |
| AI-Q13 | Actual real installed-tool functional verification, including Biber, LuaLaTeX, latexmk, fontspec, indexing, glossary and PDF content passed. | PASS |
| AI-Q14 | Both verifier exit statuses zero, private workspace removed, installed inventory unchanged, persistent verifier diff empty and evidence unchanged. | PASS |
| AI-Q15 | Explicitly authorized 21 full-ID removals individually verified in exact order; protected projected inventory unchanged. | PASS |
| AI-Q16 | Native executable identities unchanged, absent host /usr/local/texlive, accepted Git/native/candidate identities and historical qualification evidence preserved. | PASS |

The original installation-only success and the incomplete continuations
do not individually satisfy all these objectives. The consolidated
result relies on the renewed actual installation, successful independent
verification continuation and successful separately scoped cleanup.
It is not a claim that the original installer and original verifier
completed a single uninterrupted qualification run.

## 9. Disposition and next increment

The reported Denali execution evidence satisfies all sixteen RI-I07d
qualification objectives within their defined scope, including
actual authenticated unattended installation, separate actual independent
offline structural and functional verification and final resource
cleanup. The accepted runtime/security controls and prior design
decisions remain binding.

Recommendation: after final sealed-evidence readback, accept RI-I07d
within its defined scope and commit this consolidated record and the
previously accepted supplementary execution-policy document (if not
already committed) as a documentation-only qualification baseline.
No historical candidate or qualification log needs to be moved into
Git. The substantive accepted source baseline remains unchanged by
this documentation increment.

Remaining work is separate: production image build integration and
activation, production-specific invocation and runtime policy design,
and subsequent image/sandbox acceptance. The qualified base image is
protected, not a completed production Boomaga-IPP image. Later upstream
installer or source identity changes require the accepted maintenance
and requalification procedure; the successful qualification does not
authorize weakening trust controls to accommodate upstream changes.
