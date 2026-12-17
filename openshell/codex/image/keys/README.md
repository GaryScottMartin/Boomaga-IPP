# TeX Live Distribution Signing Key and Signer Authorization

## 1. Purpose

This directory contains the controlled public-key trust anchor and explicit signer authorization policy used to authenticate the TeX Live distribution installer and repository metadata during construction of the Boomaga-IPP specification development environment.

The public key is maintained as a repository-controlled security dependency.

Its inclusion eliminates the need to retrieve public keys from external keyservers during normal image construction.

## 2. Key Identification

| Attribute | Value |
|---|---|
| Key owner | TeX Live Distribution |
| Email | `tex-live@tug.org` |
| Primary key algorithm | RSA 2048 |
| Primary key creation date | 2016-03-19 |
| Primary key expiration | None reported |
| Primary key ID | `0D5E5D9106BAB6BC` |
| Primary key fingerprint | `C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC` |
| Signing subkey algorithm | RSA 2048 |
| Signing subkey creation date | 2016-03-19 |
| Signing subkey expiration | 2027-07-13 |
| Signing subkey ID | `4CE1877E19438C70` |
| Signing subkey fingerprint | `D8F2F86057A857E42A88106A4CE1877E19438C70` |
| Encryption subkey fingerprint | `E7070364AF1C09752D8BF97172A5E8C1B001980F` |

The encryption subkey is retained as part of the exported public key but is not used by the Boomaga-IPP installation verification process.

## 3. Provenance

The primary key and signing subkey fingerprints were independently established from the official TeX Users Group (TUG) verification documentation:

https://tug.org/texlive/verify.html

The public key was subsequently retrieved from the Ubuntu public keyserver:

```text
hkps://keyserver.ubuntu.com
```

The complete primary key fingerprint was used for key retrieval.

The key was imported into an isolated GnuPG keyring, and both the primary key and signing subkey fingerprints were verified against the official TUG documentation.

The public key was exported using the GnuPG `export-minimal` option to remove unnecessary third-party certifications.

No private key material is included.

## 4. Controlled Files

The repository-controlled public key is:

```text
texlive.gpg
```

The SHA-256 checksum established during qualification is:

```text
2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877  texlive.gpg
```

The file is a binary OpenPGP public-key keyring suitable for use with `gpgv`.

### Authorized signer manifest

`texlive-authorized-signers.conf` is a separate repository-controlled security dependency. It authorizes exact primary-key and actual signing-key fingerprint pairs. Importing a public key does not authorize every signing subkey associated with that key.

The current authorized pair is:

```text
C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70
```

Each data line contains two uppercase 40-character hexadecimal fingerprints, primary first and actual signing key second, separated by spaces or tabs. Blank lines and full-line comments beginning with `#` are permitted. Multiple authorized pairs may be listed to support a controlled transition. Missing, empty or malformed manifests are rejected in strict mode. Authorization of the primary key itself as a signer would require an explicit pair with the same fingerprint in both columns; it is not currently authorized.

The patched installer obtains the manifest path from `BIPP_TEXLIVE_AUTHORIZED_SIGNERS` and requires `BIPP_TEXLIVE_REQUIRE_VERIFICATION=1` for enforcement. Every `VALIDSIG` record must identify an authorized pair. See [patch documentation](../patches/README.md).

## 5. Qualification Record

The public key was qualified on December 13, 2026, on the Denali reference development host.

### Reference installer

| Attribute | Value |
|---|---|
| TeX Live release | 2026 |
| Installer archive | `install-tl-unx.tar.gz` |
| Installer repository | Princeton University CTAN mirror |
| Signature date (UTC) | 2026-12-13 |
| Signature digest algorithm | SHA-512 |
| Verification utility | GnuPG `gpgv` 2.4.9 |
| Cryptographic library | libgcrypt 1.12.5 |

The installer repository used during qualification was:

```text
https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
```

The authenticated installer archive SHA-512 checksum was:

```text
07115a75dbcf510c0fc4b994f96ea72d83cdd427e5f5b1762be93611790613ac88b79f611dbcbf1855d6dfe105cb70e374272d4b4a7b5519a9caf8d88f2f22fe
```

This checksum identifies the installer used during qualification.

It does not establish a permanent checksum for subsequent installer revisions.

### Verification results

| Verification activity | Result |
|---|---|
| Independent primary key fingerprint verification | PASS |
| Independent signing subkey fingerprint verification | PASS |
| Installer checksum signature verification using `gpg` | PASS |
| Installer archive SHA-512 verification | PASS |
| Exported public key verification | PASS |
| Independent signature verification using `gpgv` | PASS |
| Expected `GOODSIG` status | PASS |
| Expected `VALIDSIG` status | PASS |
| Modified checksum document rejection | PASS |

The negative verification test appended an intentional modification to a temporary copy of the signed checksum document.

The verification utility correctly rejected the modified document and reported a bad signature.

### Repository authentication qualification

On December 15, 2026 UTC, the patched installer successfully authenticated actual TeX Live 2026 repository metadata from the Princeton mirror (RI-01) using the controlled public key and authorized signer pair in isolated GnuPG state. The no-installation invocation completed successfully; package installation was not performed.

The cryptographic integration regression passed all 18 cases, including known unauthorized keys, incorrect signer fingerprints, missing/empty/malformed manifests, multiple authorized pairs, actual signing subkeys, unauthorized sibling subkeys and expired signatures. These tests use temporary fixture keys; RI-01 exercises the production trust anchor. The complete security qualification record is in [patches/README.md](../patches/README.md).

## 6. Image Construction Policy

The repository-controlled public key shall be used to authenticate the TeX Live installer checksum document before installer execution.

The installation process shall:

1. Retrieve the installer archive, SHA-512 checksum document, and detached signature using HTTPS with certificate verification enabled.
2. Verify the detached signature using the controlled public-key keyring.
3. Confirm that every accepted signature identifies an exact authorized primary/signing fingerprint pair in the controlled manifest, and reject expired signatures, expired keys and known revoked keys.
4. Verify the installer archive against the authenticated SHA-512 checksum.
5. Terminate upon authentication or integrity verification failure.

The installation process shall use isolated verification state, without automatic key retrieval or import. It shall not automatically retrieve, replace, or update the controlled public key or signer authorization manifest.

After bootstrap authentication, the installer security patch shall be applied and strict verification enabled before repository metadata is accepted. Repository verification shall use the same controlled trust anchor and authorization policy. HTTPS-only transport, including redirects, shall be enforced for bootstrap and repository downloads.

A successful `gpgv` exit status alone is not sufficient to establish the complete BIPP policy: the production bootstrap must additionally enforce exact signer authorization and expiry/revocation checks using appropriate GnuPG status information and verification behavior. This production bootstrap integration remains to be implemented and qualified; the initial `gpgv` qualification above is retained as historical evidence.

The installation process shall not bypass TLS certificate validation or cryptographic signature verification.

## 7. Trust Anchor Maintenance

The controlled public key and signer authorization manifest shall be reviewed as part of annual TeX Live development environment qualification and whenever a relevant security advisory, signing-key change, or signature verification failure occurs.

The review shall consider:

- Primary key validity.
- Signing subkey validity and expiration.
- Key or subkey revocation.
- Newly authorized signing subkeys.
- Changes to official TeX Live verification procedures.

The signing subkey expiration recorded during the initial qualification is July 13, 2027.

An intentional trust-anchor or signer authorization update requires:

1. Independent confirmation of the updated key information through authoritative TeX Live sources.
2. Retrieval of the updated public key.
3. Verification of the applicable fingerprints and key relationships.
4. Export of the updated public key.
5. Recording of the new public-key file checksum.
6. Updating the authorized signer manifest as necessary and successfully repeating positive and negative signature verification, signer authorization and real repository integration tests.
7. Updating this provenance and qualification record.
8. Committing the updated trust anchor, signer manifest and documentation to the Git repository as a coordinated security baseline.

A change of signing subkey under the existing primary key shall be distinguished from replacement of the primary trust anchor.

A newly discovered signing subkey shall not be automatically authorized. Any overlap during a signing-key transition shall be explicitly approved, documented and limited to the necessary transition period. Remove superseded or revoked signer pairs from the active manifest; retain historical records in Git. Review the recorded signing subkey expiration before the planned TeX Live 2027 qualification and before July 13, 2027.

## 8. Limitations

A repository-controlled public-key keyring does not automatically receive revocation notices, expiration extensions, or newly authorized signing subkeys.

Periodic review and controlled updates are therefore required. Revocation rejection is limited to revocation information available to the verifier. The authorization manifest is not a live revocation service. A valid signature also does not establish repository freshness or prevent replay of older authenticated content.

The qualified repository verification patch does not by itself secure the bootstrap download, enforce the production launcher environment, or establish individual package integrity. Those obligations remain part of production installation qualification.

Successful installer authentication does not establish that every subsequent installer revision is functionally equivalent to a previously qualified revision.

Installer authentication and development environment qualification are separate verification activities.

## 9. References

- TeX Live cryptographic verification: https://tug.org/texlive/verify.html
- TeX Live installer documentation: https://tug.org/texlive/doc/install-tl.html
- Ubuntu public keyserver: https://keyserver.ubuntu.com
- GnuPG documentation: https://gnupg.org/documentation/

## 10. Associated Qualification Activities

This trust anchor was established during the OpenShell/Codex Specification Development Environment Qualification.

- OSQ-03.4d — TeX Live installation script preparation.
- TLI-03 — Installer archive integrity verification.
- TLI-13 — Installer authenticity verification.
- TLI-SEC-01–20 — Installer security control qualification (see patch documentation for scope and outstanding work).
- RI-01 — Actual repository authentication without package installation.
