# TeX Live Distribution Signing Key

## 1. Purpose

This directory contains the controlled public-key trust anchor used to authenticate the TeX Live distribution installer during construction of the Boomaga-IPP specification development environment.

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

## 4. Controlled File

The repository-controlled public key is:

```text
texlive.gpg
```

The SHA-256 checksum established during qualification is:

```text
2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877  texlive.gpg
```

The file is a binary OpenPGP public-key keyring suitable for use with `gpgv`.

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

## 6. Image Construction Policy

The repository-controlled public key shall be used to authenticate the TeX Live installer checksum document before installer execution.

The installation process shall:

1. Retrieve the installer archive, SHA-512 checksum document, and detached signature using HTTPS with certificate verification enabled.
2. Verify the detached signature using the controlled public-key keyring.
3. Confirm that the signature was produced by an authorized signing key associated with the expected primary key.
4. Verify the installer archive against the authenticated SHA-512 checksum.
5. Terminate upon authentication or integrity verification failure.

The installation process shall not automatically retrieve, replace, or update the controlled public key.

The installation process shall not bypass TLS certificate validation or cryptographic signature verification.

## 7. Trust Anchor Maintenance

The controlled public key shall be reviewed as part of annual TeX Live development environment qualification and whenever a relevant security advisory, signing-key change, or signature verification failure occurs.

The review shall consider:

- Primary key validity.
- Signing subkey validity and expiration.
- Key or subkey revocation.
- Newly authorized signing subkeys.
- Changes to official TeX Live verification procedures.

The signing subkey expiration recorded during the initial qualification is July 13, 2027.

An intentional trust-anchor update requires:

1. Independent confirmation of the updated key information through authoritative TeX Live sources.
2. Retrieval of the updated public key.
3. Verification of the applicable fingerprints and key relationships.
4. Export of the updated public key.
5. Recording of the new public-key file checksum.
6. Successful positive and negative signature verification tests.
7. Updating this provenance and qualification record.
8. Committing the updated trust anchor and documentation to the Git repository.

A change of signing subkey under the existing primary key shall be distinguished from replacement of the primary trust anchor.

## 8. Limitations

A repository-controlled public-key keyring does not automatically receive revocation notices, expiration extensions, or newly authorized signing subkeys.

Periodic review and controlled updates are therefore required.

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
