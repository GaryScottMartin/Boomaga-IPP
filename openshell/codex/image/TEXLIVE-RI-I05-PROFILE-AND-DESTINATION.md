# TeX Live installation profile and destination safeguards

**Qualification:** RI-I05 (RI-I05a, RI-I05b and RI-I05c)

**Baseline:** TeX Live 2026; reference installer 2026-12-13

**Technical qualification date:** 2026-12-17 (Denali local time; 2026-12-18 UTC)

**Status:** All three implementation increments accepted within their defined scopes. Combined Denali qualification passed 648 assertions. Consolidated documentation submitted for review; Git baseline commit pending.

## 1. Purpose and scope

RI-I05 establishes the approved BIPP installation profile, validates the
fresh production destination and installed-size capacity estimate, and
integrates these controls into the actual TeX Live installer before
persistent installation directory creation.

It builds on the authenticated bootstrap (OSQ-03.4d.1), repository release
and package checksum enforcement (RI-I01/RI-I02), real installer
repository authentication (RI-I03), and selected-package metadata
preflight (RI-I04). It does not replace those controls.

The implementation of the accepted RI-DD-03, RI-DD-04 and RI-DD-05
design decisions is recorded here by subject, rather than reproducing
the earlier decision wording:

- **Controlled profile:** a fixed release-specific profile, exact
  settings and byte identity, and no unrestricted profile customization.
- **Fresh installation destination:** a fixed system installation prefix,
  controlled filesystem ancestry, no replacement or reuse, and a
  read-only destination and capacity guard.
- **Integrated enforcement:** derive the exact integer installed-size
  estimate from the authenticated selected-package closure; enforce
  approved effective settings and the destination guard immediately
  before the first persistent installation directory creation.

RI-I05 is limited to Linux x86-64 and TeX Live 2026. Qualification is
conducted as an ordinary user without creating the production
installation destination. The production bootstrap remains
`--prepare-only`. Actual privileged installation, image integration
and installation lifecycle qualification are not authorized or
established by this increment.

## 2. RI-I05a — Controlled installation profile

### 2.1 Approved template

The controlled template is `texlive.profile.in`. Its exact bytes are
part of the accepted profile policy. The year placeholder
`@TEXLIVE_YEAR@` occurs six times, including the introductory comment.
Only the literal year `2026` is supported.

The 21 authorized settings in the rendered profile are:

```text
selected_scheme scheme-full
TEXDIR /usr/local/texlive/2026
TEXMFLOCAL /usr/local/texlive/texmf-local
TEXMFSYSCONFIG /usr/local/texlive/2026/texmf-config
TEXMFSYSVAR /usr/local/texlive/2026/texmf-var
TEXMFHOME ~/texmf
TEXMFCONFIG ~/.texlive2026/texmf-config
TEXMFVAR ~/.texlive2026/texmf-var
binary_x86_64-linux 1
instopt_adjustpath 0
instopt_adjustrepo 0
instopt_letter 1
instopt_portable 0
instopt_write18_restricted 1
tlpdbopt_install_docfiles 0
tlpdbopt_install_srcfiles 0
tlpdbopt_autobackup 0
tlpdbopt_create_formats 1
tlpdbopt_desktop_integration 0
tlpdbopt_file_assocs 0
tlpdbopt_post_code 1
```

This is a full scheme with the native x86-64 Linux architecture, without
source and documentation files. The installer is not to adjust system
PATH or repository selection, create desktop integration, or change file
associations. Letter paper, restricted write18, format creation and
post-installation code remain enabled as specified. Literal user-tree
paths are retained for TeX Live's own semantics; the renderer does not
expand a user's home directory or environment.

### 2.2 Rendering and validation

`render-texlive-profile.py` accepts exactly these required arguments:
`--year`, `--template` and `--output`. Abbreviations and duplicate
arguments are rejected. It reads a bounded snapshot of a regular
template file without following a final-component symbolic link.
The content must be printable ASCII with LF line endings, a final LF,
and the exact approved SHA-256 digest.

Settings must conform to the controlled record grammar: a key, one
space and a nonempty value, with no duplicate, missing, unexpected
or unauthorized settings. Only the approved placeholder and count
are permitted. Rendering substitutes the release literally, checks
the resulting settings and rejects unresolved placeholders.

The output must have an absolute, canonical path under an existing
effective-UID-owned private directory (mode 0700). Directory
components are opened without following symbolic links. The renderer
writes a private, exclusively created temporary file with mode 0600,
flushes and synchronizes it, then publishes using a same-directory
no-replace hard-link operation. The temporary name is removed.
An existing destination entry, including a dangling symbolic link,
is rejected; competing writers cannot both publish an output.

The renderer does not create the output parent, open the installation
destination, fetch a repository, run the installer or modify the
template. The rendered profile is generated at runtime, not committed.

The approved template is 765 bytes; the rendered 2026 profile is
705 bytes. Their SHA-256 digests are:

```text
7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff  texlive.profile.in
a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd  rendered 2026 profile (generated)
```

### 2.3 RI-I05a qualification

The dedicated profile regression harness passed all 118 assertions on
Denali. The tests cover release and argument validation, required
settings, unauthorized options and values, placeholder and digest
validation, literal path handling, malformed input, output creation and
collision safeguards, private publication, and repeat positive controls.

The original template and Git working tree were unchanged. Qualification
output was private and the test directory was removed.

## 3. RI-I05b — Fresh destination and capacity safeguards

### 3.1 Fixed production policy

`validate-texlive-destination.py` accepts only the required
`--year`, `--profile` and `--selected-bytes` arguments. Its production
CLI requires effective UID 0 on Linux x86-64. It checks the real
`/usr/local/texlive` prefix; there is no alternate-root CLI option,
capacity bypass or install mode.

The entire prefix must be absent. An existing empty directory, prior
release, file, symbolic link (including a dangling one) or other
filesystem entry is unacceptable. This is a fresh installation policy,
not an update, replacement, resume, recovery or uninstall policy.
It does not remove existing installations or touch the Arch-managed TeX
Live paths.

The profile is independently checked through a descriptor-anchored
path walk without following symbolic links. Its immediate parent must
be root-owned with mode 0700. The profile must be a root-owned regular
file, with mode 0600, one hard link, the exact approved length and the
exact rendered-profile SHA-256 digest.

### 3.2 Filesystem ancestry and capacity

The validator opens the root, `usr` and `local` directories through
directory descriptors with no symbolic-link following. Each ancestor
must be owned by root, must not be group- or other-writable, and must
have owner search permission. The existing `/usr/local` directory must
also have owner write permission.

Available capacity is obtained from `fstatvfs` on the existing
`/usr/local` directory, not by interpreting localized `df` output.
The validator requires a writable filesystem and determinate,
internally consistent block information. Available bytes are
`f_bavail * f_frsize`, excluding reserved blocks.

For a positive installed-size estimate S in bytes, required capacity is:

```text
MiB = 1,048,576 bytes
reserve = 1,024 MiB
required = (ceil(S / MiB) + 1,024) * MiB
```

The calculation uses integer arithmetic and rejects estimates outside
the supported range. The maximum selected-byte input is
9,223,372,035,779,985,408 bytes, allowing rounding and reserve within
the signed 64-bit filesystem-byte bound. Equality with required
capacity is accepted; less is rejected.

Both `TEXLIVE_INSTALL_NO_DISKCHECK` and `TL_INSTALL_NO_DISKCHECK` are
prohibited whenever present, regardless of their value.

After observing available capacity, the validator opens the hierarchy
again, compares device and inode identities and reconfirms that the
prefix remains absent. It creates no directories or installation
files. The reserve is a policy minimum, not a guarantee of exact
installed allocation or all build-time scratch space.

### 3.3 RI-I05b qualification

The dedicated destination regression harness passed all 123 assertions
on Denali. It exercises the validator's shared internal path-walk and
capacity functions through private fixtures, including positive controls,
existing entries, unsafe ancestry, filesystem and numerical boundary
conditions, profile integrity and bypass-variable rejection.

The production CLI was exercised unprivileged to confirm its effective
UID check. The fixture positive controls do not represent a successful
privileged observation of the actual production destination. No
installation was attempted and the qualification directory was removed.

## 4. RI-I05c — Integrated installation gate

### 4.1 Source change and activation

The fifth security patch is
`patches/texlive-enforce-installation-gate.patch`. Relative to the
accepted four-patch installer, it changes only `install-tl`.

Under strict BIPP repository policy, the actual installation path
requires the approved invocation and profile, revalidates the
authenticated repository release and selected closure, checks the
effective profile and invokes the fixed destination validator before
the first persistent installation directory creation.

The installer captures original arguments before upstream processing.
Under strict policy it suppresses the upstream GUI-wrapper and
interactive resume branches. The gate accepts only canonical,
nonduplicated options. Each value-taking option must have its
explicit separate value. Required arguments in both integrated modes
are:

```text
--no-interaction
--verify-downloads
--no-persistent-downloads
--no-prefetch
--no-continue
--repository HTTPS_REPOSITORY
--profile ABSOLUTE_RENDERED_PROFILE
```

Actual strict installation additionally requires the explicit
`--installation` flag. The integrated observation mode instead requires
both `--no-installation` and `--bipp-installation-preflight-only`.
An observation request is incompatible with actual installation or
the RI-I04 `--bipp-preflight-only` option.

The expected release must be 2026. The explicit repository URL must
be HTTPS without authority credentials, query or fragment. The rendered
profile path must be absolute and canonical without traversal, empty
components or control characters. The curl downloader must be explicitly
selected through `TEXLIVE_DOWNLOADER=curl`.

Alternate profile, scheme, destination, architecture, paper and resume
options, and prohibited installation, downloader-program/argument and
TeX input/tree environment overrides are rejected. The exact
`TEXLIVE_INSTALL_NO_RESUME=1` setting is allowed. This is an
invocation allowlist plus specific environment exclusions, not general
environment sanitization. The production caller must establish a
controlled environment.

The rendered profile is opened with no final symbolic-link following,
checked for effective-UID ownership, mode 0600, one link, regular-file
type, exact length and digest. The actual parser consumes the captured
approved bytes instead of rereading the path. The destination validator
later independently rechecks the profile.

### 4.2 Effective state and selected-size calculation

The final gate checks the actual effective values of all 21 approved
settings, the Linux x86-64 platform, the absence of another selected
architecture, and agreement of selected collection flags with the
authenticated scheme-full record.

The repository must split both source and documentation containers.
RI-I04 can validate unsplit repositories in its historical preflight
mode, but those repositories are not admissible under this specific
installation profile: the exclusions and selected-size estimate
depend on the source and documentation payloads being separate.

The installation consumes the dependency closure determined by the
actual installer and validated by RI-I04. For each selected package
the gate requires a resolved package object and includes its run-file
block count and its x86-64 Linux binary block count, when present.
Counts must be canonical nonnegative decimal integers of at most
19 digits. The sum is multiplied by the reference installer
`TeXLive::TLConfig::BlockSize` (4096 bytes) using Perl
`Math::BigInt`; zero or out-of-range totals are rejected.

The result is passed as a canonical positive decimal byte count to the
destination validator. It is not obtained from an operator estimate,
rounded MiB display, compressed-container size or floating-point
calculation. As with package preflight, this checks effective metadata
returned by upstream accessors, not every possible construction of
the raw database grammar.

### 4.3 First-write boundary

The installer expects the validator at the fixed path
`bipp/validate-texlive-destination.py` relative to the extracted
installer directory. It verifies regular-file type, effective-UID
ownership, single-link status, absence of group/other write permission,
exact 10,056-byte length and exact SHA-256 digest, without following a
final-component symbolic link.

The gate invokes the validator using `/usr/bin/python3 -I` with
explicit list-form arguments. It supplies the expected year, profile
path and selected installed-size estimate. Any nonzero process status,
signal termination or execution failure is fatal.

For actual strict installation the sequence is:

1. Validate invocation and capture the approved profile bytes.
2. Authenticate the repository and enforce the expected release.
3. Parse the approved profile and resolve the actual selected closure.
4. Apply the selected-package metadata preflight (RI-I04).
5. Recheck the repository release and effective profile; calculate
   selected installed bytes.
6. Verify and invoke the fixed destination validator.
7. Only after successful validation, reach the existing
   `mkdirhier "$vars{'TEXDIR'}"` operation.

Package-container byte verification under RI-I02 remains mandatory
during subsequent actual installation. Preflight metadata verification
is not a substitute for that verification.

### 4.4 Observational modes and compatibility

| Invocation mode | Qualified scope |
|---|---|
| Strict `--no-installation` | Existing repository authentication and release observation |
| Strict `--no-installation --bipp-preflight-only` | Existing selected-package metadata preflight |
| Strict `--no-installation --bipp-installation-preflight-only` | New integrated profile, selected-size and destination observation; same validator, including effective UID requirement |
| Strict `--installation` | Mandatory integrated gate before persistent destination creation; successful actual installation not yet qualified |

The new integrated observation mode does not start installation even
if the validator succeeds. It does not create an installation
authorization token. Strict actual installation must perform the gate
again; an earlier positive observation is not sufficient.

The historical modes remain separate. Non-strict upstream behavior is
not the production BIPP security policy and is not a substitute for the
strict invocation.

### 4.5 RI-I05c qualification

The new integration harness passed all 75 assertions using controlled
HTTPS repositories, real repository signatures and the five-patch
installer. Cases cover:

- Actual unprivileged validator refusal, and positive observational
  and first-write controls with an explicitly simulated validator
  result.
- Propagation of process errors, signal termination and execution
  failure, in observation and actual-installation paths.
- Missing, modified, linked or improperly writable validator; modified,
  improperly permissioned, linked or missing profile.
- Missing mandatory flags, unauthorized options, conflicting or
  duplicate arguments, prohibited environment overrides, downloader
  policy and explicit strict-mode opt-in.
- Changes to effective settings, architectures, collections or
  verification state through controlled instrumentation.
- Signed database faults, unresolved selected metadata, wrong release,
  unsplit repository configuration, altered signed database, malformed
  block counts and exact large-integer size handling.
- Compatibility of the two earlier observational modes.

Positive first-write testing replaces the first persistent mkdir with
a fixture stop in a private instrumented installer copy. Positive
validator-result testing similarly uses a controlled simulated result
rather than elevating privileges. The real validator's unprivileged
negative behavior is tested separately. The ordinary-user runner
never authorizes or performs a real privileged installation.

## 5. Controlled source and artifact identification

The accepted input Git baseline is:

```text
2a226d20c9677ec054dd3ba23457eb66659f8823
Implement and qualify TeX Live selected-package preflight
```

The previously authenticated reference archive, retained outside Git
under `Qualification/TeX-Live/2026/install-tl-20261213/`, is
`install-tl-unx.tar.gz`, with SHA-512:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

Apply the patches in this order. SHA-256 digests:

```text
ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f  texlive-enforce-installation-security.patch
698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed  texlive-enforce-repository-release.patch
aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252  texlive-enforce-package-checksums.patch
975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec  texlive-enforce-package-preflight.patch
7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd  texlive-enforce-installation-gate.patch
```

The four-patch input `install-tl` SHA-256 is
`6509075f527c92b3b17d66e6e65021af2052b08c79fa5e98f51823f1def06403`.

The five-patch qualified source identities are:

```text
3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10  install-tl
a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90  tlpkg/TeXLive/TLPDB.pm
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23  tlpkg/TeXLive/TLUtils.pm
```

The seven qualified implementation and test artifacts proposed for the
consolidated Git baseline have these SHA-256 digests (paths relative
to `openshell/codex/image/`):

```text
7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff  texlive.profile.in
0bdd7610cf231882a59331ee7ca985760e7b9a45f31e6779640d569cd73e2c58  render-texlive-profile.py
3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647  validate-texlive-destination.py
7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd  patches/texlive-enforce-installation-gate.patch
7b59853b86bef0856c5831cf934bda87e95e91a93b4fce0cc6d4b9b724cf0454  tests/test-texlive-profile.py
c04c187c63f28f9dfb215e5c2a44be1d12e0cde3ef2b9b6f32ad9403cb2215fc  tests/test-texlive-destination.py
288bbe76a38f4074793d41fd836290310684404e1172e5fa43569afe17bb49cb  tests/test-texlive-installation-gate.py
```

This document is the eighth proposed baseline file. Neither the
historical qualification runner nor the execution logs are to be
committed. The existing bootstrap script is not changed.

## 6. Combined Denali qualification record

The runner verified the accepted baseline, reference archive, four
committed patches, two historical reusable test harnesses, preserved
RI-I05a and RI-I05b inputs and logs, and the candidate fifth patch and
test harness. It reconstructed the four-patch reference and applied
the fifth patch in an independent copy. Source digests and Perl/Python
syntax checks passed.

Qualification environment (Denali, Arch Linux, x86-64):

| Tool | Reported version |
|---|---|
| Bash | 5.3.20(1) |
| Git | 2.56.1 |
| curl | 8.24.0 |
| GnuPG | 2.4.9 |
| libgcrypt | 1.12.5 |
| OpenSSL | 4.1.1 |
| Python | 3.14.10 |
| Perl | 5.44.0 |

| Regression group | Installer or fixture scope | Passed |
|---|---|---:|
| Verification status policy | Five-patch source | 104/104 |
| Downloader configuration and TLS | Five-patch source | 20/20 |
| Cryptographic integration | Five-patch source | 18/18 |
| RI-I01 repository release | Five-patch source | 36/36 |
| RI-I02 package checksums | Five-patch source | 44/44 |
| RI-I03 repository authentication | Five-patch source; signed HTTPS | 30/30 |
| RI-I04 historical package preflight | Four-patch source; source and signed HTTPS | 80/80 |
| RI-I05a profile renderer | Private output fixtures | 118/118 |
| RI-I05b destination safeguards | Private filesystem fixtures and unprivileged CLI | 123/123 |
| RI-I05c integrated installation gate | Five-patch source; signed HTTPS and private instrumentation | 75/75 |
| **Total** | | **648/648** |

The unmodified RI-I04 historical suite deliberately uses nonproduction
profiles for its actual-installation fixtures. It was therefore rerun
on the exact accepted four-patch baseline rather than weakening the new
five-patch profile gate to accommodate those fixtures. The fifth-patch
integration tests separately exercise the new boundary and the
historical read-only modes.

The older downloader harness emitted BrokenPipeError diagnostics during
TLS rejection tests. The reported assertions passed; these were test
server diagnostics, not failed assertions. The transcript contained
648 successful TAP assertions and no failed assertions. The final
qualification marker was:

```text
PASS: RI-I05c combined qualification; no actual installation attempted
```

The production prefix remained absent and the tracked/staged Git state
was unchanged. The sole reported untracked file was the approved
profile template. No real package installation was attempted.

The RI-I05a, RI-I05b and RI-I05c technical results were accepted by
the project owner within their respective defined scopes.

## 7. Preserved qualification evidence

The evidence root on Denali is:

```text
$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I05/
```

Evidence preservation was separately confirmed by byte comparison and
SHA-256 verification. The following inventories record the retained
read-only files and reported digests.

### 7.1 RI-I05a

Directory: `RI-I05a/`

```text
0497bd6ad5c1ec45f1ce4c44ec906771ce298722085ca9e1e36f3464b464053d  bipp-texlive-RI-I05a.dybku4UR.log
0bdd7610cf231882a59331ee7ca985760e7b9a45f31e6779640d569cd73e2c58  render-texlive-profile.py
7b59853b86bef0856c5831cf934bda87e95e91a93b4fce0cc6d4b9b724cf0454  test-texlive-profile.py
7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff  texlive.profile.in
```

### 7.2 RI-I05b

Directory: `RI-I05b/`

```text
72c1834597491e976e3c34edc6d291efe83efec8aae711bab24d9306875f0155  bipp-texlive-RI-I05b.rl3cyv8D.log
3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647  validate-texlive-destination.py
c04c187c63f28f9dfb215e5c2a44be1d12e0cde3ef2b9b6f32ad9403cb2215fc  test-texlive-destination.py
```

### 7.3 RI-I05c

Directory: `RI-I05c/`

```text
7f44662a64b95be1eb0100a3dd44f573bfcb1c9655119f653a861117fabb2ff9  bipp-texlive-RI-I05c.CWAEaauc.log
7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd  texlive-enforce-installation-gate.patch
288bbe76a38f4074793d41fd836290310684404e1172e5fa43569afe17bb49cb  test-texlive-installation-gate.py
dc68e3b5e798275efb4347ab194bdb38356c89941a329e8c4af206e6510bc3fa  qualify-texlive-RI-I05c.sh
```

The historical runner deliberately pins the pre-baseline Git commit and
uses the evidence and Downloads paths of the actual qualification.
It is an execution record, not a general post-baseline CI entry point.
The reusable regression harnesses are the Git-controlled test artifacts.

## 8. Limitations and obligations for subsequent integration

The following restrictions remain material:

- The destination guard is an observation, not a lock, mount namespace,
  filesystem reservation or protection from a concurrent privileged
  writer. The recheck detects some changes during validation, but
  there is still a gap between observation and first write.
- The helper's content check and its subsequent execution are separate
  operations. The future production bootstrap must retain the verified
  installer, helper and profile in a controlled private tree, protect
  their ancestry and prevent untrusted replacement. Neither the patch
  nor the profile digest establishes a general hostile-host boundary.
- The filesystem capacity calculation is an estimate derived from
  authenticated effective metadata plus a fixed reserve. It does not
  guarantee capacity for all compression, temporary files, quotas,
  formats, copy-on-write allocation, package actions or concurrent
  changes. Later failures and partial installation behavior remain to
  be qualified.
- The strict controls depend on a trusted invocation with
  `BIPP_TEXLIVE_REQUIRE_VERIFICATION=1`, the expected year, the
  controlled signer manifest and isolated GnuPG state. The absence of
  strict mode is not an authorized production alternative. The
  bootstrap must supply the required controlled inputs and restrict
  the full execution environment, including executable selection,
  language-runtime loading and trust-store policy.
- A successful real privileged invocation of the destination guard and
  successful actual package installation have not been demonstrated
  by this qualification. The positive tests used private filesystem
  fixtures or explicit simulation and instrumentation.
- The qualified scheme permits restricted write18, format creation
  and post-installation code. Repository and package integrity controls
  establish provenance and byte integrity against the approved trust
  configuration, not confinement or independent safety of all
  authenticated package code.
- No in-place update, existing-prefix reuse, host TeX Live migration,
  arbitrary architecture, profile customization, yearly upgrade or
  another release is approved by these artifacts. Changing the
  profile, helper or source baseline requires controlled hash updates,
  review and requalification.

## 9. Disposition and next increment

RI-I05a, RI-I05b and RI-I05c are technically qualified and accepted
within the scope documented above. The combined qualification and
evidence preservation are complete.

Upon acceptance of this document, commit exactly the seven qualified
artifacts identified in Section 5 and this document in a single
consolidated RI-I05 baseline. Verify the staged artifact bytes against
the preserved digests; do not rewrite whitespace intrinsic to the
qualified patch file. Keep the rendered profile, logs, historical
runner and reference archive outside Git.

The next implementation increment is integration of the five-patch
installer, profile renderer and destination validator into the existing
secure bootstrap. That increment must preserve the established trust
and cleanup controls, introduce an explicitly controlled installation
path, qualify the actual runtime profile and helper placement and
enforce the required strict invocation. Live repository compatibility
and successful privileged unattended installation must be qualified
separately in a controlled image-build environment before OpenShell
image acceptance.

Until that work is completed, `install-texlive.sh` remains the
previously qualified prepare-only bootstrap.
