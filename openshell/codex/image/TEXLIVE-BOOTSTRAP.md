# Secure TeX Live installer bootstrap

**Qualification:** OSQ-03.4d.1

**Baseline:** TeX Live 2026

**Technical qualification date:** 2026-12-17

**Status:** Denali qualification passed; pending acceptance and Git baseline commit.

## 1. Purpose and scope

`install-texlive.sh` authenticates and prepares an upstream TeX Live installer, applies the controlled security patch, and checks the resulting Perl modules. It does not execute `install-tl`, validate the repository release year, or install TeX Live. The prepared tree is disposable. Repository validation and unattended installation belong to OSQ-03.4d.2; installed toolchain inventory and verification belong to OSQ-03.4d.3. Target container qualification remains outstanding.

## 2. Security architecture

Trust is established by the SHA-256-pinned public keyring `keys/texlive.gpg` and the exact primary/signing fingerprint pairs in `keys/texlive-authorized-signers.conf`. See `keys/README.md` and `patches/README.md` for the associated policy and patch qualification. The approved pair at qualification is:

- Primary: `C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC`
- Signing: `D8F2F86057A857E42A88106A4CE1877E19438C70`

GnuPG runs in a private home with automatic key retrieval/import disabled. The isolated keyring is not assigned Web of Trust ownertrust; a good signature with undefined trust is expected, but is insufficient without the authorized fingerprint pair. The script requires successful GnuPG verification and at least one authorized VALIDSIG, rejects all unauthorized VALIDSIG pairs and explicit bad, missing, expired or revoked signature/key statuses. The signed checksum must name only the expected archive. Archive integrity is verified before parsing or extraction. No insecure transport fallback is permitted.

## 3. Implementation and operation

From the repository root:

```bash
openshell/codex/image/install-texlive.sh --prepare-only 2026 \
    https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

The script accepts exactly three arguments, only `--prepare-only`, year 2026 and a restricted HTTPS repository URL. It requires Bash, curl, gpg, gpgconf, git, Perl, Python (3.12+ recommended for the tar data filter), sha256sum, sha512sum, mktemp, rm, dirname and mkdir. A trusted system TLS CA store is required. Curl 8.4 or newer is required for the qualified streaming size-limit behavior; the script does not enforce a minimum version itself. The regression harness additionally uses OpenSSL and local loopback HTTPS services.

Sequence:

1. Validate arguments, utilities and readable controlled files; verify the keyring pin.
2. Create a private temporary workspace under `/tmp`, set umask 077, isolate HOME and GNUPGHOME, and unset selected GnuPG/TeX Live overrides.
3. Download the archive, checksum and detached signature using HTTPS-only curl (including redirects), disabling curl configuration files. Apply download limits and check actual downloaded sizes.
4. Import the controlled keyring, verify the signature and authorized signer pair, parse the authenticated checksum, and verify SHA-512.
5. Inspect archive members incrementally, validate paths, types, root and limits, then extract with Python's data filter. Require the installer entrypoint.
6. Verify pristine module digests, run `git apply --check`, apply the controlled patch, verify patched digests and run Perl syntax checks.
7. Report preparation status; terminate isolated GnuPG components with `gpgconf --homedir ... --kill all` and remove the workspace on EXIT. SIGINT and SIGTERM produce exit statuses 130 and 143. Cleanup failures are reported, preserve an existing nonzero status, and turn an otherwise successful exit into failure.

**The exit status is authoritative.** The preparation PASS message precedes EXIT cleanup and can appear even if cleanup subsequently fails. No prepared tree is retained on successful completion.

## 4. Resource and archive controls

| Resource | Inclusive maximum |
|---|---:|
| Compressed archive | 32 MiB (33554432 bytes) |
| Checksum document | 64 KiB (65536 bytes) |
| Detached signature | 64 KiB (65536 bytes) |
| Individual logical member | 16 MiB (16777216 bytes) |
| Cumulative declared member sizes | 128 MiB (134217728 bytes) |
| Logical archive members | 1024 |

Only regular-file and directory members are accepted; directory sizes must be zero. Absolute paths, parent traversal, duplicate normalized paths, conflicting member types, regular-file ancestors, links and special files are rejected. A single root beginning `install-tl-` is required. Extraction follows complete logical member validation. Limits are configuration-controlled in the script and reviewed at annual release qualification.

## 5. Configuration identification

SHA-256 of the final qualified source files, relative to `openshell/codex/image/`:

```text
2ec2050897b62df2b8829ad4284f85227a33b8576ed03e9b1a42a8ef84828927  install-texlive.sh
ba28865d8d295419fdf59dcde9a94f0a58dd8b09c1966de6bf5a81ce44843a7a  tests/test-texlive-bootstrap.py
2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877  keys/texlive.gpg
```

| Module under `tlpkg/TeXLive/` | Pristine SHA-256 | Patched SHA-256 |
|---|---|---|
| TLCrypto.pm | `70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c` | `0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd` |
| TLConfig.pm | `78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b` | `ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e` |

The keyring baseline was committed in `1ac7986`; the security patch and signer policy baseline in `e39176c`. The bootstrap commit is pending. `texlive.profile.in` is excluded from this increment.

## 6. Reference fixture

The December 13, 2026 UTC installer is retained outside Git under `~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/install-tl-20261213/`. The three original artifacts were preserved byte-for-byte with mode 0444. Read-only permissions are not immutability; retain independent backups.

```text
1778ab1648f5e65c08c564b5af85c265e0905e6fb6ccdd02b48c83f6135c4d1a  install-tl-unx.tar.gz
8c7d1fa6d5c4410b2f5069b1354d735a1c2fb297b6109936d8cd62b84040d879  install-tl-unx.tar.gz.sha512
e104e50129247a4b32f6bf5fb235bd84079bd57c0c7a62ff72c18e571ab693cf  install-tl-unx.tar.gz.sha512.asc
```

Archive SHA-512: `07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe`.

Inventory: 5276585 compressed bytes, 98 logical members (84 files, 14 directories including root), 12661544 regular-file bytes, largest member 2606592 bytes, zero duplicate normalized paths. Checksum and signature sizes: 152 and 488 bytes.

## 7. Fixture reconstruction and regression

BS-Q08.13 independently verified all three archived SHA-256 digests, the keyring pin, the OpenPGP signature and authorized pair, the signed SHA-512, and the pristine module digests. It then ran the 61-case harness successfully from a fresh extracted tree. The archived reconstruction log records the authentication evidence. To repeat fresh authentication, use an isolated HOME/GNUPGHOME, import only the pinned keyring with `gpg --no-options --batch --no-auto-key-retrieve --no-auto-key-import --import`, verify the detached signature with the same options and `--status-fd 1 --verify`, and apply the exact signer/status and checksum parsing policy in the production script before extraction. Kill isolated GnuPG components before removing the workspace. Do not override expiry or revocation checks to make historical authentication succeed.

Routine regression uses continuity with the previously authenticated fixture, not fresh OpenPGP authentication. From the repository root:

```bash
(
    set -euo pipefail
    umask 077
    image="$PWD/openshell/codex/image"
    fixture="$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/install-tl-20261213"
    work=$(mktemp -d /tmp/bipp-texlive-regression.XXXXXXXX)
    log=$(mktemp /tmp/bipp-texlive-regression.XXXXXXXX.log)
    cleanup() {
        local rc=$?
        trap - EXIT
        rm -rf -- "$work" || { if (( rc == 0 )); then rc=1; fi; }
        exit "$rc"
    }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    printf 'Qualification log: %s\n' "$log"
    (
        set -euo pipefail
        cd "$fixture"
        sha256sum --check <<'SUMS'
1778ab1648f5e65c08c564b5af85c265e0905e6fb6ccdd02b48c83f6135c4d1a  install-tl-unx.tar.gz
8c7d1fa6d5c4410b2f5069b1354d735a1c2fb297b6109936d8cd62b84040d879  install-tl-unx.tar.gz.sha512
e104e50129247a4b32f6bf5fb235bd84079bd57c0c7a62ff72c18e571ab693cf  install-tl-unx.tar.gz.sha512.asc
SUMS
        python3 - "$fixture/install-tl-unx.tar.gz" "$work" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], 'r:gz') as archive:
    archive.extractall(sys.argv[2], filter='data')
PY
        python3 "$image/tests/test-texlive-bootstrap.py" \
            --pristine-tree "$work/install-tl-20261213"
        ps -u "$(id -u)" -o pid,etime,args | grep '[g]pg-agent' || true
    ) 2>&1 | tee "$log"
)
```

The harness uses disposable copies, synthetic signing keys and local TLS fixtures. The embedded keyring pin is substituted only in the disposable fixture script; production files are unchanged. The synthetic installer entrypoint is a sentinel, not an executable installation workflow. Expected result: 67 successful cases, `1..67`, exit zero. Verify cleanup and compare agent inventories. The extraction procedure above is for the exact pinned archive only, not arbitrary untrusted input.

## 8. Bootstrap acceptance requirements

| ID | Requirement summary | Evidence |
|---|---|---|
| BS-01 | Validate year and HTTPS URL | Q01 |
| BS-02 | Check prerequisites and controlled security files | Q03, Q08 |
| BS-03 | Isolate working state | Q07 |
| BS-04 | HTTPS transport including redirects | Q04, Q08 |
| BS-05 | Authenticate checksum document | Q02, Q03 |
| BS-06 | Require authorized signer pair | Q02, Q03 |
| BS-07 | Reject expired/revoked credentials and signatures | Q03 |
| BS-08 | Verify SHA-512 before extraction | Q02, Q03 |
| BS-09 | Validate and extract archive | Q05, Q08 |
| BS-10 | Check and apply controlled patch | Q02, Q06 |
| BS-11 | Validate patched Perl modules | Q02, Q06 |
| BS-12 | Propagate failures; do not execute installer | Q01–Q08 |
| BS-13 | Clean isolated state | Q07, Q08 |
| BS-14 | Report provenance and diagnostics | Q02, Q08 |

These are requirement summaries, not a replacement for the detailed qualification procedures.

## 9. Qualification results

Host: Denali, Arch Linux x86-64. Bash 5.3.20, curl 8.24.0, OpenSSL 4.1.1, GnuPG/gpgconf 2.4.9, libgcrypt 1.12.5, Python 3.14.10, Perl 5.44.0, Git 2.56.1.

| Group | Scope | Result |
|---|---|---|
| BS-Q01 | Syntax and invocation (earlier baseline) | 6/6 PASS |
| BS-Q02 | Final actual upstream preparation | 16/16 acceptance criteria PASS |
| BS-Q03 | Cryptographic authentication | 19/19 PASS |
| BS-Q04 | TLS and transport | 6/6 PASS |
| BS-Q05 | Archive validation | 10/10 PASS |
| BS-Q06 | Patch and module compatibility | 6/6 PASS |
| BS-Q07 | Cleanup, isolation, signals | 8/8 PASS |
| BS-Q08 | Additional automated hardening | 18/18 PASS |
| BS-Q08.13 | Authenticated fixture reconstruction | PASS (separate operation) |

Final automated total: 67/67. Earlier security patch qualification: 104 Perl assertions, 20 downloader checks, 18 crypto integration cases, totaling 142/142; not part of the 67-case total. The original six Q01 checks were not all repeated against the final candidate; final Bash syntax and new prerequisite tests passed. No observed final regression failures.

Q08 coverage: .01 duplicate paths; .02 conflicting types; .03 regular-file ancestor; .04 archive download limit; .05 checksum limit; .06 signature limit; .07 individual member limit; .08 cumulative limit; .09 count limit; .10 targeted GnuPG cleanup; .11 missing gpgconf; .12 missing mkdir; .13 separate reconstruction; .14 streaming download limit; .15 exact individual size; .16 exact cumulative size; .17 exact member count; .18a cleanup failure after success; .18b cleanup failure preserves original failure. The cleanup failure injection delegates real gpgconf before returning failure; it does not simulate a genuinely stuck agent. Expected fixture-server disconnect traceback observed in earlier runs was eliminated in the final run.

Final BS-Q02 used the Princeton repository in section 3, installer `install-tl-20261216`, signature December 16 UTC, SHA-512 `f6280c4969bc50358cdab642fc65d263d928d11d58f35f401889497a57c84708abb0dc69e74bda6e918342e8dc627f05df9502237ea208dc081b153fa8a3b511`. Both source digests, keyring, signer authorization, archive checksum, pristine and patched module checks, Perl syntax and cleanup passed. The only observed agent before and after was supervised PID 4175. No installer execution occurred. Successful completion was reported; numeric shell status was not separately printed.

### Preserved evidence

Local directory: `~/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/OSQ-03.4d.1/`. Copies were compared byte-for-byte with original logs and set to mode 0444.

```text
6f2e95ed330a3464df7af305f906dd5ee24747047eb917b57df205377031bf24  bipp-texlive-BS-Q08.l4Ohro9V.log
3cb1467a7597182091a1835c58d273759817e109c624c1eeeb06f98e68f32d16  bipp-texlive-BS-Q08-reconstruct.4YGyZESe.log
1868330dc4168235e0437c326adad6713402a5efdc40d23422c0c44040147c9a  bipp-texlive-BS-Q08-final.PXcpP6cJ.log
c8dc7a40fbb951064f060e3598cec5d4d4b6c3bb01a34d1bd1c62ffa781d286a  bipp-texlive-BS-Q02-final.STlsOQha.log
```

Run `sha256sum --check` with these records from the evidence directory to verify continuity. Earlier qualification logs are not included in this four-log archive; the final regression supersedes earlier automated runs. The December 16 upstream archive was not retained as a separate fixture.

## 10. Final review findings

| Finding | Disposition |
|---|---|
| AR-01 Duplicate normalized paths | Resolved; Q08.01 |
| AR-02 Type conflicts and regular-file ancestors | Resolved; Q08.02–03 |
| AR-03 Resource limits | Resolved within logical archive/download scope; Q08.04–09, .14–17 |
| AR-04 Isolated GnuPG lifecycle | Resolved within tested scope; Q08.10, .18a–b and observed process inventories |
| AR-05 Missing prerequisites | Resolved; Q08.11–12 |
| AR-06 Uncatchable termination | Accepted limitation |
| AR-07 Durable reference fixture | Qualified; Q08.13 and final regression |

## 11. Operational limitations

- The qualification is on Denali, not the target Ubuntu container. Requalify with target tool versions and dependencies.
- Logical archive member limits do not bound all decompression, PAX metadata, parser memory, CPU or disk overhead. Exact download-size acceptance and all possible transport encodings were not independently tested.
- A trusted execution environment is assumed. The script does not sanitize every environment variable or system configuration; it is not a sandbox for hostile local execution.
- Static keyring verification cannot discover unknown later revocations. Authentication does not establish freshness or prevent replay of a compatible signed installer. Historical authentication can fail after key expiration or revocation.
- SIGKILL, power loss and system failure can prevent cleanup. Inspect and remove abandoned workspaces only after confirming they are not active. Do not kill the normal user GnuPG agent.
- Perl syntax checks can execute compile-time code; the authenticated upstream code and controlled patch are trusted. No installer entrypoint is executed.
- Full repository/package integrity enforcement, year validation, unattended installation, installed inventory, and frozen full-installation reproducibility are outside this increment.

## 12. Maintenance and configuration control

Review the trust anchor, authorized pairs, resource limits, patch compatibility and target dependency versions annually before qualifying a new TeX Live release, and upon relevant security advisories or signature/compatibility failures. Independently verify any key changes; do not automatically retrieve replacement keys or relax authentication. If pristine module digests change, stop and review upstream changes, rebase the patch as needed, update controlled digests only after review, and repeat patch and bootstrap qualification. Preserve the authenticated fixture and evidence with hashes and independent backups. Re-run the complete regression and actual upstream preparation after changes. Record candidate digests, environment, results and deviations before acceptance. Commit the script, harness and this record together; keep the unqualified installation profile outside this commit.
