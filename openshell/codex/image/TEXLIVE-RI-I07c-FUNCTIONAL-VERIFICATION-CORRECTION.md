# TeX Live RI-I07c — Functional verification correction

**Qualification:** RI-DD-42 and RI-DD-43 (supplementary RI-I07c;
OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026, reviewed December 19, 2026 upstream installer
content and six accepted installer security patches

**Qualification record date:** 2026-12-20 (conversation date)

**Status:** Denali supplementary qualification passed within its defined
fixture and actual-transcript-replay scope; pending project owner acceptance
of the qualified implementation and this documentation, preservation of
the candidate evidence and Git baseline commit. Actual independent
functional verification under RI-I07d remains incomplete.

## 1. Purpose and scope

This record supplements, rather than replaces, the historical records:

- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION.md`
- `TEXLIVE-RI-I07c-INSTALLED-TREE-VERIFICATION-CORRECTION.md`
- `TEXLIVE-RI-I07c-EVIDENCE-IDENTITY-MAINTENANCE.md`
- `TEXLIVE-RI-UPSTREAM-20261219.md`
- `TEXLIVE-RI-I07c-STRUCTURAL-VERIFICATION-CORRECTION.md`

The accepted starting Git baseline is
`b90d02ef79f615ed8597e43d83c70097ef745dc8`. The retained renewed
installation was qualified against the preceding baseline
`8e53a0a2288d012d9915a679261324fb27ec9b09`.

The fixed bootstrap evidence identity remains
`462642dec38ef7b98e7fe0c9595a3154132be5f9`, with the unchanged
bootstrap SHA-256
`d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a`.
Neither the bootstrap identity nor the actual installation evidence is
changed to correspond to the later verifier baseline.

The sole existing Git implementation files proposed for modification,
relative to `openshell/codex/image/`, are:

- `verify-texlive-installation.py`
- `tests/test-texlive-installation-verification.py`

This permanent record is proposed as a new file. There is no change
to the authenticated bootstrap, trust anchors, six installer security
patches, installation profile, renderer, destination policy, controlled
installation invocation, evidence identity checks or RI-DD-40–41
structural exception rules. Earlier accepted documents remain unchanged.

## 2. Actual qualification history and diagnostic basis

The renewed RI-I07d run, `RI-I07d/renewed/run.67t84g6q`, completed the
authenticated unattended installation of 5,339 selected packages. The
stopped installation snapshot underwent metadata-only normalization
with exact 18-layer equality. The retained normalized image is
`sha256:a8fef752ccded2869efea7bbfae6b13da09dce3c48ca4e5ff5f60857ee4bb9bf`.

The subsequent continuation, `RI-I07d/renewed/run.aboxr0jq`, established
an audited verifier-only overlay of that image using the accepted
RI-DD-40–41 structural verifier. The offline verification container
ran as 65534:65534, with a read-only root filesystem, no network, all
capabilities dropped, and no-new-privileges. The installed tree and
historical resources were not modified.

The following observations are taken from the sealed continuation
runtime record:

| Actual structural observation | Result |
| --- | --- |
| Authenticated selected package identity | 5,339 packages |
| Accepted supplemental scheme relocation records | 9 |
| Accepted optional manual-page alias | 1, the exact authorized alias |
| Recorded payload paths | 188,361 |
| Installed inventory entries | 203,088 |
| Persisted database SHA-256 | `026529072d35a17c864711e88ee9b355bb0d3a660060dde5373a167c90f45456` |
| Persisted profile SHA-256 | `f5596e8d506c8545a3d67799f0e69e3b78d7c3e2587662bf525afcd4306bfe83` |
| Inventory metadata SHA-256 | `e5e3c8ade6471e2f87ec86d5828544d8ea9ee34c26ae24a13ccd12c6cb629849` |
| Independent structural verification | PASS |
| Independent functional verification | Incomplete; exited 1 |
| Persistent verifier filesystem changes | None recorded |

The verifier reported successful independent structural verification
but then rejected a functional command with status 1, identifying only
the executable:

```text
ERROR: independent installed-tree verification: functional command failed (1): /usr/local/texlive/2026/bin/x86_64-linux/kpsewhich
```

The installation was not restarted. A dedicated unprivileged,
offline observational container reproduced the verifier's Kpathsea
queries with the same private verification environment. It was removed
after the diagnostic workspace was removed and a zero persistent
filesystem-change result was verified. The retained failed verifier
container was unchanged.

Fourteen of the fifteen original queries returned zero. The only
nonzero original query was the LuaLaTeX format lookup. Additional
diagnostic queries established these results:

| Arguments to installed kpsewhich | Exit | Observed stdout |
| --- | ---: | --- |
| `-progname=lualatex -format=fmt lualatex.fmt` | 1 | Empty |
| `-engine=luatex -progname=lualatex -format=fmt lualatex.fmt` | 1 | Empty |
| `-engine=luahbtex -progname=lualatex -format=fmt lualatex.fmt` | 0 | Exact system-generated format path |

All three queries had empty stderr. The observed default format
search path included `unsetengine`. The correct generated format was
found and was independently observed as readable, with size 6,888,165
bytes:

```text
/usr/local/texlive/2026/texmf-var/web2c/luahbtex/lualatex.fmt
```

The preserved diagnostic report is
`RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-kpathsea.GvuUaPac.log`.
Its SHA-256 is
`634156919e26e1b4148044ec57e1a7e8c09dd86f3cf52059abe841d10ffde09a`.

The evidence identifies a verifier query defect and a deficiency in its
failure diagnostics, not a demonstrated absence of the generated
LuaHBTeX format or a failure of the authenticated package installation.

## 3. RI-DD-42 — Engine-specific system format resolution

For the required `lualatex.fmt` lookup the corrected production verifier
uses the installed `kpsewhich` and specifies exactly these four ordered
arguments:

```bash
/usr/local/texlive/2026/bin/x86_64-linux/kpsewhich \
    -engine=luahbtex \
    -progname=lualatex \
    -format=fmt \
    lualatex.fmt
```

Successful execution alone is insufficient. The canonical absolute path
reported by the query and its resolved trusted regular-file target must
both be equal to the exact generated LuaHBTeX format path under the
installed release's `texmf-var/web2c/luahbtex` directory. The preexisting
trusted ancestry, ownership, installed-release boundary, file and
readability requirements still apply. A malformed, empty or multiple
path result is not accepted. An alternate alias or alternate engine
format is not accepted even if it exists in the installed release.

The command does not retry with a different engine, fall back to
unqualified lookup, regenerate a format, substitute a cached file, or
modify the installation. The controlled environment continues to set
`MKTEXFMT=0`. The existing package and font queries, generated system
font-map check, shell-escape setting check and all subsequent functional
success requirements remain mandatory. The structural verifier and
unchanged-tree comparison are unchanged.

## 4. RI-DD-43 — Actionable fail-closed command diagnostics

The existing functional command supervision is retained. Commands run
with an explicit ordered argument vector, a controlled environment,
closed standard input, combined standard output and error, a new
process session, an execution deadline, and an output limit. A nonzero
exit, timeout, excess output, interruption or residual process group
cannot establish command success. The existing cleanup procedure
remains in force.

The correction centralizes reporting of command failures. It includes:

- The failure reason (including nonzero exit status when available).
- The complete ordered argument vector as a JSON-encoded array,
  including the executable path.
- The last 4,000 bytes of captured combined stdout/stderr, decoded
  as UTF-8 with replacement for invalid bytes and JSON-escaped.
- An explicit empty output string when no output was captured.

The same diagnostic structure is applied to handled launch and
execution failures, command deadline and output-limit failures,
residual process groups and handled process-group cleanup failures.
JSON escaping renders control characters in the argument vector and
captured output without emitting them directly to the terminal.
The environment is not dumped. The captured child output is not a
secret-redaction mechanism; the verifier continues to use its existing
restricted invocation environment.

This changes the failure reporting, not the definition of a successful
functional command. A failure does not become permission to skip a
query, continue qualification or repair the installed tree. The local
development fixture tests and the Denali fixture run are not evidence
that all possible operating-system launch or cleanup errors have
occurred in an actual container.

## 5. Regression qualification

The complete 305 previously accepted assertion labels and their order
are preserved. The new harness also checks them against both the
accepted structural correction and the actual continuation's recorded
fixture regression.

| Assertion range | Scope | Denali result |
| --- | --- | ---: |
| 1–305 | Previously accepted RI-I07c regressions | 305/305 passed |
| 306–318 | RI-DD-42 | 13/13 passed |
| 319–328 | RI-DD-43 | 10/10 passed |
| 1–328 | Combined sequential fixture qualification | 328/328 passed |

RI-DD-42 covers a complete functional fixture with the exact engine
lookup, silent query failure, an existing alternate engine format,
alias spelling even when resolving to the correct format, foreign and
noncanonical path results, absent and multiple path results, and
substitute invocations with the engine, program or format selector
missing or incorrect.

RI-DD-43 covers nonzero exit and complete ordered arguments, empty
output, captured combined output, escaped child-output control
characters, bounded tail retention, absent executable, timeout with
captured output, excess output, residual process groups and omission
of an environment dump.

The complete TAP result is in the sealed run record. The fixtures
use synthetic installed trees and executable substitutes. No real
TeX invocation, actual installation, Docker operation or privileged
execution was performed by this supplementary qualification.
The private fixture workspaces were removed.

The supplied Denali transcript reports the following:

- Candidate archive, candidate manifest, all seven candidate files
  and Bash syntax validated.
- Historical and renewed manifests, structural continuation and
  sealed Kpathsea diagnostics verified.
- Exact accepted Git inputs and candidate functional diffs verified.
- All 305 accepted assertion labels and order retained.
- 328 sequential fixture assertions passed.
- Exact renewed actual installation transcript interpreted identically;
  the historical bootstrap identity remained rejected.
- Historical and renewed evidence, diagnostic logs, controlled inputs,
  native host executable identities, absent native installation prefix
  and Git baseline unchanged.

## 6. Read-only actual installation evidence replay

The accepted structural verifier and corrected functional verifier
parsed the same unchanged renewed actual installation transcript and
status record under the established host-fixture evidence policy.
The controller required equality of the complete parsed evidence
objects and these exact observations:

| Observation | Value |
| --- | --- |
| Repository | `https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet` |
| Selected packages | 5,339 |
| Selected-package manifest SHA-256 | `783b2403c40d9a90f25f8285b6a686e83c1e7913deddc32b54ebc0b9c3f80e4f` |
| Installation transcript SHA-256 | `179a09397fdec7d29305fb051d187f07470da9569140be990477fbe7c427c953` |
| Selected installed bytes | 5,007,253,504 |
| Required capacity (bytes) | 6,081,740,800 |
| Available capacity (bytes) | 1,416,899,694,592 |

Both continued to reject the original historical RI-I07d evidence at
the expected bootstrap-baseline identity check. No historical evidence
was modified or reclassified.

The replay qualifies the interpretation of the existing installation
evidence; it does not execute the corrected functional verifier against
the actual installed tree. The previously recorded actual structural
pass is retained as evidence of that earlier continuation, not a new
actual verification pass with the corrected verifier.

## 7. Controlled artifact identities

| Path relative to openshell/codex/image/ | Accepted SHA-256 | Corrected SHA-256 |
| --- | --- | --- |
| `verify-texlive-installation.py` | `fba9c6d02bd7ddbda4fbfba989e20aa1b63fb7ed0a6641936622bd3f22ea4f65` | `6715825a80b5b0cd736e23a2800b8def504a721b0140109833de91397239b694` |
| `tests/test-texlive-installation-verification.py` | `a170473a91c4f5e1c91e905e3e45b42eab961b1535e3fc79ab346afe5b048d21` | `2aeb033fbfccc18c794f0d37a12effa9cc58ce4e2d60e25e82604b7c2fc07afd` |

The controller also revalidated the historical renewed installation's
embedded original verifier identity
`9cdcd0d572ea0f95ad2632aff8a719ca210d1f4c5e60bde5b4b0c97204b1721c`
against its original baseline rather than replacing that historical
identity with the current corrected source digest.

All evidence paths below are relative to
`Qualification/TeX-Live/2026/RI-I07/` in the Boomaga-IPP project.

| Artifact or record | SHA-256 |
| --- | --- |
| `RI-I07c-functional-correction/texlive-RI-I07c-functional-correction.zip` (to preserve) | `266999e6be8b03be19e11282cc5d7cd4661c940c9d55b70e07188a55ade365fd` |
| Candidate `SHA256SUMS` (to preserve) | `fb6d2ae5d28c73c1d33e5c71d76ac294c6a660cc8d78d7cd9191a24bef679e29` |
| `RI-I07c-functional-correction/run.sqfirod5/EVIDENCE.sha256` | `7810ea7b78296b6bfd8adb784331c34660df826d65e40d52800ff4a3ec0921e3` |
| `RI-I07d/renewed/run.aboxr0jq/verification-runtime.log` | `cc704bd46e035024aa5dd3d004d6f3918babe6243a86516272b584620a8fbc8f` |
| `RI-I07d/renewed/diagnostics/bipp-texlive-RI-I07d-kpathsea.GvuUaPac.log` | `634156919e26e1b4148044ec57e1a7e8c09dd86f3cf52059abe841d10ffde09a` |

The controller revalidated all nine historical and renewed evidence
manifests and their entries:

| Run directory | Evidence manifest SHA-256 |
| --- | --- |
| RI-I07d/run.0terczci | `b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c` |
| RI-I07d/continuations/run.2g0yc5q3 | `68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75` |
| RI-I07c-correction/run.sgu1ia_q | `69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434` |
| RI-I07d/continuations/run.3r6ws1i5 | `1269590a31452b47d6bf3f7367f42ab265ffac470c121f51455c165bdc4c0787` |
| RI-upstream-20261219/container-preflight/run.xh3JZwpE | `72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047` |
| RI-I07c-maintenance/run.y4o0hwhs | `5b23da670bf4fedbc498696529379330f4119b40ba62dc74e7f7f6fb53bb4814` |
| RI-I07d/renewed/run.67t84g6q | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| RI-I07c-structural-correction/run.c7451u3d | `0bd0943348d7d35528a34a4a6362b8e79e0ed49e48c66a1db3e3c2e9c6a322cb` |
| RI-I07d/renewed/run.aboxr0jq | `80f7bbcd97ac7b10ee6b06ac9edbdba310e5a2d089103f75d158661c37956021` |

The original permission diagnostic and the two structural diagnostic
logs were also revalidated:

| Diagnostic filename | SHA-256 |
| --- | --- |
| `bipp-texlive-RI-I07d-permissions.nLJ6Zx9c.log` | `af255d7b0ecfffccb4069f3258713653bc5ffddab6611273552b012bca8a3845` |
| `bipp-texlive-RI-I07d-symlinks.nwdUAn4T.log` | `ce7350cd7af63f9c85b114fe7c2e813ebd6fa2938ce1d2d670e57c11c82be609` |
| `bipp-texlive-RI-I07d-database.3mdPFeQ0.log` | `4afe40dc78c58a1663fec30c676226b19e89a33c5dd299ccee4114c4e718b3f2` |

The final Denali qualification marker is:

```text
PASS: RI-DD-42--43 supplementary functional verifier qualification; 328 regression assertions; renewed evidence replayed unchanged; no Docker, actual installation or real TeX invocation
```

Preserve the exact candidate archive, its seven manifest-listed files,
and the candidate manifest alongside the new sealed run, outside
Git. Retain the earlier sealed records in their original locations.
The new manifest digest is taken from the supplied successful Denali
transcript; the evidence-preservation step must independently verify
it and every referenced file before baseline integration.

## 8. Disposition and follow-on qualification

RI-DD-42 and RI-DD-43 were accepted by the project owner before
implementation. The successful supplementary qualification supports
acceptance of both implementations within the defined scope, followed
by preservation of qualified artifacts and a separate commit containing
only the exact qualified verifier, reusable regression harness and
this supplementary permanent document.

RI-I07d remains open. A separately controlled continuation must
revalidate all retained historical and renewed evidence and resources,
and construct an audited verifier-only overlay of the retained renewed
normalized installation image. Exact parent layer identity and the
single replacement verifier layer must be checked. The independent
verifier must run offline and unprivileged with its existing trust
restrictions, read-only root filesystem, all capabilities dropped,
and private workspace.

Actual verification must repeat all required structural checks, then
complete the corrected Kpathsea queries and all remaining functional
TeX probes, including the existing unchanged-tree checks and required
cleanup. A previous actual structural pass or a successful diagnostic
query is not a substitute for that complete run.

No reinstallation, modification of the existing installation tree,
format regeneration as a repair, restart of a failed container,
unauthorized overlay, or removal of retained resources is authorized
by this supplementary qualification. Retain any failed continuation
for explicit review. Resource cleanup (AI-Q15) remains separately
scoped. Production image activation remains outside this increment.
