# TeX Live RI-I08a — Production image integration source qualification

**Qualification:** RI-I08a, production-image integration source implementation

**Design decisions:** RI-DD-46 through RI-DD-52, to the extent implemented and
qualified by this increment. Actual production-image construction, OpenShell
acceptance and activation remain subsequent qualification activities.

**Qualification record date:** 2026-12-20

**Disposition:** The corrected RI-I08a-r2 candidate passed ordinary-user
source qualification on Denali. All 681 sequential regression assertions
passed, and the original and renewed actual installation filesystem-change
records were independently replayed unchanged. This record is proposed for
project owner acceptance and source baselining. It does not authorize a
production image build, promotion, sandbox recreation, or resource removal.

## 1. Purpose and scope

RI-I08a integrates the already-qualified TeX Live 2026 authenticated
installation and independent installed-tree verification controls into the
Boomaga-IPP Codex production-image construction source. The preceding
RI-I07d actual installation, verifier qualification and scoped resource
cleanup were accepted and documented separately.

The implementation is deliberately staged:

- RI-I08a: source integration and offline qualification of the candidate
  implementation, including replay of sealed historical actual evidence.
- RI-I08b: explicit construction of a production candidate, actual
  authenticated unattended installation and independent restricted offline
  verification of the resulting candidate.
- RI-I08c: actual OpenShell acceptance, including SRS and UIS document builds,
  followed by separate owner-approved activation, rollback and resource
  disposition.

A passing source qualification is not a claim that a new production image
exists or that it is usable under the OpenShell gateway. The final RI-I08a
qualification invoked neither Docker nor OpenShell, and made no actual
installation or production activation.

## 2. Accepted source and image identities

| Controlled identity | Value |
| --- | --- |
| Accepted clean Git baseline, main and origin/main | `c4fffb6ecb5909152f3dd33d9bbbe259e122ddcf` |
| Qualified Linux/amd64 base reference | `ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e` |
| Qualified local base image ID | `sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf` |
| Existing approved and rollback tag | `openshell/bipp-codex:qualified-20260906` |
| Existing approved and rollback image ID | `sha256:291ee1f6c2ad40ad4088f83e7c9bdac1c51c4039dd01457ceceee1f379ca9aff` |
| Accepted bootstrap SHA-256 | `d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a` |
| Accepted independent verifier SHA-256 | `6715825a80b5b0cd736e23a2800b8def504a721b0140109833de91397239b694` |
| Specification font manifest SHA-256 | `2128b62cd54e83b86226b228b1d5ec9af595cd232551ead9ab6ecf14008fa48d` |
| Qualified runtime execution guard SHA-256 | `011ae63f1d7982f68223d6393c558ad08bd27adef621f90df23c551328029b84` |
| Initial approved-image lock SHA-256 | `ab7b238c635fadd0507b7a7a1e398866a101c3b826bbebe47e99cca51b990a38` |
| Qualified candidate-control manifest SHA-256 | `a34216122a9df90cff02036201cbe6fd4639d19061d325d774760c0651784b6d` |

The image identities were established by the preceding read-only
reconnaissance, not re-inspected through Docker in RI-I08a. The source
qualification confirmed the exact input bytes, current Git baseline and
initial lock. It did not select a replacement approved image.

## 3. Production candidate construction design

The revised Dockerfile defines a foundation image, not an installation or
activation entrypoint. It pins the previously qualified local base reference
and provisions explicitly version-selected Codex and Rust releases, required
native development libraries, the existing six-patch TeX Live bootstrap
inputs, immutable font assets, and the qualified observer and verification
controls. The authenticated TeX Live installation is deliberately not invoked
during a Dockerfile RUN operation.

The production controller exports a private build context from the verified
committed source and checks identities against the accepted original baseline.
It requires a clean main corresponding to origin/main, a local Docker daemon,
the qualified base image, the approved production/rollback image identities,
and the required storage capacity. The new foundation and later candidate
use run-specific tags, not the active latest tag.

The intended actual installation runs in a dedicated restricted
non-privileged Docker container. Root inside the container is used for
installation, with dropped capabilities, no-new-privileges, controlled
namespace and network configuration, no host mounts or devices, and the
qualified installation invocation. Original installation status and transcript
are collected and independently reconciled. Filesystem changes must pass the
restricted production scope, including the narrow correction in Section 6.

After successful installation, a stopped-container snapshot is normalized
by metadata only. Candidate normalization requires exact equality of the
snapshot and candidate filesystem layers, an inert default command, no
healthcheck executable, and the intended sandbox user and work directory.
The previously qualified independent verifier runs in a separate ordinary-user
container with network none, read-only root filesystem, all capabilities
dropped, no-new-privileges, and the exact qualified private executable
tmpfs policy. No persistent verification-container filesystem changes are
permitted.

The production verifier additionally checks the ten historical specification
font identities, public TeX wrappers and actual command targets, executable
versions, Fontconfig and Kpathsea resolution, and development dependencies.
The two approved EB Garamond variable TTF files are provided from the
repository by their exact committed byte identities. The other eight OTF
assets are expected from the authenticated TeX Live tree and must match the
historical font manifest. A discrepancy is a candidate verification failure,
not authorization to substitute fonts or revise expected digests.

The candidate controller records its output in a private evidence directory
outside Git, seals the evidence and retains its identified resources on either
successful construction or failure. It does not promote or delete resources.
Later acceptance and explicitly scoped cleanup are distinct activities.

The controller requires explicit numeric Codex and Rust release versions.
Those versions have not yet been chosen for RI-I08b. The APT package
repositories, npm distribution, Rust installer and live authenticated TeX
repository are time-dependent external inputs. Consequently this source
qualification does not establish byte-for-byte reproducibility of distinct
production builds.

## 4. Sandbox launcher and approved image identity

The production launcher remains bound to the qualified standalone OpenShell
CLI version 0.1.11. The existing normal sandbox and repository-preservation
behavior are retained. It uses the two-line approved-image lock containing
an explicitly qualified tag and exact local Docker image ID.

Creation and explicit fresh recreation require validation of the lock and the
local image identity; the lock and identity are rechecked at the creation
boundary. The launcher does not automatically build or promote an image.
Ordinary existing-sandbox resume remains possible without recreation. The
existing fresh-recreation repository safety check and explicit force-fresh
recovery option are preserved. The reserved verification sandbox is retained
for review and is not automatically removed.

These checks assume a trusted local daemon and host account; concurrent
external mutation of image tags or resources is unsupported. Tag validation
before and after creation detects retagging but is not an atomic Docker
image-ID reservation.

Only the image-level README and CONTEXT are revised by this increment.
Earlier top-level launcher documentation and historical bootstrap and patch
documentation remain preserved and must not be interpreted as current
instructions to automatically build latest.

## 5. Original source qualification failure and reconnaissance

The first RI-I08a candidate was verified against its archive and manifest,
matched the accepted Git and controlled input identities, and verified
the historical evidence. It stopped during actual installation evidence
replay before the Denali regression suites ran:

```text
ERROR: RI-I08a: ValueError('unexpected installation filesystem change: C /usr/sbin')
```

This failure exposed an incomplete permitted-path inventory in the newly
introduced production filesystem-change restriction. It was not a failure
of the previously accepted actual TeX Live installation or independent
installed-tree verifier. The original candidate and failed qualification
record must remain unchanged.

Subsequent read-only reconnaissance verified the sealed original and renewed
RI-I07d actual installation records and classified the complete Docker diff
inventory:

| Observation | Original RI-I07d | Renewed RI-I07d |
| --- | ---: | ---: |
| Total unique records | 203074 | 203097 |
| TeX Live installed-tree records | 203065 | 203088 |
| Installation qualification evidence | 3 | 3 |
| Previously permitted ancestor or temporary directory records | 4 | 4 |
| Outside the new permitted scope | 2 | 2 |
| Deletions | 0 | 0 |

Both actual records contain exactly the same two previously unadmitted
records:

```text
A /usr/sbin/docker-init
C /usr/sbin
```

No additional unadmitted record was found in either installation. The
diagnostic did not alter Git, the historical logs or Docker resources. The
failed qualification log and reconnaissance log were separately preserved
and their SHA-256 digests were reported by Denali.

## 6. Corrective filesystem-change acceptance criterion

The corrected production controller admits the complete observed pair only
when the exact stopped installation has an affirmatively verified Docker
Init configuration. The inherited qualified installation-container
validation remains required, and is reapplied to the stopped installation
before the additional record-level rule is applied.

Both records must be present together if either occurs; neither may have a
different operation type or path. A diff with neither record remains
permitted. Other changes beneath /usr/sbin or elsewhere outside the existing
permitted installation paths are rejected, as are duplicate filesystem paths,
unexpected operations and deletions. The existing evidence, installed-tree
and verification empty-diff requirements remain unchanged. The controller
retains an explicit record of the init policy and observed pair during the
actual candidate build.

This is a narrow exception to the record-level Docker diff criterion,
not an independent assertion concerning the contents or ownership of
docker-init, nor authorization to modify executable files under /usr/sbin.
Actual candidate construction and independent verification remain required.

Exactly four members of the corrective archive differ from the original:
the production controller, its regression harness, the source qualification
runner, and the candidate README. The original archive is verified by its
exact digest, and all other payload files remain byte-identical. The
production changes in this correction concern only the controller and its
harness. No changes are made to the TeX Live bootstrap, patches, profile,
destination validator, independent verifier, runtime guard, Dockerfile,
font sources, approved-image lock or OpenShell policy by the correction.

## 7. Denali qualification results

The corrected source runner checked the accepted clean Git baseline, the
candidate artifact inventory, the original archive's identity, exact
historical evidence manifests and the original and corrected source
identities. It checked Python syntax and shell syntax, the ten font pins
and initial rollback lock, and retained all 145 original regression cases
as exact test-source prefix.

The runner verified the historical diff byte identities and exact record
counts. It confirmed that both historical created/exited container records
had affirmative Init configuration and consistent stopped installation
identities, reproduced the original RI-I08a rejection on each, and accepted
only the observed pair under the corrected rule. All 203074 original and
203097 renewed historical diff records remained unchanged.

The sealed renewed actual installation transcript and independent verifier
evidence were replayed unchanged. Their verified selected-package count was
5339, with manifest SHA-256
`783b2403c40d9a90f25f8285b6a686e83c1e7913deddc32b54ebc0b9c3f80e4f`.
The historical independently verified installed inventory contained 203088
entries, with metadata SHA-256
`a055b9e4dc382860332638a2606c900526f94097ee9d0a95f18b91305d1eec27`.

| Regression suite | Passed / expected |
| --- | ---: |
| Accepted renewed RI-I07d qualification controls | 180 / 180 |
| Accepted RI-I07c independent installed-tree verifier | 328 / 328 |
| RI-I08a production source and launcher controls, including 28 corrective cases | 173 / 173 |
| **Combined** | **681 / 681** |

The supplied Denali transcript was checked for all three complete sequential
assertion groups and absence of failed assertions in the regression output.
The original candidate rejection and corrected positive historical replays
were reported. The runner revalidated the exact Git baseline, controlled
candidate, historical evidence and native host after execution.

Final result:

```text
PASS: RI-I08a-r2 production image integration source qualification; 681 regression assertions; no Docker, actual installation, OpenShell or activation
```

All new source regressions use synthetic image and container records,
transcripts and executable substitutes, not actual production image execution.
The positive actual-data checks are read-only replays of previously sealed
RI-I07d artifacts, not new actual installation or TeX execution.

## 8. Qualification evidence and proposed baseline artifact inventory

The evidence root on Denali is:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I08/RI-I08a
```

| Artifact or record | SHA-256 |
| --- | --- |
| Original candidate archive, texlive-RI-I08a-candidate.zip | `2b925e4afdc720b613a1f93b31ec31fdbb8ef78fdbd3e71cb5e4abd3ca7e8c85` |
| Original candidate SHA256SUMS | `f9207c491d1abdcdef80ae39900f6a5a95b1dd6e89f923cd0d8aad04d7801e9b` |
| Corrected candidate archive, texlive-RI-I08a-candidate-r2.zip | `3e76698a446adecaa0e0cc98a850b9a64fe8f4f6f3220c046fad558254e563b4` |
| Corrected candidate SHA256SUMS | `76b9cf701ea8810283f860d98b0c1ee72f102d06252c94db60fffd892f1f3191` |
| Preserved failure log, bipp-texlive-RI-I08a.TjoTbUK7.log | `c5cad21746f6bd0a3b5e7cf125bee8c6320469ac8e910d4bc6be5a15a45df8fe` |
| Preserved reconnaissance log, bipp-texlive-RI-I08a-installation-diff.Zm8ZVUxn.log | `6a516538f6fe6749b7088eb172f34eb9263577e3e5ed812f08e73fe784df638a` |
| Original RI-I07d run.0terczci EVIDENCE.sha256 | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| Original installation-diff.txt | `4e4fb47d2824d57c39330b739cd425f8fbbf89dd6ab65787322bfeb4fd3e6cb1` |
| Renewed RI-I07d run.67t84g6q EVIDENCE.sha256 | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| Renewed installation-diff.txt | `de5d771cdceec63af77b4779fbb4a5c360b8cca89a6ae8b6f66ba4454d48702f` |
| Successful RI-I07d run.mtug_xzw EVIDENCE.sha256 | `5de0c34f323065d6fbdacc74b8406fcc70fc87edd3db718235da59c0f0284a94` |
| Successful AI-Q15 cleanup.10ahpmix EVIDENCE.sha256 | `9fae057c1b53bb6a459aab7302f8f713a9a2b4dcf554087434d82fcb5e39e02c` |

The successful Denali qualification log is
`/tmp/bipp-texlive-RI-I08a.hdtrmQ8v.log`. Its exact on-host digest has not yet
been reported and must be recorded during evidence preservation before
the baseline commit. Both archives, both archive manifests, original and
corrected candidate artifacts, failed qualification and reconnaissance
logs, corrected qualification runner and log should remain outside Git as
historical qualification artifacts. The corrected candidate manifest
provides the exact artifact bytes proposed for installation.

The proposed Git inventory consists of the fourteen paths under the
corrected archive's changes/ tree and this qualification document at
openshell/codex/image/TEXLIVE-RI-I08a-PRODUCTION-IMAGE-INTEGRATION.md.
The five existing image/launcher source and documentation replacements are:

- openshell/codex/create-bipp-sandbox.sh
- openshell/codex/image/CONTEXT.md
- openshell/codex/image/Dockerfile
- openshell/codex/image/README.md
- openshell/codex/image/build-image.sh

The nine new reusable production and regression inputs under
openshell/codex/image/ are:

- production/CONTROLLED.sha256
- production/approved-image.lock
- production/build-production-image.py
- production/qualified/observe-texlive-RI-I07d.py
- production/qualified/runtime-execution-policy.py
- production/qualified/test-verify-texlive-RI-I07d.py
- production/qualified/verify-texlive-RI-I07d.py
- production/verify-production-image.py
- tests/test-production-image-integration.py

The four historical reusable helper files under production/qualified are
unchanged qualified helper bytes; the historical controller is used as
an imported control library, not as the production entrypoint.
The archive-level README, BASELINE.sha256, qualification runner and
SHA256SUMS remain qualification artifacts outside Git. No unrelated files
are proposed for baselining.

## 9. Qualification disposition and subsequent authorization

RI-I08a has passed within its source-only qualification scope. The original
failure and the explanatory and corrective evidence must remain distinct
from the successful qualification record. The correction must not be treated
as retrospective alteration of historical RI-I07d evidence.

The owner is requested to accept this document and RI-I08a within the
defined scope. Successful qualification evidence must then be preserved and
the exact corrected source and proposed documentation separately committed
and pushed to the accepted baseline.

RI-I08b requires an explicit selection of Codex and Rust versions and an
authorized actual candidate build. New installer source, package selection,
capacity, execution and verification evidence must be evaluated under all
unchanged qualified controls. The actual resulting production candidate
must be independently verified; source fixtures and historical replays
cannot satisfy that requirement.

RI-I08c requires actual acceptance through the qualified OpenShell gateway
and project policy, including real SRS and UIS document compilation and
development-runtime checks. Activation by changing the approved-image lock,
promoting a tag, recreating the production sandbox, rollback and cleanup of
candidate or prior resources require separately authorized dispositions.
Existing approved and rollback image identities remain unchanged at the
RI-I08a qualification boundary.
