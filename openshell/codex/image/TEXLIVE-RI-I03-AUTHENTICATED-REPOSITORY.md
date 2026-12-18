# TeX Live integrated repository authentication

**Qualification increment:** RI-I03

**Source reference:** TeX Live installer 2026-12-13

**Technical qualification date:** 2026-12-18 (UTC)

**Status:** Denali technical qualification passed (30/30 cases); accepted by the project maintainer on 2026-12-18 (UTC). Git baseline commit pending.

## 1. Purpose and scope

RI-I03 exercises the combined TeX Live security controls through the
actual installer executable. It extends the accepted RI-I01 repository
release enforcement and RI-I02 package-checksum source qualification
(222 assertions) by using real repository transport, TLS, signatures,
SHA-512 database digests, and the actual installer database loader.

The pre-increment Git baseline is
`29cab1da949de106c58314275c1cbaa891b2eaad`.
The secure installer bootstrap remains prepare-only and is not modified.

The qualification is deliberately limited to repository authentication
and the pre-installation path of the installer. It is not qualification
of unattended installation or of the complete package download and
extraction process.

## 2. Controlled reconstruction

The reference archive retained on Denali is
`Qualification/TeX-Live/2026/install-tl-20261213/install-tl-unx.tar.gz`
under the Boomaga-IPP project directory. Its previously authenticated,
controlled SHA-512 was reverified:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

The following committed patches were checked and applied in order:

| Patch | SHA-256 |
|---|---|
| texlive-enforce-installation-security.patch | `ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f` |
| texlive-enforce-repository-release.patch | `698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed` |
| texlive-enforce-package-checksums.patch | `aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252` |

The pristine and final source digests agreed with the accepted RI-I02
baseline documented in
[TEXLIVE-PACKAGE-CHECKSUMS.md](TEXLIVE-PACKAGE-CHECKSUMS.md).
The reconstructed files had these final SHA-256 identities:

| File | Final SHA-256 |
|---|---|
| install-tl | `00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f` |
| tlpkg/TeXLive/TLPDB.pm | `7b1cde8d890e0436d3f0adbd017b0e63ffbcb9f920c1891349be60b40bdf51c0` |
| tlpkg/TeXLive/TLCrypto.pm | `0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd` |
| tlpkg/TeXLive/TLConfig.pm | `ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e` |
| tlpkg/TeXLive/TLUtils.pm | `9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23` |

All three patches applied cleanly and all five reconstructed sources
passed Perl syntax checks. The candidate Python harness and shell runner
also passed syntax validation.

## 3. Test method and acceptance conditions

The reusable test harness operates against the exact patched reference
tree and verifies each of the five final source identities independently.
It creates a temporary loopback HTTPS server, a test CA and server
certificate, test GnuPG primary keys and signing subkeys, and real signed
SHA-512 checksums over miniature TLPDB fixtures. The installer receives
public verification keys only; signing private keys remain in the fixture
signing home. The manifest specifies authorized primary/signing fingerprint
pairs. The harness uses isolated homes, explicit curl configuration controls,
a private profile and temporary directories. No production repository or
production trust anchor is used for the synthetic HTTPS exchanges.

Each actual `install-tl` invocation enables the strict verification
policy and uses `--no-installation`. A positive case requires exit zero,
the authenticated-release and verified status diagnostics, identification
of the expected private destination, and explicit no-installation
termination. A negative case requires exit one, the designated rejection
diagnostic, the expected verification status where applicable, and no
successful repository acceptance or installation-destination announcement.
Every case checks that the private installation destination remains absent
and the observed HTTPS requests match its allowed and expected inventory.
TLS and early CLI rejections must not reach the HTTP handler.

The harness cleans up its temporary fixture state and isolated GnuPG agents.
The historical runner reconstructs the archived installer, checks controlled
digests, invokes the harness and compares Git status before and after.
It removes its temporary installer tree at exit. It requires the exact
pre-increment commit and the expected original installer archive.

## 4. Disposition of the initial AR-03 discrepancy

The initial candidate passed AR-01 and AR-02 but expected a successful
fallback when its compressed endpoint supplied unrecognized bytes.
The upstream XZ arguments are `-dcf`. In the reference configuration
those arguments permit copying unrecognized bytes through unchanged with
exit zero. Consequently the installer did not request the plain database
but instead compared the received data with the authenticated SHA-512
checksum and terminated with verification status 1, digest disagreement.

This was an incorrect test expectation, not acceptance of unauthenticated
data. The candidate was revised to distinguish:

- AR-03: a recognized XZ stream with a truncated trailer must produce a
  decompression error and permit authentication of the plain database.
- AR-30: unrecognized compressed-endpoint bytes must be rejected by the
  signed-checksum comparison, without a plain fallback after that
  cryptographic failure.

The revised Denali execution passed both cases. No production patch was
changed and the fail-closed policy was not relaxed. The original run
remains part of the historical qualification evidence.

## 5. Denali qualification results

The revised run verified its inputs, qualified the complete patched
installer and passed all 30 integration cases:

| Cases | Objective | Result |
|---|---|---|
| AR-01–03 | Exact-year authenticated database; plain fallback after absence or truncated XZ | 3/3 |
| AR-04–11 | Earlier/later releases; absent, malformed, duplicate or conflicting release/config records | 8/8 |
| AR-12–17 | Modified database/checksum, missing checksum/signature, mismatched signature, unknown key | 6/6 |
| AR-18–23 | Known unauthorized signer, wrong fingerprint, missing/empty/malformed manifest, multiple authorized pairs | 6/6 |
| AR-24–25 | Authentication before parsing; modified plain fallback | 2/2 |
| AR-26–27 | Untrusted certificate despite insecure curlrc; hostname mismatch | 2/2 |
| AR-28–29 | Disabled signature verification; incompatible expected year | 2/2 |
| AR-30 | Unrecognized compressed-endpoint bytes rejected by checksum | 1/1 |
| Total | Integrated repository authentication | 30/30 |

The execution reported that private installation destinations remained
absent, Git status was unchanged and RI-I03 qualification passed. The
only reported untracked repository file was the existing
`openshell/codex/image/texlive.profile.in`.

Recorded environment: GNU bash 5.3.20; Git 2.56.1; curl 8.24.0 with
OpenSSL 4.1.1; GnuPG 2.4.9 with libgcrypt 1.12.5; Python 3.14.10;
Perl 5.44.0. These identities describe the observed Denali qualification
environment rather than new version pins.

## 6. Evidence and controlled artifacts

Both original logs have been preserved outside Git in
`Qualification/TeX-Live/2026/RI-I03/`. The maintainer verified the
archived copies byte-for-byte against the Denali originals and reported
the following SHA-256 values computed on Denali:

| Evidence | SHA-256 |
|---|---|
| bipp-texlive-RI-I03.eP5is8Ak.log (initial run; AR-03 expectation mismatch) | `0ff71f5efb85c6e91fb43840cf7f058d46a92714f7197d137ea95af0c4582565` |
| bipp-texlive-RI-I03.bY9b3qjP.log (successful revised run; 30/30 cases) | `9649bd95feed55deda6cfd2cdcefc8d16975ba2ee6c791def18fb6f7fae9b988` |

The project maintainer accepted RI-I03 and this qualification record on
2026-12-18 (UTC), limited to the scope specified in Section 7.

| Artifact | Qualified SHA-256 |
|---|---|
| test-texlive-authenticated-repository.py | `da3f6cbe57d4267f051a83b0ce91ec1a9894ef313ee1cc261a52b9e37056ae55` |
| qualify-texlive-RI-I03.sh | `c227308b2e7d878d41bad5be9aeabea98ca97ea39ebfd05ad7c2348f9a921942` |

The exact qualification runner has been preserved alongside the external
evidence and verified against its qualified digest. It is specific to
Denali and the pre-increment baseline. Track the accepted reusable
Python regression harness in
`openshell/codex/image/tests/` and this qualification record in
`openshell/codex/image/`. Do not commit the raw evidence logs or the
historical Denali runner. Do not stage the existing untracked profile
or modify the prepare-only bootstrap as part of this increment.

## 7. Limits and recommended next increment

RI-I03 demonstrates that the actual installer authenticates the synthetic
HTTPS repository, requires an exact authenticated release, and rejects
the observed negative controls before progressing past repository
acceptance. It does not establish live CTAN freshness or qualification
of a production repository's complete selected package set. The
no-installation path does not exercise a source-object replacement
during actual installation, the final persistent-write gate, package
dispatch, package extraction, or post-installation behavior. The
destination absence checks are observations of the fixture paths,
not a proof of operating-system-level write confinement.

The next recommended implementation increment is selected-package
metadata preflight: resolve the actual selected package closure, check
the required SHA-512 identities for every downloadable container, and
reject incomplete or malformed metadata before persistent installation
writes. The empty/dangling-symlink destination refusal, profile checks,
integrated bootstrap validate-only mode and disposable-container
installation qualification remain separate work. Preserve the existing
prepare-only bootstrap and strict integrity policy throughout.
