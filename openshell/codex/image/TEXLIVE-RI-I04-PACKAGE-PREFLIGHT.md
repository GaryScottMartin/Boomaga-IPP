# TeX Live selected-package metadata preflight

**Qualification:** RI-I04

**Baseline:** TeX Live 2026; reference installer 2026-12-13

**Technical qualification date:** 2026-12-17 (Denali local time; 2026-12-18 UTC)

**Result:** All 332 combined regression assertions passed; authenticated live repository preflight passed. Candidate submitted for acceptance.

## 1. Purpose and scope

RI-I04 closes the gap between authenticating the repository database and
beginning installation of the selected package closure. It builds on the
accepted installer security, repository release and package checksum controls
(RI-I01/RI-I02), and actual installer repository authentication qualification
(RI-I03).

Authentication of a database does not by itself establish that every package
required by a particular installation selection has usable container integrity
metadata. Strict BIPP installation must reject an incomplete or invalid
selection before the installation phase creates persistent destination
directories.

The preflight evaluates the actual installer dependency closure, rather than
a separately maintained list of package names or an approximation of the
installer's selection algorithm. It does not fetch package containers.

## 2. Implementation

The fourth security patch is
`patches/texlive-enforce-package-preflight.patch`. It changes only
`install-tl` and `tlpkg/TeXLive/TLPDB.pm`, relative to the accepted
three-patch reference tree.

### 2.1 Selection and ordering

In strict BIPP installation mode:

1. Require the authenticated repository release on the actual source
   database object.
2. Resolve the final selected package closure using the upstream
   `calc_depends()` implementation.
3. Validate the resulting selection and required container metadata using
   `bipp_preflight_selected_packages()`.
4. Continue with installation only if that validation succeeds.

The gate is placed within `do_installation()`, before persistent installation
directory creation. The later dependency recalculation is suppressed under
strict policy so that the installation consumes the selection that was
validated. Non-strict upstream behavior is retained.

Selection validation rejects an empty or invalid selection, unresolved selected
dependencies (including entries whose selection value is not exactly 1),
missing package objects and the loss of repository authorization or release
qualification. A usable SHA-512 checksum method is required.

### 2.2 Required containers

| Container | Required when |
|---|---|
| Main | Every selected package, including fileless collection records, selected architecture-specific packages and installer supplemental dependencies |
| Source | The repository splits source files, the installation requests them, and the selected package contains source files |
| Documentation | The repository splits documentation, the installation requests it, and the selected package contains documentation files |

The installation and repository source/documentation options must be defined
binary values (0 or 1). Every required container must have:

- A defined SHA-512 checksum consisting of exactly 128 lowercase hexadecimal
  characters.
- A defined, positive decimal container size.

Absent or malformed required metadata is fatal. Unselected packages and
non-required split containers are not subject to this selected-closure gate.
An intentionally omitted architecture expansion is not an unresolved selected
dependency merely because the expansion is unavailable.

The gate validates effective metadata returned by package accessors after
upstream parsing. Some invalid raw metadata is rejected earlier by that
parser, as the qualification demonstrates. This is not a claim of comprehensive
raw database grammar or duplicate-field validation.

### 2.3 No-installation qualification mode

The BIPP-specific installer option `--bipp-preflight-only` invokes the same
selection gate in conjunction with `--no-installation`. It requires strict
BIPP repository policy and a readable profile. It is not an operating mode of
the production bootstrap script.

The historical `--no-installation` path without the new option retains its
repository-only behavior. In the affirmative preflight mode, the installer
reports counts of selected packages and required main, source and documentation
containers and terminates without starting installation.

RI-I02 remains responsible for mandatory checksum verification of actual
package-container bytes. Metadata validation is not a substitute for checking
those bytes.

## 3. Controlled source and candidate identification

The accepted Git baseline for this qualification is:

```text
ff543ddbf8297ce3c6258b81e8bc3cdde9546b53
Qualify integrated TeX Live repository authentication
```

The reference archive is the previously authenticated
`install-tl-20261213/install-tl-unx.tar.gz`, retained under
`Qualification/TeX-Live/2026/` outside Git.

SHA-512:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

The qualification runner checks the reference archive, the committed input
patches, the trust anchor, candidate patch and test harness, and the previously
qualified RI-I03 test harness. It reconstructs the accepted three-patch tree,
verifies its bytes, applies the fourth patch and verifies the final source
bytes before running tests.

Patch order and SHA-256 digests:

```text
ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f  texlive-enforce-installation-security.patch
698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed  texlive-enforce-repository-release.patch
aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252  texlive-enforce-package-checksums.patch
975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec  texlive-enforce-package-preflight.patch
```

Three-patch input SHA-256 digests for the two modified files:

```text
00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f  install-tl
7b1cde8d890e0436d3f0adbd017b0e63ffbcb9f920c1891349be60b40bdf51c0  tlpkg/TeXLive/TLPDB.pm
```

Final four-patch qualification source SHA-256 digests:

```text
6509075f527c92b3b17d66e6e65021af2052b08c79fa5e98f51823f1def06403  install-tl
a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90  tlpkg/TeXLive/TLPDB.pm
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23  tlpkg/TeXLive/TLUtils.pm
```

Trust and test inputs:

```text
2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877  keys/texlive.gpg
da3f6cbe57d4267f051a83b0ce91ec1a9894ef313ee1cc261a52b9e37056ae55  tests/test-texlive-authenticated-repository.py
1ecd27754999a69772c71b8f5e214cfc0b5ec503188cac44bf4f1d844020a8b7  test-texlive-package-preflight.py
dd1c9b299df5113e49500422260ff2734e423113d4e15a815e680c2e86c1f559  qualify-texlive-RI-I04.sh
```

## 4. Technical qualification

### 4.1 Environment and source checks

Qualification was performed on Denali (Arch Linux, x86-64):

| Component | Version |
|---|---|
| Bash | 5.3.20 |
| Git | 2.56.1 |
| curl | 8.24.0 |
| OpenSSL | 4.1.1 |
| GnuPG | 2.4.9 (libgcrypt 1.12.5) |
| Python | 3.14.10 |
| Perl | 5.44.0 |

All controlled source and candidate digest checks passed. The fourth patch
applied cleanly. Perl syntax checks passed for the installer and all four
affected or security-relevant modules; Python syntax validation passed.

### 4.2 Combined regression results

| Regression group | Passed |
|---|---:|
| Verification status policy | 104/104 |
| HTTPS downloader configuration and transport | 20/20 |
| Cryptographic integration | 18/18 |
| Repository release enforcement | 36/36 |
| Package checksum enforcement | 44/44 |
| RI-I03 actual installer repository authentication | 30/30 |
| RI-I04 selected-package metadata preflight | 80/80 |
| **Total** | **332/332** |

The RI-I03 fixture regression was executed against the independently
digest-verified four-patch tree without changing the committed RI-I03 harness.

RI-I04 includes 35 controlled-source installer cases (PF-S), 11 source-object
cases (PF-O) and 34 signed HTTPS installer cases (PF-A). Coverage includes:

- Complete closure, selected binaries and fileless collection records;
  omitted optional architecture expansions and unselected metadata.
- Conditional source and documentation containers, including unsplit
  repository configurations.
- Missing checksums and sizes for selected ordinary, binary, fileless,
  supplemental and late-selected packages.
- Unresolved dependencies; invalid option values; malformed checksum
  representations, including parser rejection and direct accessor checks.
- Empty or disabled selection, unavailable checksum method, lost verification
  and replacement of the authenticated source object.
- Command-line qualification-mode restrictions and continued enforcement of
  the exact repository release.
- Negative actual-installation invocations rejected before persistent
  directory creation (PF-S26 through PF-S28; PF-A26 through PF-A28).
- Positive actual-installation ordering check (PF-S35), stopped by the
  qualification harness at the first attempted persistent directory creation,
  after the preflight gate.
- Preservation of the historical repository-only and non-strict paths.

All controlled private destinations remained absent. TLS fixture server
`BrokenPipeError` messages were observed during expected connection-rejection
tests; the corresponding assertions passed. These are retained in the
qualification evidence rather than removed or treated as successful
connections.

### 4.3 Live repository reconnaissance

An observational run using the accepted three-patch installer established the
actual selected closure with the following profile choices:

- `scheme-full`, `x86_64-linux` only.
- Source and documentation files disabled.
- US Letter default; path and repository adjustment disabled.
- Private temporary destination; no installation.

The authenticated repository was the Princeton CTAN HTTPS mirror:

```text
https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

The reconnaissance observed 5,338 selected packages: 40 collections, 18 ConTeXt
packages, 5,076 Package-category entries and 204 TLCore entries. Of these, 254
were architecture-specific and 41 were fileless. No selected dependencies were
disabled or unresolved. The estimated installed size was 4,798 MiB.

Every selected package required a main container, including the fileless
records. The repository split source and documentation containers, but none
was required by this profile. No required digest or positive-size metadata
was missing or invalid. The only distinct omitted optional architecture
expansion was `texworks.x86_64-linux`.

Reconnaissance identifiers (not a frozen repository manifest):

```text
Database SHA-512:
5aceb0ae605849892ce9243b5ed9650db3d146fb69faae0a2283ed80e8b50f8ca4222179731d8f769cc36646f948035a5582a4e0eab38c40999044b87ed77e0d

Selected container inventory SHA-256:
c98e789cb4e67f4cbe57962f86ca657614ad7c27088bde38d85181bf63e743eb
```

### 4.4 Live four-patch preflight

After completing all 332 regression assertions, the qualification runner
executed the actual four-patch installer against the same live HTTPS mirror
with a private observation profile and strict verification. The repository
release was authenticated as 2026. The actual installer reported:

```text
BIPP package preflight: validated 5338 packages; 5338 main, 0 source, 0 doc containers
Not doing installation due to --no-installation, terminating here.
```

The destination remained absent and Git status was unchanged.

The container counts agree with reconnaissance. The mirror is live; agreement
of counts does not establish equality of database bytes or package revisions.
The preflight was metadata-only, not a download or full-installation test.

## 5. Evidence retention and baseline disposition

Store the technical qualification evidence outside Git under:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I04/
```

The reconnaissance log and its historical runner have already been preserved
and compared byte for byte:

```text
262aff617410cce68e3ef75708189491fa9fb874388498da73b32bbdb0193a8c  bipp-texlive-RI-I04-inspect.G6lQbK9c.log
5768cf3f379dc7af115335111db2392880b1c0988af8afbc0bc194948233834b  inspect-texlive-RI-I04.sh
```

The successful combined qualification log is
`/tmp/bipp-texlive-RI-I04.zXAiIvQW.log`. Preserve it and the exact
`qualify-texlive-RI-I04.sh` runner in that same directory, use read-only
file permissions for new evidence copies, compare the copies with their
originals and record their SHA-256 digests. The combined log digest is to
be obtained from the actual preserved file on Denali, not reconstructed
from a terminal transcript.

Following acceptance, the proposed Git increment consists of exactly:

- `openshell/codex/image/patches/texlive-enforce-package-preflight.patch`
- `openshell/codex/image/tests/test-texlive-package-preflight.py`
- `openshell/codex/image/TEXLIVE-RI-I04-PACKAGE-PREFLIGHT.md`

The historical runners and execution logs remain external evidence. Keep
the accepted first three patches unchanged. Do not stage the untracked
`texlive.profile.in` or modify the qualified prepare-only bootstrap as part
of this increment.

## 6. Qualification boundaries and continuation

The evidence establishes selected-package metadata preflight on the qualified
reference installer and the tested execution paths. It does not qualify:

- Availability of every selected container at a live repository or the
  integrity of package payloads actually downloaded during a complete
  installation.
- A frozen or bit-reproducible TeX Live package repository.
- Production profile rendering, installation destination safety, pre-existing
  installation handling or general host filesystem confinement.
- Integration of the fourth patch and the preflight gate into the production
  bootstrap.
- An unattended installation, post-installation processing, runtime smoke
  tests or the final OpenShell specification-build image.

The next proposed increment is installation profile and destination safeguards,
followed by controlled integration of all accepted patches with the bootstrap
and qualification of unattended installation. Retain the prepare-only boundary
until the safeguards and installation path have been separately qualified.

The TeX Live 2027 release will require separate source compatibility,
trust-anchor review and qualification. Successful 2026 metadata preflight is
not authorization to install a different release.
