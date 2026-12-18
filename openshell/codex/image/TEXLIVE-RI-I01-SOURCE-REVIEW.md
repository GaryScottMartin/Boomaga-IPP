# TeX Live repository validation — RI-I01 source review

- **Project:** Boomaga-IPP
- **Baseline:** TeX Live 2026; OSQ-03.4d.1 bootstrap at dd35163629dc31e3dd1112959b0ccc851d315fe1
- **Review date:** 2026-12-17
- **Status:** Denali independent and combined source qualification passed; RI-I01 accepted by the project maintainer on 2026-12-18 (UTC). End-to-end repository and unattended installation qualification remain open.

## 1. Input identification

The supplied source-review archive was checked against its reported SHA-256.

| Input | SHA-256 |
|---|---|
| texlive-RI-I01-source-review.tar.gz | `ada6d2343b5bd7c15aa53b44db41dd41d43e090ae232d688c5172779eed67cc1` |
| install-tl | `ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0` |
| tlpkg/TeXLive/TLPDB.pm | `e5d6174ef65d0d5416cc1fbfd5e573ee4cb360c10c167bb802a94d1e65c9854e` |
| tlpkg/TeXLive/TLPOBJ.pm | `96b97f9032a7d8d7e06efe1e55b5aeb9cf7c7d79f9eb609caac19dcceb14f148` |
| tlpkg/TeXLive/TLUtils.pm | `d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1` |
| tlpkg/TeXLive/TLDownload.pm | `511c390fa1ed4b66ff2420f18e2ae127b244048681fdcc34a9bb8801adcd528b` |
| tlpkg/TeXLive/TLCrypto.pm | `70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c` |
| tlpkg/TeXLive/TLConfig.pm | `78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b` |

The latter two module digests match the previously qualified pristine
security-patch baseline. The release identification file reports 2026;
TLConfig.pm:70 sets ReleaseYear to 2026. The archive supplied for this
review is a subset of the authenticated December 13 installer tree;
it is not itself the complete installer distribution. The earlier
upstream authenticity verification on Denali is the provenance evidence;
this review only independently confirmed the supplied archive digest.

All source locations below refer to the pristine review tree.

## 2. Source-review findings

| ID | Source location | Finding and implication |
|---|---|---|
| RI-SR-01 | install-tl:571–599, 659–685, 762–786, 849–1000 | Explicit verification is supported; the unattended branch loads the source DB, checks the year, initializes configuration, reads the profile, and optionally stops before installation. Do not rely on implicit signature verification. |
| RI-SR-02 | TLPDB.pm:130–160, 257–424 | The constructor calls from_file. It tries compressed metadata, decompresses it, or falls back to the plain file; it verifies the resulting uncompressed file before parsing when verification is selected. The parsed TLPDB object retains verification status. Explicit verification and the qualified strict TLCrypto patch are necessary. |
| RI-SR-03 | TLPDB.pm:1455–1471; install-tl:921–940 | config_release returns the first release dependency in 00texlive.config, or empty. The upstream network-year check compares only the beginning of that value against ReleaseYear. It permits a suffix and does not detect multiple release dependencies. BIPP requires exactly one four-digit year and an exact match. |
| RI-SR-04 | install-tl:2033–2087, 1133–1138, 2415–2479; TLUtils.pm:1940–2044 | load_tlpdb may try a second URL after an unsuccessful initialization. Both paths create a fresh object. Unattended installation passes the same in-memory source TLPDB to install_packages and install_package, with no subsequent remote DB reload in the reviewed path. This supports RI-DD-01 without a separate advance download. Each new source DB must pass the same gate. |
| RI-SR-05 | TLCrypto.pm:247–282, 383–447; TLPDB.pm:389–420, 1324–1349 | Authentication is conditional upstream; status and verified flag are available on the parsed DB. The new guard independently requires both a verified flag and VS_VERIFIED, in addition to the existing qualified cryptographic patch. The installer must receive the isolated key configuration and the authorized-signer manifest from the bootstrap. |
| RI-SR-06 | TLPDB.pm:1842–1988, 2060–2116; TLPOBJ.pm:171–175, 1360–1373; TLUtils.pm:3194–3251, 3272–3364 | Package archive checksums and sizes come from the same TLPDB. The parser rejects malformed checksum fields if present. However, an absent checksum is represented by an empty string, and upstream may fall back to size-only checking or warn and continue without either. A mandatory cryptographic package-checksum gate is required before enabling installation. |
| RI-SR-07 | install-tl:1057–1138; TLUtils.pm:4972–5016 | The first persistent target creation is mkdirhier(TEXDIR), followed by system-variable, shared-local and configuration skeletons. Upstream accepts existing writable destinations. RI-DD-02 requires an absent destination, including dangling links, with a pre-write check of the effective paths. |
| RI-SR-08 | install-tl:762–786, 1133, 2268–2413 | --no-installation is real and exits successfully before do_installation, after repository and profile parsing. It does not run the full package dependency calculation at 1133 and is not full installation qualification. Additional checks are needed for the effective profile, platform, destination and selected package archives. |
| RI-SR-09 | install-tl:286, 390, 420, 812–833, 1215–1243, 2446–2472; TLUtils.pm:2004–2044 | The installer defaults to allowing continuation after some package failures; post-install command failures are not automatically fatal unless strict mode is selected. The future controlled installation must explicitly use --no-continue and --strict, propagate failure, and verify its postconditions. |

### Additional findings

- The source DB can be mutated in memory as package doc/source file lists
  and relocation flags are adjusted (TLPDB.pm:1978–1986, 1996 onward).
  RI-DD-01 means the authenticated source provenance is retained, not that
  every in-memory field is necessarily immutable during installation.
  The release check and package integrity checks must not depend on a
  separately fetched database.
- TLPDB.pm:180–187 overwrites an existing package object with the same name.
  The candidate therefore rejects duplicate 00texlive.config records during
  strict parsing, rather than trusting the surviving record.
- TLUtils.pm:3894–3932 selects only the named downloader if TEXLIVE_DOWNLOADER
  is set. The wrapper must force curl and select --no-persistent-downloads.
  The first installation qualification should also use --no-prefetch
  to reduce the number of execution paths under test; prefetch is an
  optimization, not required correctness. Its cached containers are
  rechecked by unpack (TLUtils.pm:3322–3343).
- install-tl:362–378 checks for a previous installation.profile *before*
  argument parsing. The wrapper should run from its private work directory
  and set TEXLIVE_INSTALL_NO_RESUME=1, not merely pass --no-interaction.
- The declared profile paths are not automatically a guarantee about the
  final paths after upstream configuration processing. Check the effective
  paths after profile parsing and before the no-installation exit or
  persistent writes. The shared TEXMFLOCAL path is an additional write
  destination, distinct from the release-specific TEXDIR.
- The package containers themselves are not individually signed in this
  path. Their integrity must be bound to the authenticated repository
  metadata through the recorded SHA-512 checksums. Do not accept size-only
  verification or an absent checksum retrospectively.
- The authenticated repository tar metadata is a live rolling repository,
  not an immutable snapshot. The release gate is not a freshness or
  exact reproducibility guarantee. The compressed repository database
  is decompressed before verifying the plain database signature; the
  bootstrap's installer archive resource bounds do not cover this step.
- The local installed infrastructure is supplied by the selected upstream
  texlive.infra package, rather than by copying the patched installer
  modules wholesale. Do not treat the installer-only patch as ongoing
  protection for subsequent tlmgr updates. A later image-maintenance and
  qualification policy must address that boundary.

## 3. Accepted source-level implementation

Keep the accepted OSQ-03.4d.1 bootstrap and its existing security patch
unchanged at this increment. The release enforcement patch is an additional
independently reviewable patch, affecting only install-tl and
tlpkg/TeXLive/TLPDB.pm. Apply it after the installation-security patch and
before the accepted RI-I02 package-checksum patch. See
[TEXLIVE-PACKAGE-CHECKSUMS.md](TEXLIVE-PACKAGE-CHECKSUMS.md) for the full
three-patch order and controlled pristine, intermediate and final digests.

When BIPP_TEXLIVE_REQUIRE_VERIFICATION=1, install-tl requires:

- BIPP_TEXLIVE_EXPECTED_YEAR equal to the installer ReleaseYear, in exactly
  four ASCII digits.
- Explicit --verify-downloads, an explicit HTTPS repository, and
  --no-interaction; in-place and interactive repository selection are
  rejected.
- The same release policy is passed to both possible source constructors.

The source constructor requires a network HTTPS repository, the expected
database path and enabled verification. It will not reuse an already
populated source object under the policy. It rejects an unsuccessful
authentication status before parsing, and rejects duplicate configuration
records during parsing. It then requires a single, exact release dependency
in the authenticated DB.

The actual source TLPDB is checked again before repository defaults are
read, before the no-installation/installation branch, and at entry to
do_installation. A fresh replacement must be independently qualified.
The upstream release accessor and its compatibility behavior are not
changed when the BIPP policy is not requested. Informational version
queries remain usable.

This increment deliberately does not implement RI-DD-02 or enable a new
bootstrap command mode. It is not authorization to install TeX Live.
It must be applied alongside the already-qualified security patch before
any real authenticated validator is exercised. Under BIPP mode, prior
standalone installer invocations will now need the explicit year and
noninteractive/verification options.

## 4. Source qualification and acceptance

The patch was applied to a fresh copy of the provided pristine review tree.
Both patched files matched the edited candidate byte-for-byte, both passed
Perl syntax validation, and the focused test harness passed 36/36 tests.

Review-workspace environment: Perl 5.40.1, Python 3.12.16, Git 2.56.1.

| Test group | Cases | Scope |
|---|---:|---|
| RY-01–05 | 12 | Exact year, absent year/config record, malformed and duplicate metadata |
| RY-06 | 5 | Unauthenticated or contradictory status, unavailable status, verification disabled, failure before parsing |
| RY-07–08 | 3 | Invalid expected-year values and installer-year mismatch |
| RY-09 | 5 | Reuse, unqualified replacement, altered release, verification loss and new mismatched DB |
| RY-10 | 4 | Policy-disabled accessor behavior and non-HTTPS media rejection |
| RY-11 | 7 | Actual installer early argument-failure behavior and informational version query |

The DB tests stub transport and the cryptographic verification return
values, while exercising the actual TLPDB parser and policy methods.
They do not repeat the qualified real-GnuPG or TLS tests, prove the
full positive install-tl control flow, or exercise any installation writes.
The CLI rejection tests use --no-installation, the reserved invalid
repository domain, and the actual candidate entry point. RY-12 (full
validation/installation flow and persistent write ordering) remains open.

| Qualified artifact | SHA-256 |
|---|---|
| texlive-enforce-repository-release.patch | `698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed` |
| test-texlive-repository-release.py | `7b8bbdd8b8cc6aa07a098277ed4fb2da9630c58a88fdbe1aa8ff7d5808526ffd` |
| patched install-tl | `00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f` |
| patched tlpkg/TeXLive/TLPDB.pm (RI-I01 intermediate) | `ff3c281b44c5e258d49414f353d35688e06aac5d2769f7b1ace256026b79c286` |

### Denali qualification evidence

The independent qualification completed successfully (36/36 tests), with
the reference archive, both pristine and patched source digests, patch
applicability and Perl syntax verified. The combined RI-I01 run applied the
committed security patch and the release enforcement patch to the complete
authenticated reference installer and passed all four suites.

| Suite | Assertions passed |
|---|---:|
| Cryptographic verification policy | 104/104 |
| HTTPS downloader security | 20/20 |
| Cryptographic integration | 18/18 |
| Repository release enforcement | 36/36 |
| Total | 178/178 |

Evidence retained under the external project qualification directory
`Qualification/TeX-Live/2026/RI-I01/`:

| Log | SHA-256 |
|---|---|
| bipp-texlive-RI-I01.WdqFer9B.log | `5aaf9219025d1c422913bbaa881a8a425196c8f02f377d3ca172cae16f0960fd` |
| bipp-texlive-RI-I01-combined.lw0RCGqX.log | `960b44cb98fbdec4cde8ae94fc628fcea4b91ea1d05aa603166c1989f1dec693` |

The subsequent RI-I02 combined source regression independently confirmed
that the RI-I01 policy remains effective with the package-checksum patch
applied (222/222 assertions across the five suites).

The project maintainer accepted RI-I01 and RI-I02 in the project
conversation on 2026-12-18 (UTC). This acceptance is limited to the
qualified source-level controls. Neither the complete positive
installation flow nor RI-DD-02 has been qualified.

## 5. Qualification sequence

1. **Complete:** Reconstruct and test the release patch on Denali using the
   verified source-review archive. Both before/after digests passed. No
   persistent TeX Live installation or control-tree change was made.
2. **Source qualification complete:** Combined the committed OSQ-03.4d.1
   cryptographic/transport patch and the release patch on the complete
   authenticated reference installer. Verified the module digests and all
   178 regression assertions. End-to-end authenticated repository fixtures
   for matching/mismatching releases through the actual installer remain
   to be qualified.
3. **Source qualification complete:** Added mandatory package-checksum
   enforcement (RI-I02); all 44 focused assertions and 222 combined
   regression assertions passed. Establish the actual selected package
   set and verify required archive metadata before persistent writes
   in a subsequent increment.
4. Complete profile rendering/validation, RI-DD-02 destination safeguards,
   isolated installer invocation, and the new --validate-only mode.
   Require exact effective paths and platform, no unsafe aliases or
   unapproved destination overrides, and no persistent writes in
   validation mode.
5. Prove the same authenticated source database is used in the installation
   process, including a repository replacement test. Only after the
   validation and package integrity gates pass, implement and qualify
   --install in a disposable container. Require --no-continue, --strict,
   explicit verification, constrained transport, and complete postconditions.
   Preserve failed installation evidence; do not delete a persistent
   target to retry. Discard a failed disposable container.
6. Integrate this into the image build after explicit acceptance. Any
   upstream changes to the newly relied-upon source files require
   compatibility assessment and updated digest/qualification records,
   rather than relaxing the previously accepted gates.

Until these steps are complete, the committed bootstrap remains
prepare-only and no unattended installation is qualified.
