# TeX Live package-checksum enforcement

**Qualification increment:** RI-I02

**Source reference:** TeX Live installer 2026-12-13

**Status:** Denali combined source qualification passed (222/222 assertions); accepted by the project maintainer on 2026-12-18 (UTC). Unattended installation qualification remains open.

## 1. Rationale and accepted baseline

RI-I01 combined source qualification on Denali demonstrated 104 verification
policy assertions, 20 downloader assertions, 18 real cryptographic integration
assertions and 36 release-policy assertions (178 total). The combined
log has been preserved separately from RI-I02; see
[TEXLIVE-RI-I01-SOURCE-REVIEW.md](TEXLIVE-RI-I01-SOURCE-REVIEW.md)
for both RI-I01 qualification evidence digests.

Repository authentication establishes the integrity of the TLPDB, which
contains SHA-512 digests of package containers. It does not by itself prove
that the bytes retrieved for any package agree with that database.

In the reference source, `TLPDB::not_virtual_install_package` passes main,
source and documentation archive sizes and checksums to `_install_data`,
which invokes `TLUtils::unpack`. The legacy `check_file_and_remove` permits
fallback to file size, or no check if both values are missing. Its caller
depends on an invalid archive being removed. A failed removal would leave
the caller's readability test satisfied. The local uncompressed file-copy
and local plain-tar branches are not suitable for strict network installation.

## 2. Accepted source-level behavior

Apply this patch after the installation-security and repository-release
patches. The latter introduced the source-object release/authentication gate.

- Strict mode is activated by the existing verification environment policy,
  or by the release policy carried by the actual source TLPDB.
- Recheck the authenticated source database immediately before package
  dispatch and at the per-container installation boundary.
- Refuse local uncompressed data, non-HTTPS paths and package paths outside
  the selected repository's archive prefix in this network-installation mode.
- Require exactly 128 lowercase hexadecimal checksum characters before
  attempting archive download or extraction. No size-only fallback.
- Require an available SHA-512 implementation.
- Validate the actual readable regular file immediately before extraction,
  including downloaded, cached and prefetched archives. Refuse symbolic
  links and invalid objects. The checksum comparison does not depend on
  deletion of invalid content succeeding.
- Terminate the installer on a package-policy violation; do not silently
  retry an invalid cached archive or continue after an integrity failure.
- Preserve upstream behavior outside the BIPP mode.

The expected SHA-512 digest is obtained from the actual source DB's package
record, including its separate source and documentation digests where
required. No independent checksum downloaded with a package can override it.

## 3. Focused source tests

On a reconstructed copy of the supplied source-review tree with the release
patch applied first, the package patch applied cleanly, the two patched
modules were byte-identical to the edited candidate, and Perl syntax
validation passed. The focused tests passed 44/44, and the existing
repository-release tests passed 36/36.

The harness creates real compressed miniature archives, computes their
reference digests independently with Python, uses the actual Perl SHA-512
implementation and invokes actual tar/xz extraction. It observes entry into
`untar` and confirms the exact extracted payload. Repository transport and
database signature responses are simulated; no installation or internet
access is necessary. Main/source/doc dispatch uses the actual TLPDB parser
and installer package methods with a synthetic authenticated source object.

Coverage includes missing/malformed digests, corruption even at identical
file size, missing checksum implementation, failed hash calculation,
invalid transport/local paths, valid and altered caches and prefetch
inputs, symbolic links, missing/failed downloads, legacy compatibility,
split containers, unqualified or no-longer-verified source objects and
attempted raw file-copy paths.

The Denali script reconstructs the full retained authenticated installer,
checks pristine/intermediate/final digests and applies all three patches.
The Denali execution passed all five suites with 222 assertions and no
failed assertions, confirmed the Git worktree status was unchanged, and
reported `PASS: RI-I02 combined source qualification`. The earlier
missing-download invocation failed before qualification began; the
subsequent successful invocation verified all input checksums. The
known test-server BrokenPipeError diagnostics did not cause failed TLS
assertions. The runner neither stages files nor modifies the Git worktree,
and removes its temporary extracted tree at exit.

| Regression suite | Assertions passed |
|---|---:|
| Cryptographic verification policy | 104/104 |
| HTTPS downloader security | 20/20 |
| Cryptographic integration | 18/18 |
| Repository release enforcement | 36/36 |
| Package-checksum enforcement | 44/44 |
| Total | 222/222 |

Qualification log: `bipp-texlive-RI-I02.y8Ny1l9v.log`, originally created
in `/tmp` on Denali. Preserve the original log and its locally computed
SHA-256 in `Qualification/TeX-Live/2026/RI-I02/` outside Git.
The transcript confirms the successful run; the raw log SHA-256 is to be
recorded from the original file on Denali, not from the pasted transcript.

The project maintainer explicitly accepted both RI-I01 and RI-I02 on
2026-12-18 (UTC), limited to this source-level scope.

## 4. Controlled patch order and source identities

The accepted combined patch set is relative to the authenticated
`install-tl-20261213/install-tl-unx.tar.gz` reference archive. Its
SHA-512, rechecked in the RI-I02 run, is:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

The existing security patch and its verification policy are controlled
by commit `e39176c`; the prepare-only bootstrap baseline is
`dd35163629dc31e3dd1112959b0ccc851d315fe1`.

Apply the patches in this exact order when qualifying the combined set:

1. `patches/texlive-enforce-installation-security.patch`
2. `patches/texlive-enforce-repository-release.patch`
3. `patches/texlive-enforce-package-checksums.patch`

The first patch is already tracked; the second and third are approved
as source-level controls. The existing bootstrap continues to apply only
its original qualified patch and retains its prepare-only behavior.
Future integration of the combined patch set into the bootstrap is
outside this acceptance.

| File | Pristine SHA-256 | SHA-256 after patches 1 and 2 | Final SHA-256 after patch 3 |
|---|---|---|---|
| install-tl | `ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0` | `00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f` | unchanged |
| tlpkg/TeXLive/TLCrypto.pm | `70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c` | `0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd` | unchanged |
| tlpkg/TeXLive/TLConfig.pm | `78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b` | `ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e` | unchanged |
| tlpkg/TeXLive/TLPDB.pm | `e5d6174ef65d0d5416cc1fbfd5e573ee4cb360c10c167bb802a94d1e65c9854e` | `ff3c281b44c5e258d49414f353d35688e06aac5d2769f7b1ace256026b79c286` | `7b1cde8d890e0436d3f0adbd017b0e63ffbcb9f920c1891349be60b40bdf51c0` |
| tlpkg/TeXLive/TLUtils.pm | `d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1` | unchanged | `9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23` |

| Qualified artifact | SHA-256 |
|---|---|
| texlive-enforce-repository-release.patch | `698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed` |
| test-texlive-repository-release.py | `7b8bbdd8b8cc6aa07a098277ed4fb2da9630c58a88fdbe1aa8ff7d5808526ffd` |
| texlive-enforce-package-checksums.patch | `aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252` |
| test-texlive-package-checksums.py | `f975b66e7b92fbb27c214845faf2771b160336f34a1ec11ec63c039d1039641c` |

The release patch remains separately controlled. Verify the intermediate
TLPDB digest before applying the dependent package-checksum patch, and
verify all final digests before executing the combined regression.
Keep the historical Denali qualification runner
`qualify-texlive-RI-I02.sh` (SHA-256
`1ad6c1f4a5331bad76dfe35993a38db7425ce8a9e6e72ed20cc52e0e0f75deef`)
with external qualification evidence rather than in the image: it
contains Denali-specific paths and the exact pre-commit baseline.
The two reusable regression test harnesses are tracked in `tests/`.

## 5. Limits and remaining work

This is source-level package integrity enforcement, not a qualified
unattended installer. The independent Denali combined regression has
now covered the complete three-patch reference source; it does not
qualify a real authenticated installation or its persistent side effects.

Still needed:

1. Exercise real authenticated matching/mismatching repository fixtures
   through the actual installer and prove the source-object and persistent
   write ordering, including replacement attempts.
2. Resolve the real selected package set, inspect digest coverage including
   metapackages and architecture-specific packages, and preflight the
   required metadata before persistent writes. Missing metadata is a
   qualification failure, not a reason to weaken the policy.
3. Render and validate the unattended profile, implement the RI-DD-02
   destination guard, isolate installer state and introduce validate-only.
4. Require no continuation on failure for actual installation, and qualify
   complete installation and postconditions in a disposable container.
   Ordinary upstream extraction or other installer failures still use the
   existing return paths; the future invocation must make those fatal.
5. Protect the temporary archive directory against other writers. The
   checksum and extraction operate sequentially on the same private path;
   this is not a guarantee against a concurrent process with equivalent
   privileges replacing the file.
6. Source-level acceptance is complete. Preserve the evidence and
   establish the combined Git baseline. Requalify on upstream module
   changes or any TeX Live year change.

The committed bootstrap must remain prepare-only at this increment.
