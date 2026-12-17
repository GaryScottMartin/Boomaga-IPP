# TeX Live Installer Security Controls

## 1. Purpose and scope

This directory contains the Git-controlled patch used to enforce the Boomaga-IPP (BIPP) security policy during construction of the OpenShell/Codex specification development environment.

`texlive-enforce-installation-security.patch` modifies the authenticated upstream installer before execution. It is not a replacement for upstream cryptographic verification, nor is it a general-purpose patch for every TeX Live release.

Status: security-control qualification completed on Denali in December 2026; production installer integration and full image qualification remain outstanding.

## 2. Rationale

The upstream installer distinguishes several verification outcomes and can continue under circumstances that BIPP policy does not permit. Command-line strictness options alone do not establish mandatory authenticated repository metadata. In addition, cryptographic validity alone does not establish that a particular signing subkey is authorized by BIPP.

The patch adds narrowly scoped enforcement to the existing verification path, before repository metadata is accepted, rather than relying on inspection of installation logs after the fact. It also hardens curl transport arguments. The upstream verification algorithms remain in use.

## 3. Controlled implementation

| Module | Control |
|---|---|
| `tlpkg/TeXLive/TLCrypto.pm` | Mandatory successful repository verification and explicit signer authorization |
| `tlpkg/TeXLive/TLConfig.pm` | HTTPS-only curl transport for individual and batch downloads |

### 3.1 Mandatory verification

When `BIPP_TEXLIVE_REQUIRE_VERIFICATION=1`, `verify_checksum_and_check_return` terminates through `tldie` for any result other than `VS_VERIFIED`, before the ordinary upstream result-handling branches. This includes main and supplementary repository paths and local-copy modes exercised by the regression tests.

Missing signatures, unavailable GnuPG, unknown keys, checksum failures and other nonverified results are not acceptable substitutes for authenticated metadata. Without the strict environment setting, the added verification enforcement is inactive; the production launcher must therefore set it explicitly.

### 3.2 Signer authorization

In strict mode the signature verification path rejects expired signatures (`EXPSIG` or `SIGEXPIRED`) and requires a nonempty, syntactically valid authorization manifest at `BIPP_TEXLIVE_AUTHORIZED_SIGNERS`.

Every reported `VALIDSIG` record must contain the expected field structure and an authorized pair of primary and actual signing fingerprints. Missing `VALIDSIG` records, unavailable or malformed manifests, and unauthorized pairs cause rejection. An authorized primary key does not implicitly authorize all of its signing subkeys.

See [trust-anchor documentation](../keys/README.md) for the controlled key, manifest syntax, provenance and rotation policy.

### 3.3 Transport

The curl argument arrays in `%FallbackDownloaderArgs` and `%BatchDownloaderArgs` begin with:

```text
--disable --proto =https --proto-redir =https --show-error
```

`--disable` must remain first to suppress automatic curl configuration. HTTPS restrictions apply to initial URLs and redirects; certificate and hostname verification remain enabled. These changes are unconditional for the patched curl arrays.

The patch does not harden wget or other downloader implementations. The launcher must select curl explicitly and remove environment overrides that could select a different downloader or arguments. The bootstrap download, which occurs before the patch can be applied, must independently enforce the same transport policy.

## 4. Qualified upstream baseline

| Attribute | Value |
|---|---|
| TeX Live release | 2026 |
| Installer tree | `install-tl-20261213` |
| Installer revision | 80605 |
| Archive | `install-tl-unx.tar.gz` |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |

Authenticated archive SHA-512:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

Pristine module SHA-256 checksums:

```text
70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c  tlpkg/TeXLive/TLCrypto.pm
78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b  tlpkg/TeXLive/TLConfig.pm
```

Qualified patched module SHA-256 checksums:

```text
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
```

These values identify the tested baseline, not a permanent checksum for the moving upstream repository. Authentication of a newer installer does not establish patch compatibility.

## 5. Candidate preparation and regression procedure

Authenticate the installer archive before extraction or execution, following the key policy. Use a fresh private working directory and preserve the pristine tree. The following procedure assumes an already authenticated, extracted copy of the reference installer, with `INSTALLER_DIRECTORY` set to its absolute path and the current directory at the BIPP repository root. Do not apply the patch twice.

```bash
(
    set -euo pipefail
    image_dir="$PWD/openshell/codex/image"
    : "${INSTALLER_DIRECTORY:?Set the authenticated installer directory}"
    cd "$INSTALLER_DIRECTORY"
    sha256sum --check <<'SUMS'
70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c  tlpkg/TeXLive/TLCrypto.pm
78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b  tlpkg/TeXLive/TLConfig.pm
SUMS
    git apply --check "$image_dir/patches/texlive-enforce-installation-security.patch"
    git apply "$image_dir/patches/texlive-enforce-installation-security.patch"
    perl -I tlpkg -c tlpkg/TeXLive/TLCrypto.pm
    perl -I tlpkg -c tlpkg/TeXLive/TLConfig.pm
    sha256sum --check <<'SUMS'
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
SUMS
    perl "$image_dir/tests/test-texlive-verification.pl" "$PWD"
    python3 "$image_dir/tests/test-texlive-downloader.py" "$PWD"
    python3 "$image_dir/tests/test-texlive-crypto-integration.py" "$PWD"
)
```

This is a reference-baseline qualification procedure, not the production installer. A failure must stop the procedure; do not force patch application or relax verification. The tests require Perl, Python, curl, OpenSSL and GnuPG, and the downloader tests require local loopback networking.

## 6. Qualification record

Reference host: Denali (Arch Linux). Recorded tools: Perl 5.44.0, Python 3.14.10, curl 8.24.0 with OpenSSL 4.1.1, GnuPG 2.4.9 with libgcrypt 1.12.5.

| Activity | Result |
|---|---|
| Pristine module checksums | PASS |
| Patch applicability and application | PASS |
| Perl syntax checks | PASS |
| Verification status regression | 104/104 |
| Downloader regression | 20/20 |
| Cryptographic integration | 18/18 |
| Total automated assertions | 142/142 |
| RI-01 real repository initialization | PASS |

The verification harness exercises 11 verification statuses across four main/local-copy combinations in strict mode and eight compatibility cases, checking exit behavior and diagnostics. The downloader harness checks six configuration assertions and fourteen behavioral assertions using local TLS fixtures for both download paths. The cryptographic harness exercises actual GnuPG signatures, checksums, expiration, revocation and signer authorization with isolated temporary keys.

### Security acceptance criteria

| ID | Criterion | Result |
|---|---|---|
| TLI-SEC-01 | Valid signature and checksum accepted | PASS |
| TLI-SEC-02 | Modified checksum rejected | PASS |
| TLI-SEC-03 | Missing signature rejected | PASS |
| TLI-SEC-04 | Unapproved signer rejected | PASS |
| TLI-SEC-05 | Expired key rejected | PASS |
| TLI-SEC-06 | Known revoked key rejected | PASS |
| TLI-SEC-07 | GnuPG unavailable rejected | PASS |
| TLI-SEC-08 | Invalid TLS rejected | PASS |
| TLI-SEC-09 | Inapplicable patch stops installation | PARTIAL — production failure propagation pending |
| TLI-SEC-10 | HTTPS-to-HTTP redirect rejected | PASS |
| TLI-SEC-11 | Direct HTTP rejected | PASS |
| TLI-SEC-12 | Implicit curl configuration disabled | PASS |
| TLI-SEC-13 | Exact signer pair enforced | PASS |
| TLI-SEC-14 | Known but unauthorized key rejected | PASS |
| TLI-SEC-15 | Unauthorized sibling subkey rejected | PASS |
| TLI-SEC-16 | Missing manifest rejected | PASS |
| TLI-SEC-17 | Empty manifest rejected | PASS |
| TLI-SEC-18 | Malformed manifest rejected | PASS |
| TLI-SEC-19 | Multiple authorized pairs supported | PASS |
| TLI-SEC-20 | Expired signature rejected | PASS |

Results apply to the tested control scope, not to a complete installation. Two local TLS server BrokenPipeError diagnostics occurred during downloader testing without failed assertions.

### RI-01 — Real repository authentication

On December 15, 2026 UTC, the candidate installer initialized against the Princeton CTAN mirror using an isolated HOME and GnuPG home, the controlled key and signer manifest, explicit curl selection, and a temporary expanded TeX Live 2026 profile.

The invocation used `-verify-downloads -warn-checksums -no-continue -strict -no-installation -v`. The three repository metadata downloads used the hardened curl arguments. GnuPG reported the expected valid authorized signer pair; undefined ownertrust was expected because no personal trust assignment was made. The repository checksum matched, the installer identified TeX Live 2026 as verified, and initialization terminated successfully without installing packages.

Repository metadata SHA-512 recorded during RI-01:

```text
a9b6ea6bdf7e7fd16ace9df41e34464a9c8cb072fce62ef98dc708bcd15fb1beedc727ed7bcbc1d4617b92c6df61bf7bbd0d6339d124b68f7ee4a4657c41f008
```

Historical evidence locations on Denali (temporary, not permanent repository artifacts):

```text
/tmp/bipp-texlive-installer.QpCcKuna/signer-verification-regression.log
/tmp/bipp-texlive-installer.QpCcKuna/signer-downloader-regression.log
/tmp/bipp-texlive-installer.QpCcKuna/final-crypto-integration.log
/tmp/bipp-texlive-installer.QpCcKuna/RI-01.mP9J0yQT/qualification.log
```

## 7. Production integration obligations

The production installer shall authenticate bootstrap downloads before execution, enforce the same exact signer-pair policy during bootstrap, use isolated GnuPG state without automatic key retrieval/import, and validate the expected release year before package installation. It shall set `BIPP_TEXLIVE_REQUIRE_VERIFICATION=1`, an absolute `BIPP_TEXLIVE_AUTHORIZED_SIGNERS` path, `TEXLIVE_DOWNLOADER=curl`, and explicit `TL_GNUPG` and `TL_GNUPGHOME` values. Inherited `TEXLIVE_DOWNLOAD_PROGRAM`, `TEXLIVE_DOWNLOAD_ARGS` and `TL_GNUPGARGS` shall not override the controlled policy.

Outstanding qualification includes:

- Fail-closed bootstrap signer authorization and expiry/revocation handling in the production script.
- Patch compatibility checks and failure propagation through the production script and image build.
- Individual package integrity enforcement, including negative tests.
- Full unattended installation, cleanup, inventory and unprivileged runtime verification.
- Qualification in the OpenShell image rather than only on Denali.
- Repository freshness/rollback policy and reproducibility of package selection from a moving repository.

A valid signature authenticates content; it does not establish freshness or a reproducible package snapshot. No claim of complete supply-chain security is made by this baseline.

## 8. Maintenance and configuration control

Review the patch at each annual TeX Live qualification and whenever upstream installer code, verification behavior, downloader behavior or signing policy changes. For a new installer revision, authenticate the archive, review upstream changes and patch applicability, record new reference checksums, rerun all regression tests and RI-01, and qualify the production integration as applicable. Do not silently accept changed security-relevant modules solely because a patch applies cleanly.

Retire a local control only after demonstrating that upstream behavior satisfies the same acceptance criteria. Preserve upstream license and copyright notices. Commit the patch, tests, documentation and related authorization policy together when changing the security baseline. Key maintenance is governed by [keys/README.md](../keys/README.md).
