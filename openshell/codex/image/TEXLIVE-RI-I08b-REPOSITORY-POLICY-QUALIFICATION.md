# TeX Live RI-I08b — Repository authorization and freshness component qualification

**Qualification:** Supplementary RI-I08b source-component qualification

**Design decisions:** RI-DD-57 and RI-DD-58, within the component and historical
evidence replay scope defined below

**Qualification record date:** 2026-12-20

**Disposition:** The corrected repository-policy revision 2 candidate passed
ordinary-user qualification on Denali: 206 sequential regression assertions,
eight exact full-source inventory checkpoints, independently authenticated
historical source and repository metadata replay, and preserved qualification
evidence. Proposed for project owner acceptance within this limited scope.
Consolidated production integration and actual installation remain pending.

## 1. Context, purpose and boundaries

The original RI-I08b production construction attempt stopped before normal
installation, rejecting changed installer-source content at the complete-source
integrity checkpoint for `tlpkg/installer/ctan-mirrors.pl`. Independent
authentication established that the exact rejected December 20 upstream
archive differed from the previously qualified December 19 source only in
that mirror catalogue file.

RI-DD-53 through RI-DD-56 address controlled frozen installer-source
maintenance and a retained-foundation continuation. RI-DD-57 and RI-DD-58
separate package repository authorization from that frozen source and add
freshness and rollback controls. A previously approved frozen mirror list
must not confer continuing authority to contact its entries. Removal of a
mirror from upstream's catalogue may have security significance; its cause
must not be assumed benign or malicious without evidence.

Read-only reconnaissance obtained and authenticated repository metadata from
the explicitly selected Princeton endpoint without following any redirect.
The project owner accepted the refined repository security parameters after
reviewing that evidence. This supplementary increment implements and
qualifies the policy/state primitives, runtime helper and seventh patch
separately, before consolidating them with the RI-DD-53–55 frozen-source
candidate.

The ordinary-user qualification invokes no Docker, normal installer,
production checkpoint initialization, live repository retrieval or package
download. The earlier retained RI-I08b foundation and stopped installation
are not modified or restarted. The accepted Git baseline remains unchanged.
The production image is not promoted or activated. The previously
distributed frozen-source candidate must not be run or used as a fallback.

## 2. Controlled inputs

| Identity | Value |
| --- | --- |
| Accepted main and origin/main | `0f96617bf398b1d16a62b5c0b467354946a7db66` |
| Original sealed failure, EVIDENCE.sha256 SHA-256 | `a398b70e832b9ed68eebeb2b6e349dce48423d320a3b04c439c89bccb0004099` |
| Independently authenticated upstream capture, EVIDENCE.sha256 SHA-256 | `e6aaed4f4de2465d577af3bd5e870b6f13f4dc6f9ba5d2833531cff909f27351` |
| Repository reconnaissance, EVIDENCE.sha256 SHA-256 | `4a4fd00b794cda6032559d8babd0bb1f711f7766f00772dcedd833e49fc13855` |
| Qualified signing keyring SHA-256 | `2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877` |
| Authorized signer manifest SHA-256 | `0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa` |
| Frozen December 20 archive SHA-256 | `95be48c4f30ec0dc3e522f780c18aa75ce467ae5b49c9ff7cf29b9f83b11e9c4` |
| Frozen December 20 signed checksum SHA-256 | `f8d02eb615b6b8fc4ab4dd9b50facf81d24d85ae92c84ea14b10ebe5d09282a3` |
| Frozen December 20 detached signature SHA-256 | `164eae56b9129fa93b6d26382ae496833983243d1a408847e32472c805221fd8` |

The authenticated frozen archive SHA-512 is:

```text
536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74
```

All six accepted installer patches apply unchanged to the captured source.
The seventh patch is `texlive-enforce-repository-policy.patch`, SHA-256
`e0a0a984dc796aa38459553bdc592394456a3c1187f92310904db4a843dbd32d`.
All eight full-inventory checkpoint manifests, from pristine through patch 7
inclusive, describe 84 files and 13 directories. The ordinary-user runner
checked the exact complete source inventory at each stage and successfully
executed Perl syntax validation. It did not invoke the normal installer.

## 3. RI-DD-57: explicit repository authorization and transport

The separate release-specific authorization object admits only:

```text
https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

An explicitly empty endpoint inventory constitutes withdrawal of authorization.
No default-mirror aliases, automatic mirror selection, alternate endpoint or
repository-path convenience fallback are authorized. Neither the frozen
mirror catalogue nor a signature by itself grants repository authorization.
The canonical URL and allowed resource-path grammar reject alternate
protocols, credentials, explicit ports, queries, fragments, encoded paths,
path traversal and other unapproved paths.

Controlled transfers use an absolute curl executable with argument vectors,
disabled caller configuration, no proxy, HTTPS only, TLS 1.2 minimum,
bounded connect and total time, and no redirect following or automatic
retry/fallback. Each completed transfer requires exactly HTTP 200, the
original authorized URL as the effective URL, zero redirects, and a bounded
regular response. A redirect is rejected even if its target is the same
origin. No unauthorized redirect target is retrieved.

The qualified component's response bounds are 64 KiB for signed checksums
and signatures, 64 MiB for compressed repository databases, 256 MiB for
uncompressed databases, and 1 GiB per package container. The allowed
repository path classes are the exact supported repository metadata objects
and simple package archive `.tar.xz` names. They are not a general-purpose
HTTP transport. These bounds are implementation limits, not a guarantee of
future upstream compatibility; changes require controlled review.

The seventh patch routes the strict installer path through the policy
runtime helper, rejects automatic mirror and alternate downloader paths,
disallows active prefetch and persistent transfers, and prohibits local,
SSH, HTTP, pipe and relative-path transport in that controlled path.
The original previously qualified independent signature and per-package
checksum validations remain required. The actual integrated invocation
and all package transfers are outside this component qualification.

The authorization object must be maintained independently of installer
source. If upstream withdrawal or a security concern is identified,
authorization must be reviewed and affected endpoints withdrawn rather
than automatically reinstated. This implementation does not constitute an
automatic external mirror-revocation intelligence service. It cannot
establish the reason for a catalogue deletion, or guarantee that an
approved mirror is uncompromised or currently the most up to date.

## 4. RI-DD-58: freshness and rollback policy

The accepted policy parameters are:

| Parameter | Value |
| --- | --- |
| Annual release | 2026 |
| Maximum authenticated signature age | 259200 seconds (72 hours), inclusive |
| Maximum future signature tolerance | 300 seconds, inclusive |
| Persistent initial repository revision floor | 81647 |
| Persistent initial authenticated signature epoch | 1797727783 |
| Initial database digest (SHA-512) | See below |

```text
a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c
```

The host observation primitive requires positive host clock synchronization
attestation from `timedatectl show --property=NTPSynchronized --value`.
It holds the checkpoint lock during the observation transaction, obtains
the checksum, signature and compressed database, repeats and compares the
signed checksum and signature, reauthenticates the qualified signer and
bounded database digest, and requires a unique numeric repository
configuration revision for the accepted release.

The state comparison rejects a decrease in repository revision or signature
time and a conflicting digest at the same revision. A higher revision
requires both a later signature and a changed database digest. An unchanged
valid database identity and a later re-signing of the same revision and
digest are allowed subject to all other controls. Expired, stale and
excessively future-dated signatures are rejected. Invalid or absent state is
not implicitly initialized or repaired.

The checkpoint store is designed for an explicitly provisioned owner-only
mode-0700 directory, with trusted non-writable ancestry (root or trusted
account ownership; no group/other write permission), and owner-only
mode-0600 regular single-link checkpoint and lock files. File-descriptor
traversal rejects symlinks. Locking serializes observations. State changes
use same-directory atomic publication and synchronization of file and
directory metadata. Initial publication must not replace an existing state.
Once a new floor is durably accepted, a subsequent failed installation
must not lower it. Production state recovery and exceptional rollback
are separately controlled activities, not ordinary installer behavior.

The immutable per-run observation binds the exact authorized endpoint,
release, revision, signature timestamp/expiration, database SHA-512 and
signed checksum/signature SHA-256 identities. Runtime metadata that differs
from the host-approved observation is rejected even if separately signed
and otherwise valid. The helper checks freshness on entry including
downloads and installation-gate recheck; the seventh patch checks the
actual already-authenticated database digest and parsed revision.
The runtime must receive exactly provisioned private root-owned snapshots
of the authorization and run observation, with the existing authentication
checks retained. These provisioning and invocation arrangements remain
to be integrated and exercised end to end.

Persistent state assumes the trustworthiness of the authorized host
account, filesystem and administrators, including Docker administrators.
An ordinary file cannot protect against deliberate rollback of the host
filesystem by a privileged administrator. A bounded signed age and
monotonic local floor do not prove globally latest metadata or absence of
malicious upstream content.

## 5. Initial qualification failure and correction

The original component candidate passed actual frozen source authentication,
all eight complete source integrity checkpoints, Perl syntax validation and
the 32 metadata controls. It reached policy assertion 85, explicit initial
checkpoint creation, then correctly rejected untrusted directory ancestry.

Read-only Denali reconnaissance established:

| Directory | Observed mode before correction |
| --- | --- |
| / | 0555 |
| /home | 0755 |
| /home/gary | 2777 |
| /home/gary/Downloads | 0700 |
| /home/gary/Projects | 0755 |
| Signing-key directory | 0755 |
| RI-I08 qualification evidence directory | 0700 |
| /tmp | 1777 |

The offending component was the group- and other-writable home directory,
not the project or signing-key directory itself. The security validator
correctly failed closed; it was not weakened. Assertions 83 and 84 in the
original regression could have counted the unintended ancestry rejection
instead of the intended missing-state and wrong-initial-identity failures.
The original incomplete qualification is therefore not accepted or
retrospectively treated as successful.

The project owner removed only group and other write permission from HOME
using `chmod go-w -- "$HOME"`. The corrected Denali qualification confirmed
mode 2755, retained ownership Gary:Gary and trusted ancestry. No recursive
permission modification or production privilege change was requested.

Revision 2 preserves the original directory acceptance predicate while
improving rejection diagnostics to identify the offending component, UID
and mode. It performs a positive trusted-ancestry check before negative
state test cases. All 106 exception-based negative policy fixtures now
require the intended exact ValueError reason, or the exact expected
exception type, errno and affected filename (or specific JSON parse
condition). Six additional cases cover trusted ancestry, group-writable
ancestry, other-writable ancestry, a mode-2700 private state leaf, fresh
private fixture normalization beneath a set-group-ID parent, and symlink
ancestry rejection.

Fresh test and historical replay fixture directories alone are explicitly
normalized to mode 0700 to remove any inherited set-group-ID bit.
The production private state leaf must still be exactly mode 0700.
The runner checks the corrected home mode and trusted ancestry of
signing and diagnostic records before proceeding, then revalidates the
home mode after the regression and historical replay. It verifies the
original candidate archive and both preserved diagnostic logs.
The security policy parameters and seven patches are unchanged.

## 6. Qualification record

| Qualification group | Assertions passed |
| --- | ---: |
| Inherited repository metadata parsing and transfer controls | 32/32 |
| Policy, state durability, host transaction, runtime, HTTPS and patch controls | 174/174 |
| **Total** | **206/206** |
| Original assertion labels and respective group order retained | 200 |
| Exact negative policy exception reasons verified | 106 |
| Additional ancestry regression assertions | 6 |
| Complete source integrity checkpoints | 8/8 |

The component fixture suite exercises actual local checkpoint state I/O,
serialization, fail-closed validation, no-replace initial creation, atomic
advancement, rollback refusal and state preservation. Host observation
transaction tests substitute controlled authentication, transport and clock
at explicit fixture seams. The real HTTPS fixture uses a loopback server,
test-only CA and connection routing with certificate verification:
HTTP 200 succeeds; 302, 304 and 404 fail without redirect-target retrieval
or replacement of earlier accepted bytes. Perl function-level fixtures
exercise the seventh patch's strict dispatch and prohibited paths without
normal installer execution.

The actual historical replay independently uses the accepted project
GnuPG signing material and captured database instead of a simulated signer.
Denali authenticated both the frozen installer archive and the previously
captured repository checksum/signature/database. The verified repository
observation is:

| Field | Value |
| --- | --- |
| Release | 2026 |
| Revision | 81647 |
| Signature creation epoch | 1797727783 (2026-12-20 00:49:43 UTC) |
| Signature expiration epoch | 0 (no explicit signature expiration recorded) |
| Recorded observation epoch | 1797770920 (2026-12-20 12:48:40 UTC) |
| Age at recorded observation | 43137 seconds |
| Signed checksum SHA-256 | `71b7dc7f9ac3b95ba395e5d4e5108fe4c982fdde0713b9e87049f50402eee913` |
| Detached repository signature SHA-256 | `9729176919cd04f5c07dc51c5ec1752d8a760421f80e61fd154e058c46076c9e` |
| Database SHA-512 | Accepted initial identity in Section 4 |

The age at the recorded observation is 11 hours, 58 minutes and 57 seconds,
within the accepted 72-hour window. The replay exercises the accepted
initial floor, a private temporary state checkpoint and runtime-record
validation without altering production state. This is exact historical
replay at the recorded time, not a new live freshness attestation and not
proof that the same snapshot is still available.

The successful qualification and preservation markers were:

```text
PASS: RI-DD-57--58 repository policy component qualification r2; 206 regression assertions; exact seven-patch source replay; actual authenticated historical metadata replay; no Docker, production checkpoint or installer invocation

PASS: RI-DD-57--58 corrected repository policy qualification evidence preserved
```

## 7. Evidence and artifact identities

The qualification records remain outside Git under:

```text
$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I08/RI-I08b
```

The original sealed source and reconnaissance records are in their original
diagnostic subdirectories. The initial failure and ancestry diagnostics
are preserved at `diagnostics/repository-policy-component/`.
The original and corrected component archives, revision 2 candidate files,
all eight checkpoint manifests and successful qualification log are
preserved at `repository-policy-component/`. The owner supplied the
qualification and preservation terminal records; both archives, their
manifests and all candidate bytes were verified on Denali. The local
candidate archive and manifest are independently available for source
identity comparison. The log digests below are those recorded by the
Denali preservation procedure, not newly computed from the pasted text.

| Evidence file | SHA-256 |
| --- | --- |
| texlive-RI-I08b-repository-reconnaissance.zip | `7836444d1589b732e0b86b8148ac938bfbf26da8b046c260570367cbb202ac91` |
| texlive-repository-policy-review.qVcMcEM8.zip | `2be836cff5f0ef4593a8ca84f572a1e1f483ae7ff5cd07845c4eba4aa3fd6316` |
| Original component archive | `ff938b76a3df6b14a2e2512178ba1f613e4bb45264e6d41701efbcceea9fc08b` |
| bipp-texlive-RI-I08b-repository-policy.HaSKkS0j.log | `e209624aa72e1fa863cf2aa44d42e2e4574c32a5656779188dcc0b4b725284ef` |
| bipp-texlive-RI-I08b-directory-ancestry.zUFo35M5.log | `e73df537b7b27ee4d849e33088703f09d98c1cd94b5690c87ef5f99681f36a4a` |
| texlive-RI-I08b-repository-policy-r2.zip | `aa7fc0696f68b12a31d15acbae5666bd32d61147e0441995d50b1daaa7e1be77` |
| Revision 2 SHA256SUMS | `fff24beaaedc12cfd755084eb8531d0348c4d6ef77d73218eddef3458d6aeb39` |
| bipp-texlive-RI-I08b-repository-policy.M5D0FEWp.log | `72b608f2859b6944b081f76c88befb124aa7c8ea1d2bf2836fe67ea05aeb9cfe` |

Principal exact qualified component bytes:

| Artifact | SHA-256 |
| --- | --- |
| repository-authorization.json | `cb865bdc8b0ef969c742bb533708133773c0625d17116e50a5cacd8f9fcdc0db` |
| repository-policy.py | `58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b` |
| repository-runtime.py | `47d2692b285fd3479567590f950004593312219f36e82b7ca6253c1ea330cc22` |
| inspect-repository-metadata.py | `9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393` |
| texlive-enforce-repository-policy.patch | `e0a0a984dc796aa38459553bdc592394456a3c1187f92310904db4a843dbd32d` |
| test-inspect-repository-metadata.py | `31a74fb04d21388ca346df977632bea7eb6e91e06e8b81ebbd9c661262a8c7e8` |
| test-repository-policy.py | `7ff7915a2ebb444bf39b56b7c5d8c05c0e586972250ebd782489cdf800bb2f16` |
| verify-source-inventory.py | `9add893b940323aeea29a5415b8c586e91d45c528bf00764691acda20a173dd2` |
| qualify-texlive-RI-I08b-repository-policy.sh | `d62d3c94f4d7a6b718ea63078b5955189e4912ea6bd011e9d3065f49c6a96790` |

The manifest additionally binds the eight inventory checkpoint files,
revision 2 corrective diffs, README and local validation log. The original
incomplete result and ancestry diagnostic are retained as historical
evidence; the corrected result supplements rather than replaces them.

## 8. Acceptance and remaining integration obligations

On explicit project-owner acceptance, RI-DD-57–58 component implementation
and component qualification may be recorded complete within their defined
scope. This document is not the qualified integrated production baseline.
Do not stage component files independently or change the approved-image
lock.

The next work is a consolidated candidate combining RI-DD-53–55 frozen
installer-source maintenance with the qualified repository policy:
controlled exact provisioning of all seven patches and eight inventories,
immutable runtime snapshots and pinned helper identities, a durable
host checkpoint initialization/recovery protocol, host observation
transaction, exact installer gate and independent production
transcript/installed-tree verifier reconciliation. The existing frozen
source suite, component controls and integrated signed HTTPS runtime
qualification must pass with the consolidated exact bytes. The prior
1006-assertion frozen-source plan was not completed on Denali and is not
claimed as qualified here.

If a freshly signed installer archive changes or the approved frozen
installer becomes incompatible with the authenticated repository, the
controller must stop. Do not automatically repin, alter a checksum, ignore
a source difference, select an unapproved endpoint or bypass freshness.
A new source capture, independent authentication and exact differential
review, controlled patch and inventory maintenance, regression and
end-to-end repository gate qualification, new artifact identities, and
explicit project-owner acceptance are required before subsequent
production deployment. Endpoint withdrawal or a legitimate checkpoint
recovery likewise requires separately controlled review and authorization.

RI-DD-56 retained-foundation continuation, actual RI-I08b authenticated
unattended installation and independent offline production verification,
OpenShell acceptance and production activation remain pending.
No cleanup, mutation, restart or promotion of retained Docker resources
is authorized by this document.
