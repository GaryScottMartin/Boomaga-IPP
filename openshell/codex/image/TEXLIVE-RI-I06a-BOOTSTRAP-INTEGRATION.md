# TeX Live five-patch bootstrap integration

**Qualification:** RI-I06a

**Baseline:** TeX Live 2026; authenticated reference installer 2026-12-13

**Technical qualification date:** 2026-12-18 UTC (Denali local date 2026-12-17)

**Status:** Denali technical qualification passed; acceptance and Git baseline commit pending.

## 1. Purpose and scope

RI-I06a implements accepted design decisions RI-DD-06, RI-DD-07 and
RI-DD-08 by integrating the five previously qualified TeX Live security
patches into the production authenticated preparation bootstrap,
`openshell/codex/image/install-texlive.sh`.

The input Git baseline is
`66eec43c87d399b32d7adec7d5a18573e110b6ec`, which incorporates the
accepted RI-I01 through RI-I05 controls as well as the authenticated
bootstrap of OSQ-03.4d.1. RI-I06a changes the bootstrap and its test
harness, not the five accepted security patches, signer authorization
manifest, pinned public keyring, profile template, profile renderer or
destination validator.

The supported invocation remains exactly:

```bash
install-texlive.sh --prepare-only 2026 HTTPS_REPOSITORY
```

RI-I06a does not authorize normal installer invocation, repository
database verification, selected-package resolution, package downloads,
production profile rendering, destination creation, privilege elevation
or unattended installation. It is qualification of authenticated
installer preparation and patch/source compatibility, not qualification
of an installed TeX Live system.

## 2. Accepted design decisions implemented

### 2.1 RI-DD-06 — Controlled security patch sequence

Patch names, expected SHA-256 digests and sequence are embedded in the
bootstrap. Before any network activity, each patch is opened without
following its final-component symbolic link and with nonblocking mode
to avoid blocking on a FIFO. The open descriptor must refer to a
regular file. The bootstrap reads no more than one MiB plus one byte,
rejects oversized or digest-mismatched input and exclusively creates
a private verified snapshot.

The five snapshots are applied in this exact order:

| Order | Patch | Qualified control |
| --- | --- | --- |
| 1 | `texlive-enforce-installation-security.patch` | Mandatory authenticated metadata, signer authorization and HTTPS transport |
| 2 | `texlive-enforce-repository-release.patch` | Authenticated exact repository release enforcement |
| 3 | `texlive-enforce-package-checksums.patch` | Mandatory SHA-512 package-container integrity |
| 4 | `texlive-enforce-package-preflight.patch` | Selected-package metadata preflight |
| 5 | `texlive-enforce-installation-gate.patch` | Mandatory profile and destination enforcement before persistent installation |

The private snapshot is rechecked against its expected digest before
`git apply --check` and `git apply`. No patch is optional. No relaxed
patch application, automatic digest regeneration or patch substitute is
permitted. Later mutation of the original checkout patch cannot change
the bytes already copied to the verified private snapshot.

The accepted patch SHA-256 digests are:

```text
ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f  texlive-enforce-installation-security.patch
698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed  texlive-enforce-repository-release.patch
aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252  texlive-enforce-package-checksums.patch
975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec  texlive-enforce-package-preflight.patch
7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd  texlive-enforce-installation-gate.patch
```

### 2.2 RI-DD-07 — Controlled upstream compatibility

The existing authenticated-download policy remains in force: a current
installer archive is obtained over HTTPS, the signed checksum is
verified with the pinned keyring and authorized signer fingerprint pair,
the archive SHA-512 is verified, and the archive is extracted under
the previously qualified bounded-extraction policy.

The complete live archive is not permanently pinned to the December 13
reference archive. Instead, exact compatibility of all five controlled
upstream source files is mandatory. The accepted pristine files are:

```text
ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0  install-tl
70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c  tlpkg/TeXLive/TLCrypto.pm
78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b  tlpkg/TeXLive/TLConfig.pm
e5d6174ef65d0d5416cc1fbfd5e573ee4cb360c10c167bb802a94d1e65c9854e  tlpkg/TeXLive/TLPDB.pm
d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1  tlpkg/TeXLive/TLUtils.pm
```

The bootstrap compares the complete five-file state at seven
checkpoints: pristine, after each of the five patches, and final after
syntax validation. Intermediate hashes are explicit in the bootstrap;
each checkpoint verifies even the controlled files that the current
patch must not modify.

The qualified final digests are:

```text
3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10  install-tl
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90  tlpkg/TeXLive/TLPDB.pm
9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23  tlpkg/TeXLive/TLUtils.pm
```

An authenticated but changed controlled source file is not acceptable
merely because the upstream signature is valid. Any mismatch requires
controlled source review and requalification; the bootstrap fails closed.

Other archive members remain covered by authenticated archive integrity
and the extraction policy, not individually pinned source digests.
RI-I06a does not assert byte-for-byte identity of the entire live
installer with the archived December 13 tree.

### 2.3 RI-DD-08 — Preserve prepare-only execution

The bootstrap supports only the explicit prepare-only mode, the
qualified year 2026 and an HTTPS repository URL. After applying the
patches and validating the intermediate source states, it invokes Perl
only for syntax checks:

```bash
perl -I tlpkg -c install-tl
perl -I tlpkg -c tlpkg/TeXLive/TLCrypto.pm
perl -I tlpkg -c tlpkg/TeXLive/TLConfig.pm
perl -I tlpkg -c tlpkg/TeXLive/TLPDB.pm
perl -I tlpkg -c tlpkg/TeXLive/TLUtils.pm
```

Perl syntax checking can evaluate compile-time code. Consequently,
qualification establishes syntax-only invocation, not a claim that no
Perl code whatsoever executes. Normal installer execution is excluded.

The final source-integrity pass occurs after syntax validation. The
private archive, extracted tree, snapshots and isolated GnuPG state
are removed by the bootstrap cleanup routine; the prepared tree is not
published for subsequent installation.

The completion marker explicitly distinguishes the requested release
from a verified repository release:

```text
PASS: authenticated installer prepared for requested release 2026; five patches verified; repository year not yet verified; no normal installation invocation
```

## 3. Regression qualification

The historical runner reconstructs the input Git baseline in a
private directory, verifies the accepted artifacts and previously
authenticated reference archive, and exercises the unchanged
historical bootstrap/harness before testing the revised candidate.
The historical versions are retained by Git history, not overwritten
in the historical fixture.

The December 13 reference archive is retained outside Git under
`Qualification/TeX-Live/2026/install-tl-20261213/`; its SHA-512 is:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe  install-tl-unx.tar.gz
```

The expanded production regression harness adapts the 67 historical
assertions to the five-patch implementation and adds 53 integration
assertions, using signed HTTPS loopback fixtures and explicitly
identified private fault-injection wrappers.

| Qualification group | Coverage | Passed |
| --- | --- | ---: |
| BI-Q01 | Unchanged historical bootstrap and harness | 67/67 |
| BS-Q03–Q08 | Adapted historical cases on revised candidate | 67/67 |
| BI-Q02 | Exact patch order, final digests, syntax-only calls and bootstrap-only HTTPS requests | 1/1 |
| BI-Q03 | Missing, modified and nonregular controlled patches | 13/13 |
| BI-Q04 | Missing or modified pristine source files | 10/10 |
| BI-Q05 | Patch check/application/mutation faults; snapshot integrity and checkout mutation | 17/17 |
| BI-Q06 | Syntax failures and post-syntax source mutation | 6/6 |
| BI-Q07 | Unsupported invocation rejection and final positive control | 6/6 |
| **Combined regression assertions** | **Historical 67 plus candidate 120** | **187/187** |

The count is a sum of two executions, not 187 unique test scenarios.
All 120 expanded candidate assertions passed. The failure-injection
wrappers delegate the real patch/perl tools except for explicitly
injected failures and are absent from the production bootstrap.

Both suites passed with the expected TAP totals, sequential assertion
numbers and no failed assertions. The regression and live preparation
runs maintained the bootstrap directory and GnuPG agent inventories,
left the Git working tree clean at the input baseline, and did not
create the production installation prefix.

The qualification environment was Denali, Linux x86-64, ordinary user:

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

## 4. BI-Q08 — Authenticated live preparation

Live acquisition used the explicit repository
`https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet`.
The retrieved installer archive was identified as
`install-tl-20261218`.

The signed SHA-512 checksum was verified against the authorized
primary/signing-subkey pair:

```text
C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70
```

GnuPG reported a good signature made on 2026-12-17 at 16:48:50 PST.
The trust warning was expected for the isolated keyring without a
web-of-trust certification. Acceptance depends on the pinned keyring,
successful cryptographic verification and exact authorized fingerprint
pair, not on that trust rating. The SHA-256 digests of the keyring and
the committed signer manifest are:

```text
2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877  keys/texlive.gpg
0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa  keys/texlive-authorized-signers.conf
```

Authenticated live archive SHA-512:

```text
826b19124159118ef2d5fa5e0fac09301a58424c6faae9df5aef2870968a04e602371ecd9a62c5045cd86b9b4a1cf260a92dc22b85b42c0870261598a6a373b1  install-tl-unx.tar.gz
```

The live archive's five pristine controlled files matched the
December 13 baseline. All five accepted patches applied in order,
all seven complete source-integrity checkpoints passed, and all five
Perl syntax checks passed. The success marker specifies that the
repository year remains unverified and normal installation was not
invoked.

The live archive was discarded during ordinary bootstrap cleanup; its
digest and observed compatibility are recorded in the qualification log.
This is evidence of compatibility on the qualification date, not
approval of all future upstream changes.

## 5. Configuration identification and evidence

The candidate bundle is `texlive-RI-I06a-candidate.zip`. Its verified
SHA-256 digest is:

```text
1aebdcd6275fb387a19cb24af4876ff63a1e007d332ed7cafc212a8fe6e758ce  texlive-RI-I06a-candidate.zip
```

The qualified artifact SHA-256 digests are:

```text
299e1f4293421b3c82f2c8201ca65e2bff3ceee0c39499859db06cb4fdc33bd8  install-texlive.sh
f10def74bcd8eb2f2ad03ff2ccdcbfcaa38041afad2299779801e7f61b95a05d  test-texlive-bootstrap.py
b316cc64ebb6b0b8ffcc90a4ae5895b63fed2196f7a196fd351cae003c8267a3  qualify-texlive-RI-I06a.sh
```

Archive extraction directory on Denali:

```text
~/Downloads/texlive-RI-I06a.45YtXgIg/texlive-RI-I06a-candidate
```

Authoritative Denali execution log:

```text
/tmp/bipp-texlive-RI-I06a.MLMjErVO.log
```

Required permanent evidence location, outside Git:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I06/RI-I06a/
```

Preserve the original candidate bundle, its three constituent artifacts,
the digest manifest and the original execution log; verify byte identity
when copying and record SHA-256 digests for the retained evidence. The
log digest must be calculated on Denali from the actual log, not
reconstructed from the terminal transcript.

Final qualification marker:

```text
PASS: RI-I06a combined qualification; 187 regression assertions and authenticated live five-patch preparation; no normal installation invocation
```

## 6. Baseline disposition and limitations

Subject to acceptance, the Git baseline changes exactly:

- `openshell/codex/image/install-texlive.sh`
- `openshell/codex/image/tests/test-texlive-bootstrap.py`
- `openshell/codex/image/TEXLIVE-RI-I06a-BOOTSTRAP-INTEGRATION.md`

The historical qualification runner and log remain outside Git.
The 67-case historical harness and original bootstrap remain
recoverable from the input commit. The five patches and prior
qualified security, profile and destination artifacts are unchanged.

RI-I06a is technically qualified within its preparation-only scope.
RI-I06b, controlled runtime invocation and installation-gate integration;
RI-I06c, end-to-end authenticated preflight; and RI-I06d, unattended
installation in a disposable image-building environment, remain
separate increments. No production installation or OpenShell image
build is authorized by this qualification.
