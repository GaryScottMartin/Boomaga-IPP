# TeX Live RI-I08b — Consolidated frozen-source and repository-policy source qualification

**Record date:** 2026-12-20

**Design decisions:** RI-DD-53 through RI-DD-58

**Disposition:** Revision 4 passed the complete ordinary-user consolidated source
qualification on Denali. Proposed for project owner acceptance within the
source-only scope described here. RI-DD-56 actual retained-foundation
continuation remains pending. This record does not qualify a production image,
authorize an actual installation, initialize production repository state or
activate an OpenShell image.

## 1. Background and qualification boundary

The initial RI-I08b production construction run, `RI-I08/run.jdlc041j`,
successfully built its explicitly selected Codex 0.179.0 / Rust 1.100.1
foundation but stopped before normal installation when complete installer-source
integrity verification rejected `tlpkg/installer/ctan-mirrors.pl`. The
independent December 20 capture authenticated the exact rejected upstream
archive. Comparison against the previously qualified December 19 source
identified the mirror-catalogue change. The cause of mirror withdrawal was
not established; a frozen installer catalogue is not authority to contact
its mirrors.

The accepted follow-on repository-policy component qualification established
the separate authorization and freshness mechanisms. See
`TEXLIVE-RI-I08b-REPOSITORY-POLICY-QUALIFICATION.md` for its detailed policy,
component test coverage, and historical reconnaissance evidence. This record
covers their consolidated integration into the frozen-source production
construction and independent verification source.

The accepted RI-I08a baseline remained
`0f96617bf398b1d16a62b5c0b467354946a7db66`, with main and origin/main
equal and a clean working tree. The runner performed no Docker operation,
privileged operation, actual installation, live package download, production
checkpoint initialization, Git modification or production activation. The
native host installation boundary remained absent.

## 2. Implemented design decisions

| Decision | Consolidated scope |
| --- | --- |
| RI-DD-53–55 | Freeze the authenticated December 20 installer source and its signed checksum and detached signature. Verify trusted ancestry, regular-file metadata, link counts, size bounds, exact content pins, authorized signature and archive SHA-512. Apply the preceding six security patches and the exact seventh repository-policy patch with complete source inventories and syntax validation. No controlled installation falls back to a mutable installer download. |
| RI-DD-56 | Preserve the failed production run and foundation for separately controlled continuation. This qualification prepares the corrected source and verifies historical evidence; it does not resume the failed container, rebuild the foundation or execute the continuation. |
| RI-DD-57 | Independent, explicit repository authorization; host authentication and canonical observation; isolated runtime reauthentication and controlled transport. The frozen mirror list is not authorization. No redirects, automatic alternate mirror selection, proxy-derived route or unauthorized endpoint fallback. Existing package checksum, release, preflight, destination, capacity and completion gates remain required. |
| RI-DD-58 | Explicit persistent initial floor, authenticated monotonic repository identity and time, durable checkpoint publication, canonical per-run observation bound to controlled context and runtime manifest, and independent persisted-observation verification. Missing, malformed or conflicting state is not automatically initialized, repaired or reset. |

The frozen installer archive, checksum and signature are external controlled
inputs. The source candidate contains the exact changed source overlay,
baseline and candidate manifests, regression suites, runner and historical
correction diffs. The external archive is not silently retrieved from an
uncontrolled live URL during controlled installation. Prepare-only maintenance
diagnostics remain separate from installation authority.

The qualified endpoint and policy are unchanged from the accepted component
qualification:

| Parameter | Accepted value |
| --- | --- |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |
| Annual release | 2026 |
| Maximum signature age | 259200 seconds (72 hours), inclusive |
| Maximum future signature tolerance | 300 seconds, inclusive |
| Initial repository revision floor | 81647 |
| Initial authenticated signature epoch | 1797727783 |

Initial database SHA-512:

```text
a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c
```

The host checkpoint initializer authenticates the sealed historical signed
floor and uses the qualified atomic no-replace protocol. The private fixture
demonstrated initialization and refusal to reinitialize; no production floor
was created. New live observation must meet the approved endpoint, positive
clock-synchronization attestation, signature/freshness, rollback and
equivocation checks before Docker construction. The installer agrees with
the host observation independently. The verifier binds the persisted
observation and the new bootstrap identity.

A valid historical signature is not evidence that the archived observation is
fresh at a later time. A valid signed repository is also not evidence of
compatibility with the frozen installer, or a guarantee that a mirror is
uncompromised or serving the very latest repository. Authorization changes
and frozen-source updates require separate controlled review.

## 3. Controlled input and candidate identities

All values in the following table are SHA-256 digests unless otherwise
identified.

| Artifact or identity | Value |
| --- | --- |
| Original RI-I08b failure EVIDENCE.sha256 | `a398b70e832b9ed68eebeb2b6e349dce48423d320a3b04c439c89bccb0004099` |
| Authenticated upstream capture EVIDENCE.sha256 | `e6aaed4f4de2465d577af3bd5e870b6f13f4dc6f9ba5d2833531cff909f27351` |
| Historical repository reconnaissance EVIDENCE.sha256 | `4a4fd00b794cda6032559d8babd0bb1f711f7766f00772dcedd833e49fc13855` |
| Accepted renewed RI-I07d installation EVIDENCE.sha256 | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| Repository-policy component r2 manifest | `fff24beaaedc12cfd755084eb8531d0348c4d6ef77d73218eddef3458d6aeb39` |
| Frozen installer archive | `95be48c4f30ec0dc3e522f780c18aa75ce467ae5b49c9ff7cf29b9f83b11e9c4` |
| Frozen signed checksum | `f8d02eb615b6b8fc4ab4dd9b50facf81d24d85ae92c84ea14b10ebe5d09282a3` |
| Frozen detached signature | `164eae56b9129fa93b6d26382ae496833983243d1a408847e32472c805221fd8` |
| Seventh patch | `e0a0a984dc796aa38459553bdc592394456a3c1187f92310904db4a843dbd32d` |
| Qualified new bootstrap | `1dc81f417baf970d037cbdcc80321433b8cc341cb2e48bf8cf91802406ce130e` |
| Independent installed-tree verifier | `7180283405cc0fd59a3ac1f518d3952b75ff443509371c459102fdba510cdd1d` |
| Production construction controller | `d0528b7e99d8ff4bd77efe2c4720ab5b9423a46f36a249a6819f66a131f0cd4a` |
| Production controlled manifest | `9384e15a1b05d1c4db4ce67addc1c4cc11681c7ace8c1b0d7956f5052404bfed` |
| Revision 4 candidate ZIP | `2308cc69302dfe3595a5f62a3995797eead436d6486698ac7b99411573862caf` |
| Revision 4 SHA256SUMS | `9ab957c1b6ff7cd07c9d8a6f4d33707153add34964787427324230cd1a32a27c` |
| Revision 4 BASELINE.sha256 | `b1ec973d2548e03b83aaa1b4f2049c44061fa594e27941dba02658e694a7a9df` |
| Revision 4 runner | `ca0e1e2c2ec6e3101eea9e4dd0d1c514465e6282c577230bf70cdc03ab094ac3` |

The authenticated archive SHA-512 is:

```text
536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74
```

The full candidate SHA256SUMS is the authoritative byte inventory, including
the exact approved overlay, tests and helpers. External source files are
independently bound by production/CONTROLLED.sha256.

## 4. Qualification history and corrective revisions

All incomplete attempts retain their original logs and archives; none is
retroactively relabelled successful.

* **Revision 1:** Actual authenticated integrated source preparation passed,
  but the independent pristine replay rejected directory metadata. The
  workspace inherited setgid from Denali's mode-2755 HOME. GNU chmod 0700
  preserved the inherited setgid bit. The exact failure was reproduced
  locally. Revision 2 explicitly clears special bits with chmod 00700 and
  checks exact mode 700 before creating children.
* **Revision 2:** Integrated source preparation and independent pristine and
  first-patch comparisons passed; the independent second-patch comparison
  failed. Read-only reconnaissance found ordinary Git discovery reached an
  enclosing repository; the intentionally isolated replay passed all eight
  inventories. The specific byte-level cause of the earlier mismatch was
  not independently established. Revision 3 isolates replay from Git
  ancestry, inherited environment and configuration, and verifies that
  no repository is discovered.
* **Revision 3:** All nine integrated source checkpoints and eight independent
  inventories passed. The first four test groups passed 839 assertions.
  The fifth group stopped at assertion 84 with a repository_observation
  KeyError because the previously locally tested updated production
  integration fixture was inadvertently omitted from the delivered overlay.
  Revision 4 restores that exact test fixture and pins its predecessor;
  the runner and production implementation are unchanged. No security
  restriction, regression requirement or acceptance criterion was relaxed.

Historical evidence resides under
`RI-I08/RI-I08b/diagnostics/consolidated-source-qualification`, including:

| Record | SHA-256 |
| --- | --- |
| Original consolidated archive | `b25cc5846f88c9157d726436e6b7fad3c0b43f60f0d7ba46604b9ca90886fec2` |
| Original failed log | `884c14d097a76804b59044ec6e6c485abee92c0a8fa0ceddf479d516cc6744cc` |
| Revision 2 archive | `c654e7b2962c4ce9433cb5de501133ae48ef9e03ffd0b0d7cc412ee785273d9b` |
| Revision 2 failed log | `49b23bb47bf194c229ead2919a9833999a993e54171e16b10b504237221b8bdd` |
| Independent replay reconnaissance log | `c33e9ff4f85b45167c3242caf908b6d669241d0f0d808c648234863eb1372ea1` |
| Revision 3 archive | `97f5c967782afcaf04141a49585e658ee5dbdce54b9715a84e85f4e2c3b4ceab` |
| Revision 3 failed log | `1d6fc6cb9823acb2b4130cbc8a4c9d04c73be5b38eaa1086bc8699ddae24e79c` |

## 5. Successful revision 4 qualification

The user-reported Denali execution completed with the following nine sequential
regression groups. The pasted output was independently checked for exact
numbering, group plan and absence of failed TAP assertions.

| Group | Passed / required |
| --- | ---: |
| Seven-patch bootstrap | 159 / 159 |
| Signed frozen-source runtime fixture | 144 / 144 |
| Independent installed-tree verifier | 345 / 345 |
| Production evidence and observer controls | 191 / 191 |
| Production source and launcher integration | 174 / 174 |
| Immutable external source provisioning | 33 / 33 |
| Repository metadata inspection | 32 / 32 |
| Repository policy and signed metadata transport | 174 / 174 |
| Host checkpoint/observation and context integration | 10 / 10 |
| **Total** | **1262 / 1262** |

Actual frozen-source signature and digest authentication, ordered application
of all seven patches, complete integrated source integrity checks (pristine,
patch-1 through patch-7, and final), and Perl syntax validation passed.
Each full inventory comprised 84 files and 13 directories. All eight
independent pristine/patch-stage inventories exactly matched the already
qualified component inventories. No normal installation was invoked in
either source replay. The signed runtime fixture made zero installer HTTPS
requests and operated without privileged execution.

The repository policy suite exercised all 106 exact negative-policy reasons.
The final integration group authenticated the actual sealed historical floor
using trusted signing material and a disposable checkpoint, rejected implicit
or repeated initialization, and tested the production context export using
the exact committed ancestor and candidate overlay. No production checkpoint
was initialized. The preceding actual installation evidence was accepted by
its preceding verifier and rejected by the new verifier at its bootstrap
identity check; the historical evidence was not rewritten.

The runner revalidated the exact source candidate, accepted Git and native
host boundary, historical manifests and accepted policy-component artifacts.
The historical error marker for the changed mirror catalogue appears as
expected during verification of the original failed production record.

Final successful marker:

```text
PASS: RI-DD-53--58 consolidated source qualification; 1262 regression assertions; exact authenticated 20261220 seven-patch source preparation; historical policy evidence authenticated; no Docker, production checkpoint or normal installer invocation; RI-DD-56 actual continuation pending
```

## 6. Permanent evidence

Original successful log on Denali:
`/tmp/bipp-texlive-RI-I08b-frozen-consolidated.Y3kNbaxy.log`.

Candidate:
`~/Downloads/texlive-RI-I08b-consolidated-r4.gTadPkr2/texlive-RI-I08b-consolidated-r4`.

The successful log and candidate are to be retained read-only under
`~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I08/RI-I08b/consolidated-source-qualification`.
The preservation transaction must verify the archive and manifest pins, the
complete sequential test record, source checkpoint markers and exact
candidate bytes. The SHA-256 of the actual Denali log is to be calculated
from the retained original file during preservation and recorded in the
accompanying EVIDENCE.sha256. It cannot be inferred from the pasted transcript.
The candidate README and correction diffs remain part of the historical
qualification bundle outside Git. This permanent record and the qualified
source/test overlay are proposed for inclusion in Git only after acceptance.

## 7. Remaining qualification and activation gates

The successful source result supports acceptance of the consolidated
implementation of RI-DD-53–55 and RI-DD-57–58 within the specified source-only
scope and the evidence-preservation portion of RI-DD-56. It is not evidence
of a fresh live compatible repository, a successful actual unattended
installation with the newly integrated policy or a qualified production image.

After evidence preservation and explicit source acceptance:

1. Commit only accepted, byte-verified source and permanent documentation.
2. Revalidate the retained RI-I08b foundation, failed container, exact selected
   toolchain, historical evidence and protected host/Docker inventory.
3. Prepare and separately control explicit initial production checkpoint
   initialization and a new authenticated live repository observation.
4. Audit the minimum controlled overlay on the retained foundation, then
   qualify actual authenticated unattended installation in a new controlled
   container. Do not restart the failed installation container.
5. Perform independent actual offline structural and functional verification,
   including persisted repository observation and runtime execution policy.
6. Qualify OpenShell acceptance, separately authorized production promotion
   and activation, rollback identity and eventual scoped cleanup.

If the frozen source is no longer compatible, repository authorization is
withdrawn, metadata is stale, a signature or identity fails, or any gate
fails, stop and retain evidence. Do not repin, bypass freshness checks,
silently authorize alternate mirrors, reset a checkpoint or proceed with
partial evidence. The retained foundation and an actual continuation are
not qualified by this document.
