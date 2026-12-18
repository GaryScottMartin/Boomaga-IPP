# TeX Live RI-I07a — Installation completion policy

**Qualification:** RI-I07a (OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; accepted five-patch controlled installer and
actual authenticated installation preflight

**Technical qualification date:** 2026-12-18

**Status:** Denali source qualification passed within its defined scope;
pending preservation of the original qualification log, project owner
acceptance and Git baseline commit.

## 1. Purpose and scope

RI-I07a implements the source-level installation completion controls of
accepted design decisions RI-DD-17 through RI-DD-22. The preceding accepted
Git baseline is:

```
707c3528e0353d437c7e42997bcc6ac97a448f58
Qualify actual authenticated TeX Live installation preflight
```

RI-I06c qualified actual root-executing authenticated installation preflight
in a dedicated disposable container, including the selected-package closure,
production profile, destination safeguards and capacity. It did not qualify
normal installation.

RI-I07a adds the sixth security patch,
`patches/texlive-enforce-installation-completion.patch`, to the controlled
TeX Live 2026 source baseline. The only upstream installer source files
changed by this patch are `install-tl` and
`tlpkg/TeXLive/TLUtils.pm`.

The five previously accepted patches, bootstrap, profile renderer and
template, destination validator, trust inputs, production Dockerfile and
OpenShell integration are unchanged. The accepted production bootstrap
still exposes only its previously qualified observational modes. This
increment neither enables nor performs an actual TeX Live installation.

## 2. Controlled actual-installation invocation

For the BIPP repository policy with actual installation enabled, the
installer now requires exactly one canonical occurrence of each required
flag:

```text
--installation
--strict
--no-interaction
--verify-downloads
--no-persistent-downloads
--no-prefetch
--no-continue
```

The approved explicit profile and repository arguments remain mandatory.
The existing invocation gate rejects duplicates, aliases where the parser
accepts them, conflicting options and unauthorized options/environment
overrides. An abbreviated option rejected by the upstream CLI parser is
also rejected. The parsed strict and no-continue state must agree with the
canonical arguments.

The already-qualified BIPP installation-preflight-only invocation does not
admit the new strict installation flag. Its read-only behavior, historical
repository-only mode and package-preflight-only mode remain unchanged.

The new actual-installation source requirement is not a production
installation command or authorization to invoke one. RI-I07b is responsible
for integrating the exact approved normal-installation invocation into the
controlled bootstrap.

## 3. Authenticated expected package closure

The actual installer dependency resolver and authenticated package-preflight
gate determine the selected package closure. Before the first persistent
destination write, the sixth patch:

1. Rechecks authentication and exact requested repository release policy.
2. Requires a nonempty resolved selection, exact selected membership and
   positive decimal revisions.
3. Captures package names, revisions and categories as scalar values, not
   mutable package-object references.
4. Captures the expected authenticated scheme metadata records covered by the
   selected closure, together with the authenticated minimum release.
5. Emits a deterministic expected package record and SHA-256 inventory digest.

The existing profile and destination gate still executes before the first
persistent directory creation. The package installation path consumes this
already-validated selection; it does not recalculate the closure or obtain
replacement repository metadata for installation.

The snapshot is deliberately independent of subsequent mutation of upstream
package objects during installation. The authenticated package-container
integrity controls from RI-I02 and selected-package checks from RI-I04
remain in force.

## 4. Fail-closed package and post-installation processing

The actual BIPP installation branch disables the upstream installer-level
retry of a failed package. A failed package-installation phase aborts
without attempting later package stages or offering an automatic resume.
This does not prohibit lower-level transport retry behavior that remains
within the accepted authenticated-download policy.

Reported nonzero installation status, a nonempty recorded failed-package
list or loss of the required strict/no-continue state prevents completion.

Post-installation processing requires:

- Required installed executables to exist and be executable.
- Successful required commands, including the database, map and format
  generation operations.
- Successful selected ConTeXt cache setup rather than a silent optional skip.
- Successful package-specific postactions; abort on a reported failure.
- Successful relevant generated configuration, profile and installation-log
  writes and closes rather than treating detected I/O errors as nonfatal.
- Successful final cleanup, including absence of the temporary container
  directory.

The required executable check covers `mktexlsr`, `kpsewhich`,
`updmap-sys`, `tlmgr` and `fmtutil-sys`. Where ConTeXt is selected,
`luametatex`, `mtxrun` and `context` are also required.

This policy propagates reported failures. It does not claim that every
possible upstream software defect or an incorrect success status is
detectable at this source-level boundary.

A partial persistent destination is retained on failure. The sixth patch
does not automatically delete, repair or resume it. Subsequent controlled
invocation must continue to enforce the fresh destination safeguards.

## 5. Installed package metadata reconciliation

The in-memory installed package database must match the captured selected
package identities before postprocessing and at final reconciliation.
Missing, unexpected or revision/category-mismatched selected package
records are rejected.

The installed database may additionally contain only:

- The exact authenticated, covered scheme records included by the upstream
  scheme-inclusion algorithm.
- The generated `00texlive.config` and `00texlive.installation`
  administrative records, with their required categories and without
  package revisions or payload file lists.

The installed release record must agree with the authenticated repository
release and minimum release. Installed architecture metadata must identify
only the authorized `x86_64-linux` architecture.

After installation processing and cleanup, the final plain
`tlpkg/texlive.tlpdb` is reopened independently of the in-memory database.
It must be a nonempty regular file, not a symbolic link. The upstream
TLPOBJ parser is used with additional checks for duplicate package names,
ambiguous identity directives, malformed records and truncation before
insertion into the reconciliation database. The persisted records are
then reconciled with the captured expected identities.

The local database is not described as cryptographically authenticated
repository metadata in its own right; its identity is checked against the
snapshot derived from the authenticated source.

## 6. Completion evidence contract

Actual-installation mode emits:

```text
BIPP expected package: <name><TAB><revision>
BIPP installation completion: selected <N> packages; SHA-256 <hex>
BIPP installation completion: reconciled <N> packages; SHA-256 <hex>
BIPP installation completion: PASS
```

The expected package lines are ordered lexicographically by package name.
The selection digest covers the concatenation of
`name<TAB>revision<LF>` for every selected package identity. Synthetic
administrative records and schemes added solely as installation metadata
are excluded from this inventory. The final count and digest must match
the captured selection.

The final success marker is emitted only after reconciliation, successful
reported status, required file observations and cleanup. The required
nonempty regular files are:

- `install-tl.log`
- `tlpkg/texlive.profile`
- `texmf.cnf`
- `texmfcnf.lua`
- `texmf-dist/web2c/fmtutil.cnf`
- `texmf-dist/web2c/updmap.cfg`
- `texmf-var/tex/generic/config/language.dat`
- `texmf-var/tex/generic/config/language.def`
- `texmf-var/tex/generic/config/language.dat.lua`

A subsequent bootstrap success decision must require successful supervised
process exit and exactly one final completion marker, not an upstream
welcome message or a package-preflight marker. The expected manifest and
reconciliation summary are available for subsequent independent
verification.

## 7. Denali qualification method

Qualification ran as the ordinary Denali user using the candidate archive
verified by SHA-256 and its internal `SHA256SUMS` manifest. The runner:

- Verified the exact accepted local HEAD and origin/main tracking
  baseline and clean working tree.
- Verified the previously authenticated archived `install-tl-20261213`
  installer by its retained SHA-512 and all controlled five-patch inputs.
- Reconstructed the exact five-patch source and applied the sixth patch
  in a separate private tree.
- Verified the five affected-source file digests before and after the
  sixth patch and verified the final candidate source again after testing.
- Validated the Perl source/module syntax and Python harness syntax.
- Rendered and verified the exact approved 21-setting installation profile.
- Ran the historical and new regression suites.
- Verified that the host production prefix remained absent, Git was
  unchanged and the dedicated qualification work directory was removed.

The RI-I07a tests use actual extracted completion routines and
TLPDB/TLPOBJ objects with private fixtures. They exercise real harmless
post-install command success/failure, simulated package and postaction
results, and a real configuration-output error using Linux `/dev/full`.

Signed HTTPS integration cases use temporary generated test keys and
controlled repositories. Every installer execution with installation
enabled is made in a private instrumented copy that halts before the
first persistent mkdir. Where appropriate a simulated destination
validator result tests ordering. Unmodified source is invoked in read-only
modes only; the ordinary-user production validator rejection remains
covered.

No actual package installation, package-container download by the new
first-write integration tests, privileged execution or production
activation is performed. The qualified Denali signed HTTPS fixture run
supersedes the earlier local development-only controlled-authentication
result; it is not a live-repository or full installation test.

### Qualification environment

| Component | Observed version |
|---|---|
| GNU Bash | 5.3.20(1)-release |
| Git | 2.56.1 |
| curl | 8.24.0 |
| GnuPG | 2.4.9 |
| libgcrypt | 1.12.5 |
| OpenSSL | 4.1.1 |
| Python | 3.14.10 |
| Perl | 5.44.0 |

### Qualification results

| Regression group | Source tree | Passed |
|---|---|---:|
| RI-I01 repository release controls | Sixth-patch source | 36/36 |
| RI-I02 package-container integrity | Sixth-patch source | 44/44 |
| RI-I03 authenticated repository integration | Sixth-patch source | 30/30 |
| Historical RI-I05c installation gate | Exact five-patch source | 75/75 |
| RI-I07a completion policy | Sixth-patch source | 109/109 |
| **Combined** | | **294/294** |

The historical RI-I05c harness is intentionally run on the exact accepted
five-patch source because its actual-installation fixtures use the historical
invocation contract. The new RI-I07a harness tests the modified contract
independently. RI-I03's accepted integration function is executed against
the verified six-patch tree because its original standalone entrypoint
pins the historical two-patch source.

The 109 new assertions include 94 completion/unit cases, three source
ordering checks and 12 actual installer CLI/repository boundary tests.
The reported final PASS marker and signed HTTPS summary were:

```text
# 109/109 passed; signed HTTPS; no actual installation attempted
PASS: RI-I07a combined source qualification; 294 regression assertions; no actual installation attempted
```

Review of the supplied terminal transcript confirmed all five contiguous
TAP assertion sequences, no failed assertions, the expected combined
count, source digest checks, and final clean Git status.

## 8. Controlled source and artifact digests

The retained reference archive SHA-512 is:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

SHA-256 checkpoints after the sixth patch:

```text
f04cf1b4f123a0f78791291bbc9a46be10cd62e186728088e6662a49aafdcc74  install-tl
a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90  tlpkg/TeXLive/TLPDB.pm
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
24a694d9b4256b2fdb7fa86e0d7134b9088325ce1708f4dfbdf68610a4cc019a  tlpkg/TeXLive/TLUtils.pm
```

The five-patch `install-tl` and `TLUtils.pm` checkpoint digests,
respectively, are:

```text
3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10
9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23
```

The other three module digests are unchanged from the five-patch
baseline, as are the five accepted patch bytes.

Qualified candidate artifacts:

```text
963a87ad5767519c81347ca80daa92ded0a7089caf21735c9aebe8b2fc1b8b34  texlive-RI-I07a-candidate.zip
a2f318c82b6d2868e6c5f84339e73b4b088ecc7a76fffd54c723777c4095dcc7  texlive-enforce-installation-completion.patch
79ef613d72f460149a8c9dee4973b48af8ae56e816d588fe3b24bb522d7f6664  test-texlive-installation-completion.py
a84ef6092b8cf9e31234757f9d3d099def5d400c7106e8569de80e92730af39b  qualify-texlive-RI-I07a.sh
fe69229d410639432d42c4fd592eaeffbd0c6a56373c0691247a4ee408762135  README.md
55f9d4167bdc98ca15392e6c2f57ff47de61c3bb054d63edd9b90153026666af  SHA256SUMS
```

The actual rendered profile SHA-256 was:

```text
a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd
```

## 9. Evidence retention and baseline recommendation

The original execution log identified by the successful Denali runner is:

```text
/tmp/bipp-texlive-RI-I07a.5z5h59rJ.log
```

Preserve the original log, candidate archive, patch, reusable harness,
historical runner, README and internal manifest read-only outside Git in:

```text
~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/RI-I07a/
```

Verify the original log's completion marker and assertion count, compare
preserved bytes against the originals, and record the log SHA-256 in the
preservation manifest and acceptance commit. The supplied shell transcript
is not the byte-identical original tee log; this document intentionally
does not assign an unverified digest to the original execution log.

Following evidence preservation and owner acceptance, baseline exactly the
qualified sixth patch, regression harness and this permanent documentation
in:

```text
openshell/codex/image/patches/texlive-enforce-installation-completion.patch
openshell/codex/image/tests/test-texlive-installation-completion.py
openshell/codex/image/TEXLIVE-RI-I07a-INSTALLATION-COMPLETION.md
```

Retain exact qualified patch bytes, including syntactically necessary
unified-diff context whitespace. If Git flags blank context lines, verify
their exact identity before applying any narrowly scoped command-local
whitespace exception. Do not rewrite the qualified patch to change its
digest.

## 10. Qualification boundary and subsequent increments

RI-I07a is technically qualified within its defined source-level scope.
It is not a demonstration that the entire selected distribution can be
installed and configured successfully. The metadata reconciliation
controls do not independently hash every installed payload file or
demonstrate functionality of every program or format.

The production bootstrap still operates within its accepted prepare-only
and installation-preflight-only boundaries. Remaining increments are:

| Increment | Scope |
|---|---|
| RI-I07b | Integrate the sixth patch, exact controlled actual installer invocation, success-marker/result handling and failure propagation into the bootstrap. |
| RI-I07c | Implement and qualify independent installed-tree verification and representative functional postconditions. |
| RI-I07d | Perform an actual authenticated unattended installation in a dedicated disposable qualification container and verify its independent postconditions. |

Production Dockerfile activation, actual production image build and
OpenShell sandbox qualification remain subsequent controlled activities.
