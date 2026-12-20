# TeX Live RI-I07d — Execution-policy qualification

**Qualification:** RI-DD-44 and RI-DD-45 (supplementary RI-I07d;
OSQ-03.4d.1 repository-integrity implementation)

**Baseline:** TeX Live 2026; reviewed upstream installer content
20261219 and six accepted installer security patches.

**Qualification record date:** 2026-12-20 (conversation date)

**Status:** Denali runtime execution-policy qualification and actual
independent offline installed-tree structural and functional verification
passed. Qualification evidence and both continuation archives preserved.
Pending project owner acceptance of this supplementary record.
AI-Q15 resource cleanup remains explicitly deferred; RI-I07d is not yet
closed. Production image activation is outside this scope.

## 1. Purpose and scope

This record supplements the accepted RI-I07c independent verification
documentation, including its installation-gate evidence, evidence identity,
structural and functional corrections. It is to be included in the eventual
RI-I07d actual installation qualification baseline; it does not replace
historical records.

The starting and ending Git baseline for this continuation is
`30f0fd859d6e481f14124f526c7b13e0a0eea77d` (Correct and qualify TeX Live
functional verification). The local main and origin/main references and
working tree were verified unchanged during qualification and subsequent
evidence preservation.

The renewed authenticated unattended installation was performed in
`RI-I07d/renewed/run.67t84g6q`, against preceding accepted baseline
`8e53a0a2288d012d9915a679261324fb27ec9b09`. It installed 5,339 selected
packages. The original installation transcript and evidence identities
were retained without alteration; updating the independent verifier did
not retroactively change the provenance of the installation.

The scope of RI-DD-44 and RI-DD-45 is the dedicated offline verification
container and its qualification controller. No changes were made to the
accepted bootstrap, trust anchors, security patches, installation profile,
destination validation, package integrity controls, installed-tree
verifier or its regression harness. No production Dockerfile changes or
new production activation policy are accepted by this record.

The qualification controller, guard, regression harness and runners are
retained outside Git within their exact candidate archives, together with
the historical and successful qualification records. This supplementary
Markdown document is proposed for the eventual qualification documentation
baseline under `openshell/codex/image/`. No Git commit or cleanup is
authorized merely by preparing this record.

## 2. Actual diagnostic basis

The renewed installation passed the accepted package integrity and
installation-completion controls. Subsequent independent verification in
`RI-I07d/renewed/run.ak271s68` passed structural verification, installed
Kpathsea resolution, and installed LuaLaTeX and tlmgr version checks.
It then failed during bibliography processing: the installed Biber
executable attempted to execute its extracted custom Perl interpreter in
its private temporary cache, and received errno 13 (EACCES).
The Biber command exited 255; the independent verifier exited 1.

Controlled startup diagnostics were conducted against the same audited
functional-verifier image in separate unprivileged offline containers.
The sealed diagnostic directory is:

`RI-I07d/renewed/diagnostics/biber-execution.Jbge62HY`

| Control | Effective /tmp execution policy | Temporary binary | Biber startup |
| --- | --- | --- | --- |
| Negative control | noexec | errno 13 | Exit 255, custom interpreter EACCES |
| Positive control | Explicit exec | Exit 0 | Exit 0, Biber 2.24 |

Both controls retained read-only root filesystems and removed their
private workspaces. Their persistent filesystem diffs were empty. The
prior failed verifier was not restarted or modified. These controls
identified the effective execution restriction, rather than demonstrating
a missing or corrupted installed Biber package.

The diagnostic manifest SHA-256 is
`228d65f53ea7f91df13f80ca50ff2a538dd00fae3632147ee91759d92bcf6877`.
The failed functional continuation manifest SHA-256 is
`734abd6d41108af96bddf0294c15119245ec9b7f300cdde085fe230e9a0b5cfb`.
Its verification runtime log SHA-256 is
`1176e60116c992d0382cee1d570d1c17bf57fbc49576155f647b9e3ef4c01db5`.

## 3. RI-DD-44 — Explicit executable temporary storage

The accepted dedicated verification runtime configuration specifies:

```text
rw,exec,nosuid,nodev,size=2147483648,mode=1777
```

for its private /tmp tmpfs. This permits execution of temporary binaries
required by the installed Biber self-extracting runtime. It is a narrowly
scoped defense-in-depth relaxation from the observed noexec restriction,
not a general relaxation of the installation or container security policy.

The controller retains the existing restricted invocation and checks the
exact container configuration before start and after exit. In particular:

- UID and GID 65534; no privileged execution.
- Read-only root filesystem; no network; no host bind mounts or devices.
- All Linux capabilities dropped; no-new-privileges retained.
- Private namespaces, no restart policy or active image healthcheck, and
  existing process supervision and timeout controls.
- A single dedicated bounded tmpfs at /tmp, with nosuid and nodev retained.
- No change to the native host's filesystem or mount configuration.

Execution permission is not granted by altering installed file modes or
by bypassing a failing functional check. No installation, image rebuild,
overlay update, or restart of an old container is performed.

## 4. RI-DD-45 — Effective runtime execution-policy verification

The manifest-controlled Python guard is passed inline through the existing
controlled /usr/bin/env -i invocation using Python -I -B. A distinct
controller module instance supplies the new runtime arguments and
temporary mount configuration, leaving the historical controller unchanged.

The guard requires:

1. The expected Linux x86_64 platform, exact argument boundary and real,
   effective and saved UID/GID 65534.
2. Loopback-only network interfaces, read-only root filesystem, zero
   inherited, permitted, effective, bounding and ambient capabilities,
   no-new-privileges and active seccomp filtering.
3. Exactly one /tmp mount whose root is / and whose type and source are
   tmpfs, with effective rw, nosuid and nodev, no noexec, no shared/master
   propagation, and the required 2 GiB size. The mountinfo and statvfs
   observations must agree. The mount must be a root-owned directory
   with mode 1777.
4. Actual successful execution of a copy of the trusted root-owned base
   /usr/bin/true binary in a private mode-0700 workspace. The probe is
   directly executed with a controlled environment and ten-second timeout;
   zero exit, empty output and workspace removal are mandatory.
5. Exact root ownership, mode 0644, regular-file identity and SHA-256 of
   the unchanged installed-tree verification script in the audited image.
   The guard then uses execve to invoke the independent verifier in the
   same container with the exact evidence directory and clean environment.

Guard rejection is fatal. There is no fallback command, elevated
execution, retry with weakened constraints, or separate container that
could report an unrelated policy result. The independent verifier still
must complete every structural and functional test, remove its workspace
and verify that the installed inventory is unchanged.

Mount IDs and device numbers in kernel mountinfo are observational
identifiers, not cross-run invariants.

## 5. Initial continuation failure and R2 correction

The original execution-policy continuation, `RI-I07d/renewed/run.57ff8lje`,
failed closed at AI-Q01 before any new Docker resource was created.
Its sealed record contains the original candidate manifest, baseline,
native-before record, runtime guard, qualification log and an empty
resource ID/tag inventory.

Read-only comparison of the sealed Biber diagnostic records and current
live inspections identified one difference between creation and exit in
both historical diagnostic containers: HostConfig.OomKillDisable was JSON
false at creation and JSON null after exit.

The prior failed verifier matched its archived diagnostic observation and
current live inspection. Each diagnostic exited record also matched its
current live inspection. All other fields included in the create-to-exit
comparisons matched.

The R2 qualification controller accepts only the exact false-to-null
transition in this field for those two pinned historical diagnostic
creation/exit pairs. It requires all other compared identity,
configuration, restart-count and HostConfig fields to match exactly,
including their JSON types. True, missing, reversed or other values are
rejected. No exception is applied to exited-to-live comparisons.
Stopped-state checks, isolation checks, empty filesystem-diff checks and
sealed diagnostic transcript checks remain mandatory.

This corrects an overstrict lifecycle metadata comparison, not a runtime
OOM-control or security-policy defect. Neither the underlying container
configuration nor the RI-DD-44–45 runtime guard was modified.

R2 additionally pins and verifies the complete six-file failed run
inventory, original manifest, unchanged runtime guard, baseline, native
identity, failure markers and empty resource ID/tag inventory. It retains
the earlier failure manifest in the new successful evidence record and
rechecks it before launch and on completion. No previous evidence was
rewritten or resumed.

## 6. Local and Denali regression qualification

| Suite | Denali sequential assertions passed |
| --- | ---: |
| Original renewed qualification controls | 180 |
| Accepted independent installed-tree verifier | 328 |
| Functional continuation controls | 132 |
| Execution-policy continuation R2 controls | 178 |
| **Total** | **818** |

The original 133 execution-policy regression cases were retained in order,
with 45 new cases covering the R2 lifecycle comparison, exact live-resource
comparison and preservation of the failed-run evidence. Local development
qualification also passed all 818 assertions. A local fixture modeled
base-probe root ownership because the development environment maps base
file ownership differently; the probe still performed real local
copy/execution/cleanup. The actual Denali guard used unmodified real
metadata checks without mocking.

On Denali, the runner checked the preceding 180-, 328- and 132-case suite
labels and order and all 328 accepted independent-verifier regression
labels. The preservation procedure independently checked the complete
sequential TAP records and exactly one matching plan per suite, with no
failed assertions. This is separate from, and does not substitute for,
the actual Docker execution and functional verification below.

## 7. Actual offline installed-tree qualification

The successful continuation is `RI-I07d/renewed/run.mtug_xzw`.
AI-Q10 revalidated and reused the existing audited 19-layer
functional-verifier image (exact 18-layer normalized parent plus one
prior audited functional-verifier-only layer):

```text
sha256:30c59b1900abc3e25cc234878e454b30483b0e953c3c5a46c8059fa16bb658b2
openshell/bipp-texlive-ri-i07d-renewed-functional:ak271s68
```

Its prior image audit, accepted verifier identity and historical resource
states were checked. AI-Q11 created one new isolated verifier container:

```text
78657c56b37fa300632ac33c99bf58bcc2d61352f6b01eb348585679d8facc2c
bipp-ri-i07d-renewed-67t84g6q-execution-mtug_xzw
```

All resource identities were checked before start. The new container
was not attached to the retained installation network; network mode
remained none. No new image or network was created.

The actual effective mount observation was:

```text
1665 1655 0:319 / /tmp rw,nosuid,nodev,relatime - tmpfs tmpfs rw,size=2097152k,inode64
```

The ordered runtime preflight markers were:

```text
PASS: RI-DD-45 effective private tmpfs rw,exec,nosuid,nodev; 2147483648 bytes; mode 1777
PASS: RI-DD-45 trusted temporary binary executed; private probe workspace removed
PASS: RI-DD-45 launching unchanged independent verifier SHA-256 6715825a80b5b0cd736e23a2800b8def504a721b0140109833de91397239b694
```

The independent verifier checked the original authenticated installation
transcript, package manifest and installed database and profile identities.

| Actual observation | Qualified result |
| --- | --- |
| Authenticated selected package identity | 5,339 packages |
| Supplemental scheme relocation records | 9 |
| Recorded payload paths | 188,361 |
| Installed inventory entries | 203,088 |
| Optional manual-page alias | One exact authorized alias; documentation excluded, target absent |
| Independent structural verification | PASS |
| Installed Kpathsea resolution | PASS |
| Installed LuaLaTeX and tlmgr versions | PASS |
| Bibliography, index and glossary processing | PASS |
| LuaLaTeX, fontspec, latexmk and PDF content | PASS |
| Functional workspace removed; inventory unchanged | PASS |
| Docker attached exit status | 0 |
| Actual container exit status | 0 |
| Persistent verification container diff | Empty |

The accepted supplemental scheme records, distinct from the selected
package identity, were scheme-basic, scheme-context, scheme-full,
scheme-gust, scheme-infraonly, scheme-medium, scheme-minimal,
scheme-small and scheme-tetex. The authorized optional alias was
`bin/x86_64-linux/man -> ../../texmf-dist/doc/man`, recorded owner
`texlive-scripts.x86_64-linux`.

| Identity | SHA-256 |
| --- | --- |
| Original installation transcript | `179a09397fdec7d29305fb051d187f07470da9569140be990477fbe7c427c953` |
| Selected-package manifest | `783b2403c40d9a90f25f8285b6a686e83c1e7913deddc32b54ebc0b9c3f80e4f` |
| Persisted database | `026529072d35a17c864711e88ee9b355bb0d3a660060dde5373a167c90f45456` |
| Persisted profile | `f5596e8d506c8545a3d67799f0e69e3b78d7c3e2587662bf525afcd4306bfe83` |
| Supplemental scheme structural identity | `ded05d27a6a1ac1a6de385ee6409719e394564759878739fe02aa61cc9a1d20d` |
| Installed inventory metadata | `a055b9e4dc382860332638a2606c900526f94097ee9d0a95f18b91305d1eec27` |

The installed inventory metadata digest is identical to that observed in
the preceding functional continuation. This digest represents inventory
metadata as defined by the accepted independent verifier; it is not a
cryptographic hash of the contents of every installed file.

The actual terminal independent verification marker was:

```text
PASS: independent TeX Live 2026 installed-tree verification completed
```

The controlling qualification log confirmed:

```text
PASS: RI-I07d execution-policy continuation; retained actual installation independently verified offline; RI-DD-44--45 effective runtime policy qualified; no installation or image rebuild; all resources retained
```

## 8. Host, evidence and resource preservation

The continuation revalidated the historical, renewed and
structural-continuation resources, previously failed functional verifier,
audited overlay and both Biber diagnostic containers. The independent
preservation procedure verified byte-identical before/after JSON records
for each of the following groups:

- native;
- historical;
- renewed;
- structural-continuation;
- functional-and-diagnostic.

The successful verifier's persistent filesystem diff was empty.
The original and renewed installation evidence remained unchanged.
The host native executable identities, absent native installation
prefix and clean accepted Git baseline were preserved (AI-Q16).

No historical container was restarted, and no installer was invoked.
The successful continuation retained its stopped verification container
for later scoped AI-Q15 cleanup. The resource inventory in this run
records that container only, with no new image tags and the retained
network name as historical context. This is not an inventory of the
entire RI-I07d qualification resource set.

## 9. Permanent qualification evidence identities

All paths below are relative to
`$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/`
on Denali. They identify preserved evidence outside Git.

| Evidence or artifact | SHA-256 |
| --- | --- |
| RI-I07d/renewed/run.67t84g6q/EVIDENCE.sha256 | `980423715dabae65f5e5b0699edb5fd5e925ec71918fe234b18a0ca24f9ac656` |
| RI-I07d/renewed/run.aboxr0jq/EVIDENCE.sha256 | `80f7bbcd97ac7b10ee6b06ac9edbdba310e5a2d089103f75d158661c37956021` |
| RI-I07d/renewed/run.ak271s68/EVIDENCE.sha256 | `734abd6d41108af96bddf0294c15119245ec9b7f300cdde085fe230e9a0b5cfb` |
| RI-I07d/renewed/diagnostics/biber-execution.Jbge62HY/EVIDENCE.sha256 | `228d65f53ea7f91df13f80ca50ff2a538dd00fae3632147ee91759d92bcf6877` |
| RI-I07d/renewed/run.57ff8lje/EVIDENCE.sha256 | `0b9385ad172856557d9c6413fd7fbd919ec451206c9def8958cfaa3a60ff9a87` |
| RI-I07d/renewed/run.mtug_xzw/EVIDENCE.sha256 | `5de0c34f323065d6fbdacc74b8406fcc70fc87edd3db718235da59c0f0284a94` |
| RI-I07d/renewed/run.mtug_xzw/qualification.log | `eeb0d4b8500fee3019b93b7fdc2cdbba789388bc5124bc63b8c054e07cae7ccb` |
| RI-I07d/renewed/run.mtug_xzw/verification-runtime.log | `d2af441ed2518496422bd1a2cdde1751383305114d64d504f2b26f18144d2c5b` |
| RI-I07d/renewed/run.mtug_xzw/verification-observations.json | `9cb05b3bf39779d04416f9cedad4ea53eab2bccc43953e9dbb8532fec13994ed` |
| RI-I07d/renewed/execution-policy/texlive-RI-I07d-execution-policy-continuation.zip | `fc9c38c2ec9c6b86cd63420892eb58273bda815eb492ec2699d1747066af1d95` |
| RI-I07d/renewed/execution-policy/texlive-RI-I07d-execution-policy-continuation-r2.zip | `c15ecbfd8c7dfdfcf3c47e9b4e86b29a77471d75cdec308bd86b925001b4bb8a` |

The original and R2 candidate internal SHA256SUMS digests are respectively
`babb9d2dc276210b110a99b0bfd4ca5b2a3c19af1c6b45acfa2609d45ab97652` and
`a3638b29b5d65c5f56ad0e332f6781d629ea7190b6dfc86766d312ee86e9d051`.
The successful run's CONTINUATION.sha256 was verified byte-identical to
the R2 candidate manifest.

Selected exact artifact identities within the preserved R2 archive:

| Artifact | SHA-256 |
| --- | --- |
| continue-texlive-RI-I07d-execution-policy.py | `8382db594a5974959e51a2ba0d8ab3b9761f83c9afd2847f20ed35a3d041997c` |
| runtime-execution-policy.py | `011ae63f1d7982f68223d6393c558ad08bd27adef621f90df23c551328029b84` |
| test-continue-texlive-RI-I07d-execution-policy.py | `9c021afef5f0da7b7a3558895959bcf5700d2a89f47454f6953d8a4c9ffe7973` |
| qualify-texlive-RI-I07d-execution-policy-continuation.sh | `2faecf8b61ed26cc4e7e59aa6f8ce7074fe8cfde329b878f25cb0a9bd1384a4a` |
| Embedded texlive-RI-I07d-functional-continuation.zip | `a5abf45db45eac620a1ca8ff88f8ffdf353abe072c6af056569f0bcee3885d4a` |
| Accepted independent verifier (unchanged, in image) | `6715825a80b5b0cd736e23a2800b8def504a721b0140109833de91397239b694` |
| Accepted independent verifier regression harness (unchanged) | `2aeb033fbfccc18c794f0d37a12effa9cc58ce4e2d60e25e82604b7c2fc07afd` |

The subsequent evidence-preservation procedure verified the full successful
and original failed manifests, all archived candidate bytes, unchanged
guard digest, TAP counts, before/after records, empty container diff and
clean Git baseline. Both original and R2 archives were copied without
replacement of existing files and verified against the download copies;
their preserved mode is 0444. The successful preservation marker was:

```text
PASS: RI-DD-44--45 and successful RI-I07d verification evidence preserved
```

These Denali observations and recorded digests are taken from the
user-supplied qualification and preservation transcripts. The remote
documentation author did not independently access the Denali filesystem
or Docker daemon.

## 10. Qualification disposition and recommended closure boundary

RI-DD-44 and RI-DD-45 passed within their defined actual runtime scope.
The renewed authenticated, unattended TeX Live 2026 installation has
passed independent actual offline structural and functional verification
(AI-Q12–14), including Biber and the complete document-processing test
suite. AI-Q01, AI-Q10 and AI-Q11 passed in the R2 continuation, and
AI-Q16 preservation passed. The scope of the preceding successful
installation objectives AI-Q02–09 is unchanged.

The remaining open RI-I07d objective is AI-Q15. All run-scoped resources
are deliberately retained until explicit owner review and authorization
of a distinct, exact cleanup inventory. No resource deletion is
authorized here. The inventory must be derived from the complete sealed
historical evidence and current read-only Docker observations, with
dependencies, ownership and unrelated-resource protections established.

After AI-Q15 has been qualified, the consolidated
`TEXLIVE-RI-I07d-ACTUAL-INSTALLATION-QUALIFICATION.md` should document
both the earlier incomplete runs and the successful renewed installation,
its verification continuations and cleanup outcome, referencing the
supplementary records and immutable evidence. Closure and Git baseline
acceptance remain separate decisions.

Production image activation, build integration, and any production
execution-policy change remain outside this qualification increment.
