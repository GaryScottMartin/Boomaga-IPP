# EB Garamond — Controlled Specification Build Fonts

## 1. Purpose

This directory contains the EB Garamond variable fonts required to reproduce the typography of the Boomaga-IPP Software Requirements Specification (SRS) and User Interface Specification (UIS).

These files are controlled third-party build dependencies of the Boomaga-IPP specification development environment.

The font binaries are retained in the repository to ensure consistent font selection, typography, pagination, and document layout across development environments, including NVIDIA OpenShell sandboxes.

## 2. Font Identification

| Attribute | Value |
|---|---|
| Font family | EB Garamond |
| Version | 1.003 |
| Font format | TrueType variable font |
| Variation axis | Weight (`wght`) |
| Manufacturer | Georg Duffner |
| Designers | Georg Duffner and Octavio Pardo |
| Vendor identifier | `PfEd` |
| Copyright | Copyright 2017 The EB Garamond Project Authors |
| Upstream project | https://github.com/octaviopardo/EBGaramond12 |
| License | SIL Open Font License, Version 1.1 |

## 3. Distribution Provenance

The font binaries were recovered from the original distribution archive acquired on August 10, 2026.

| Attribute | Value |
|---|---|
| Distribution archive | `EB_Garamond.zip` |
| Acquisition date | 2026-08-10 |
| Archived font timestamps | 2026-06-30 |
| Reference installation date | 2026-08-10 |
| Reference development host | Denali |
| Probable distributor | Google Fonts family download service |
| Original download URL | Not established |
| Provenance verification date | 2026-12-13 |

The archive structure, filenames, accompanying documentation, and references to Google Fonts services suggest that the archive originated from the Google Fonts family download service.

The original download URL could not be independently established.

The complete, unmodified distribution archive is retained in the project maintainer's local specification archive:

```text
Specifications/Fonts/EB-Garamond-1.003/EB_Garamond.zip
```

The archive SHA-256 checksum is:

```text
4e61a4b4923b29c540d05a5b710c2e013967914777da6a09ab856485a9dcc631
```

The complete distribution archive is not included in the Git repository because only the two variable font files are required as external specification build dependencies.

## 4. Controlled Files

| Repository filename | Size (bytes) |
|---|---:|
| `EBGaramond_VariableFont_wght.ttf` | 808180 |
| `EBGaramond_Italic_VariableFont_wght.ttf` | 719832 |
| `OFL.txt` | 4491 |
| `README.upstream.txt` | 2418 |

The font filenames have been normalized to match those of the qualified reference installation.

The font binary contents have not been modified.

`OFL.txt` and `README.upstream.txt` are unmodified copies of the documentation accompanying the original distribution archive.

## 5. Integrity Verification

The controlled font binaries have the following SHA-256 checksums:

```text
4bd3007d4483df0767a89b209ef2a94eb2a997546b95553a48db4629a286d9b1  EBGaramond_VariableFont_wght.ttf
45cef0ddc8aabe5cf272b6b0fdd0aadd37717f074fbfb5e3fe445f8403f0a058  EBGaramond_Italic_VariableFont_wght.ttf
```

Both font binaries were verified against the qualified Denali installation using SHA-256 checksums and byte-for-byte comparison.

The repository copies were subsequently verified against the reference checksum manifest:

```text
../../spec-fonts.sha256
```

The accompanying license and upstream README were also verified by byte-for-byte comparison with the files extracted from the original distribution archive.

## 6. Upstream Revision Investigation

The following Google Fonts Git repository revisions were investigated as potential sources of the installed font binaries.

| Date | Git commit | Description |
|---|---|---|
| 2019-10-30 | `8d96f2bad7acced5f10131fe3b6a36f5a9770ac1` | Version 1.000 variable fonts |
| 2021-09-24 | `177c41e760ce7c766ba001e49be72f0367d6b347` | Version 1.001 STAT correction |
| 2026-04-09 | `7f444d17148ab1139de4e41b89f79c0742396f2c` | Version 1.001 update |
| 2026-06-17 | `f8c1d3d6cc75e30d77130bdcbfbff27e3b6233fe` | Version 1.003 update |

Neither variable font matched any of these revisions.

A subsequent comparison using FontTools established that the installed fonts and the June 17, 2026, Google Fonts Git repository fonts shared the same internal version identifier, copyright, manufacturer, designer, and licensing information.

However, differences were identified in numerous OpenType tables, including:

- `glyf` — glyph outlines.
- `gvar` — glyph variations.
- `GPOS` — glyph positioning.
- `GSUB` — glyph substitution.
- `HVAR` — horizontal metric variations.
- `hmtx` — horizontal metrics.
- `cmap` — character mappings.

Consequently, the alternative font binaries cannot be assumed to be typographically equivalent to the qualified reference fonts.

The original distribution archive was subsequently recovered, and both archived variable fonts were verified to be identical to the installed reference fonts.

## 7. Configuration Management Policy

The font binaries in this directory are controlled build inputs, not generated artifacts.

The repository-controlled copies are the authoritative source of the two external variable fonts for construction of the OpenShell specification development image.

Image construction shall verify both font binaries against the reference checksum manifest before installation.

A checksum mismatch shall terminate image construction with an informative diagnostic.

The fonts shall not be automatically downloaded, replaced, modified, or upgraded during image construction or normal specification compilation.

The remaining fonts required by the specifications are supplied by the TeX Live distribution and are verified separately against the reference checksum manifest.

## 8. Font Upgrade Procedure

A change to either controlled font binary constitutes a change to the specification build environment.

An intentional font upgrade requires:

1. Identification of the replacement font distribution and its provenance.
2. Verification of the applicable copyright and licensing terms.
3. Preservation of the original replacement distribution archive.
4. Recording of the replacement font checksums.
5. Updating the controlled font files and accompanying documentation.
6. Rebuilding both specifications using the authoritative specification build system.
7. Verification of document content, font selection, character rendering, pagination, and layout.
8. Documentation and acceptance of any resulting differences.
9. Updating the reference checksum manifest and applicable development environment qualification records.

The replacement fonts shall not become the qualified reference baseline until the applicable verification activities have been completed.

## 9. Licensing

The EB Garamond font software is distributed under the SIL Open Font License, Version 1.1.

The original copyright notice and complete license are provided in `OFL.txt`.

The fonts retain their original license independently of the license applicable to Boomaga-IPP software and documentation.

Redistribution of the fonts in a development environment image shall include the applicable copyright notice and license.

Additional information is available at:

- https://openfontlicense.org
- https://github.com/octaviopardo/EBGaramond12

## 10. Qualification Record

This font baseline was established on December 13, 2026, during the OpenShell/Codex Specification Development Environment Qualification.

Associated qualification activities:

- OSQ-03.3a — Font reference manifest.
- OSQ-03.3c — Font provenance investigation.
- OSQ-03.3d — Font licensing and technical comparison.
- OSQ-03.4a — Controlled font asset preparation.
- OSQ-03.4b — Font provenance and configuration management.

The unresolved original distribution URL does not prevent reproducible installation because the exact required font binaries and their accompanying license are preserved as repository-controlled build inputs.
