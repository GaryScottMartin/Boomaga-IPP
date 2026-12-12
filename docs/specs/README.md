# Boomaga-IPP Specifications

## 1. Purpose and scope

This directory contains the controlled LaTeX sources and build infrastructure for the Boomaga-IPP (BIPP) Page-oriented Document Processing System (PDPS) specifications:

- Software Requirements Specification (SRS).
- User Interface Specification (UIS).
- Shared system overview, analysis models, glossary, and supporting assets.

GNU Make and Latexmk constitute the authoritative specification build system. Kile is an optional interactive editing environment, not a prerequisite for compilation or verification. The same build commands are intended for developers, Codex sessions, and future automated verification environments.

## 2. Repository organization

Paths below are relative to the repository root. The tree is selective rather than exhaustive.

```text
boomaga-ipp/
├── .gitignore
└── docs/
    ├── specs/
    │   ├── README.md
    │   ├── Makefile
    │   ├── latexmkrc
    │   ├── software-requirement-spec.kilepr
    │   ├── user-interface-spec.kilepr
    │   ├── scripts/
    │   │   └── normalize-synctex.py
    │   ├── srs/
    │   │   ├── Software-Requirements-Spec.tex
    │   │   ├── Software-Requirements-Spec.bib
    │   │   ├── Version.tex
    │   │   └── build/                         # Generated; ignored
    │   ├── uis/
    │   │   ├── User-Interface-Spec.tex
    │   │   ├── User-Interface-Spec.bib
    │   │   ├── Ch05-User-Interface.tex
    │   │   ├── Version.tex
    │   │   └── build/                         # Generated; ignored
    │   └── shared/
    │       ├── Ch02-System-Overview.tex
    │       ├── AppC-Analysis-Models.tex
    │       ├── Glossary.tex
    │       └── images/
    ├── uml/                                  # Authoritative PlantUML sources
    └── test-docs/                            # Software test documents
```

Source filenames are stable and do not incorporate specification version numbers. Each specification has its own master document, bibliography database, version metadata, and isolated build directory. Shared sources are included directly by both master documents; they must not be duplicated into the document-specific directories.

## 3. Build environment

### 3.1 Required tools

The following tools constitute the locally qualified build environment. Versions identify the environment tested on Denali in December 2026; they are not established minimum versions or mandatory version pins.

| Tool | Qualified version | Purpose |
| --- | --- | --- |
| GNU Make | 4.4.1 | Build orchestration |
| Latexmk | 4.87 | Dependency tracking and compilation convergence |
| LuaLaTeX (LuaHBTeX) | 1.24.0, TeX Live 2026 | LaTeX compilation and PDF generation |
| Biber | 2.24 | Bibliography processing |
| MakeGlossaries | 4.7 | Glossary and acronym processing |
| Xindy | 2.5.1 | Glossary indexing |
| latexminted | 0.7.1 | Minted syntax highlighting |
| Python | 3; exact version not recorded | SyncTeX normalization |
| Perl | Supplied by the qualified environment | Latexmk and glossary tooling |

The qualified operating environment is Arch Linux with TeX Live 2026. The `texlive-meta` package was installed during qualification. A minimal distribution-specific package set has not yet been established.

The TeX installation must provide all packages used by the specification sources, including KOMA-Script, fontspec, unicode-math, biblatex, biblatex-apa, glossaries, minted, hyperref, and the other packages loaded by the master documents and shared sources. The source preambles are authoritative for package dependencies.

Minted requires a functioning latexminted installation and its Python dependencies, including Pygments. The qualified latexminted environment reported Pygments 2.19.1; the separately installed system `pygmentize` reported 2.21.0. The system executable is not established as a separate mandatory dependency.

The build succeeds with restricted shell escape in the qualified TeX Live environment. Do not enable unrestricted `--shell-escape` merely to bypass a dependency or configuration problem.

### 3.2 Fonts

The qualified builds used EB Garamond, Garamond Math, Latin Modern, and (for the UIS) Font Awesome 5. In particular, the compilation logs identified both locally installed EB Garamond variable fonts and TeX Live's static EB Garamond bold and bold italic fonts.

The locally installed regular and italic variable fonts were:

```text
/usr/local/share/fonts/e/EBGaramond_VariableFont_wght.ttf
/usr/local/share/fonts/e/EBGaramond_Italic_VariableFont_wght.ttf
```

These paths describe the tested installation, not required installation locations. Equivalent font resolution and typography on other systems have not yet been qualified. Do not silently substitute fonts or assume that a successful compilation establishes identical pagination or appearance.

### 3.3 Optional tools

Kile 2.9.94 and its integrated PDF viewer were used for interactive editing qualification. Okular and the SyncTeX command-line utility are useful for PDF inspection and synchronization diagnostics. Poppler utilities such as `pdfinfo` and `pdftotext` are useful for verification but are not required by the authoritative build recipes.

PlantUML 1.2026.8 and Graphviz 16.1.3 were present in the qualified environment. They support analysis-model maintenance but are not invoked by ordinary specification builds. Zotero is used to maintain bibliographies but is not a build dependency.

## 4. Building the specifications

Run the following commands from `docs/specs/`:

```sh
make                 # Build both specifications incrementally
make srs             # Build the SRS
make uis             # Build the UIS
make verify          # Strictly verify both specifications
make verify-srs      # Strictly verify the SRS
make verify-uis      # Strictly verify the UIS
make check-srs       # Check SRS source-directory artifacts
make check-uis       # Check UIS source-directory artifacts
make clean           # Remove only the isolated build directories
make rebuild         # Preflight, clean, and rebuild both specifications
make help            # Display build-system usage
```

From the repository root, equivalent commands may be issued using `make -C docs/specs`, for example:

```sh
make -C docs/specs verify
```

The document-aware dispatch target is intended primarily for editor integration:

```sh
make document SOURCE=Software-Requirements-Spec.tex
make document SOURCE=User-Interface-Spec.tex
```

`SOURCE` must identify one of the recognized master documents. An included chapter is not itself a valid master-document argument.

The authoritative PDFs are produced at:

```text
srs/build/Software-Requirements-Spec.pdf
uis/build/User-Interface-Spec.pdf
```

The corresponding SyncTeX databases and other generated compilation artifacts reside in the same respective build directories.

### 4.1 Build orchestration and convergence

The Makefile runs Latexmk from the appropriate document-specific source directory, preserving relative LaTeX input paths. Latexmk is invoked with `-norc -r ../latexmkrc` so that repository-controlled configuration is used instead of automatically loaded user or system Latexmk initialization files.

LuaLaTeX is configured for noninteractive compilation, source-line diagnostics, termination on errors, and SyncTeX generation. Latexmk manages Biber, glossary and acronym generation, and repeated compilation until its dependencies converge, with a maximum repeat setting of ten.

Glossary generation uses `makeglossaries -d` with the directory derived from the dependency pathname. This is necessary for reliable Xindy operation with isolated output directories.

A fixed sequence of LuaLaTeX, Biber, and MakeGlossaries invocations is insufficient for these specifications. During qualification, additional bibliography dependencies were discovered as glossary content became available: the SRS citation-key count progressed from 17 to 53 to 55. The build must allow these transitive dependencies to converge rather than assume a predetermined number of passes.

### 4.2 Strict verification

Verification targets use Latexmk's `-Werror -g` options. The forced compilation option is intentional: testing established that `-Werror` alone could return success on a subsequent invocation when an unchanged document containing unresolved references was considered up to date.

Strict verification must return a nonzero status for compilation failures or unresolved references and citations detected by Latexmk. A generated PDF alone does not establish a successful verification. Check the command's exit status.

Strict verification is not a warning-free typesetting requirement. Font substitutions, overfull or underfull boxes, float placement, package-order warnings, and bibliography formatting warnings may remain even when verification succeeds. These must be reviewed separately as part of specification quality and release preparation.

### 4.3 Source-directory artifact protection

The authoritative build system shall detect conflicting source-local compilation artifacts and terminate with an informative diagnostic before initiating compilation. The build system shall not modify or delete such artifacts automatically. (BUILD-12)

The preflight checks detect known master-document auxiliary filenames, including PDFs, bibliography and glossary artifacts, SyncTeX databases, and the `_minted` pathname. Existing files and dangling symbolic links at checked paths are rejected. Aggregate build and verification targets check both source directories before compiling either document. `make rebuild` also checks both before removing existing build directories.

This protection is necessary because Latexmk can resolve a source-local glossary dependency ahead of its intended build-directory counterpart. A residual `.acn` file, for example, can cause MakeGlossaries to operate in the wrong directory.

If a conflict is reported:

1. Stop any legacy or independently running compilation operation.
2. Inspect the reported paths and determine whether the files are obsolete generated artifacts or must be retained.
3. Relocate conflicting artifacts outside the source directories, preserving them if necessary.
4. Run `make check-srs check-uis` and retry the intended build.

Do not indiscriminately delete files from specification source directories. `make clean` intentionally removes only `srs/build/` and `uis/build/`; it does not resolve source-local conflicts.

The preflight is a targeted check for known conflicting artifacts, not an exhaustive filesystem integrity or security scanner.

### 4.4 Build isolation and concurrency

The SRS and UIS maintain separate auxiliary states. Generated authoritative artifacts must not be placed directly alongside the source files.

Make serializes targets within a single invocation using `.NOTPARALLEL`. There is no interprocess locking. Avoid independently initiated authoritative build or cleanup operations that overlap on the same specification. Kile Live Preview uses separate temporary directories and is not an authoritative build.

## 5. SyncTeX normalization

After successful compilation, the Makefile invokes `scripts/normalize-synctex.py` on the corresponding compressed SyncTeX database.

During qualification, LuaLaTeX recorded shared input filenames containing `..` components, such as `srs/../shared/Ch02-System-Overview.tex`. SyncTeX forward lookup using the canonical filename failed even though lookup using the recorded pathname succeeded. This prevented reliable forward synchronization from shared source files in Kile.

The utility normalizes absolute input pathnames lexically, preserving input tags and source-position records. Because changing pathname lengths changes SyncTeX byte offsets, it also recalculates and validates the offset records. It validates the original and reconstructed database, uses atomic file replacement, preserves file permissions, and leaves an already normalized database unchanged. It does not modify the PDF.

The utility requires Python 3 and uses only the standard library. It is executable and is maintained in Git. It can also be invoked directly for diagnostics:

```sh
scripts/normalize-synctex.py srs/build/Software-Requirements-Spec.synctex.gz
```

The implementation supports the tested SyncTeX version 1 format. Unsupported versions, invalid offsets, missing postamble markers, and unreadable or missing databases cause failure rather than intentional replacement of the original file. Do not remove offset validation or replace the utility with a simple text substitution.

Normalization does not resolve Kile's ambiguity when a shared source belongs to multiple open projects, nor does it reconstruct semantic source mappings for externally generated content. Lexical normalization assumes the normal repository directory layout; unusual symlink layouts have not been qualified.

## 6. Optional Kile integration

### 6.1 Project files and operating conventions

Open the appropriate repository-controlled project file from `docs/specs/`:

| Specification | Project file | Master document |
| --- | --- | --- |
| SRS | `software-requirement-spec.kilepr` | `srs/Software-Requirements-Spec.tex` |
| UIS | `user-interface-spec.kilepr` | `uis/User-Interface-Spec.tex` |

Both project files reside at the common specification root so that shared source files are within the project directory hierarchy. Placing project files inside `srs/` or `uis/` caused Live Preview problems with shared sources during testing.

**Open only one BIPP specification project at a time.** Selecting a different project through Show Projects does not reliably change the compilation and synchronization context of an active shared source file. With both projects open, Chapter 2 could remain associated with the SRS even when the UIS project was selected.

The project files establish project membership and master-document selection. They do not install the following user-level Kile tool definitions automatically.

### 6.2 Authoritative compilation tool

Create a Kile tool named `BIPP-Build`, with class Compile, type Process (Run Outside of Kile), source extension `tex`, target extension `pdf`, and menu Compile. The command is `/usr/bin/make` in the qualified environment. The options are:

```text
-C .. document SOURCE='%source'
```

Leave the target filename and relative target directory blank for this tool. The working configuration in `~/.config/kilerc` is:

```ini
[Tool/BIPP-Build/Default]
class=Compile
close=no
command=/usr/bin/make
from=tex
menu=Compile
options=-C .. document SOURCE='%source'
to=pdf
type=Process
```

The tool relies on Kile selecting the correct master document and executing from its directory. Make then dispatches to the corresponding authoritative target. If the tool receives an included chapter instead, the dispatch target rejects it; verify project membership and master-document selection.

### 6.3 PDF viewing and synchronization

For the Document Viewer configurations of `ViewPDF` and `ForwardPDF`, set the relative target directory to `build` (`relDir=build`). This selects the authoritative PDF and SyncTeX database relative to the master document directory.

These settings may affect other Kile projects using the same tool configurations. Preserve existing settings or use separate configurations where necessary.

Use `ViewPDF` to display the correct authoritative PDF before performing inverse synchronization. Forward and inverse synchronization were qualified for master documents, shared Chapter 2, shared Appendix C, and UIS Chapter 5 under the single-project operating convention.

Inverse synchronization from generated glossary entries or Minted listings may open a `.gls` or `.minted` file rather than the original editable source. Do not edit these generated files; edit `Glossary.tex`, the appropriate LaTeX source, or the authoritative listing source instead.

### 6.4 Quick build and view sequence

Create an independent sequence tool named `BIPP-Quick` in the Quick menu. It invokes `BIPP-Build` followed by `ViewPDF`.

```ini
[Tool/BIPP-Quick/Default]
class=Sequence
close=no
menu=Quick
sequence=BIPP-Build,ViewPDF
type=Sequence
```

This is a separate tool, not a configuration of Kile's built-in QuickBuild tool. During qualification, the Kile configuration editor did not reliably retain the Sequence class; editing the configuration file directly with Kile closed resolved the problem.

Use `BIPP-Quick` for the normal authoritative build-and-view workflow. Do not use legacy `LuaQuick`, `LuaQuickGls`, or other direct compilation sequences for these specifications, since they may produce conflicting source-local artifacts and may not achieve dependency convergence.

### 6.5 Live Preview

Live Preview is an independent editing aid. It uses temporary compilation directories and does not replace authoritative compilation or strict verification.

Select the LuaLaTeX Live Preview configuration. The qualified user-level configuration was:

```ini
[Tool/LivePreview-LuaLaTeX/Default]
autoRun=yes
checkForRoot=no
class=LaTeXLivePreview
command=lualatex
from=
jumpToFirstError=yes
options=--synctex=1 --interaction=nonstopmode --output-directory=%dir_target %source
to=pdf
type=Process
```

If Live Preview reports a fontspec error indicating that pdfLaTeX is being used, inspect the actual command in the user configuration rather than relying on the tool name. A stale `pdflatex` override was encountered during qualification.

Disable Live Preview before using `BIPP-Quick` to display the authoritative PDF; Kile's ordinary integrated viewing tool refuses to launch while Live Preview is active. `BIPP-Build` and command-line verification may be used independently of the preview, subject to the concurrency convention above.

### 6.6 User-specific configuration

Back up `~/.config/kilerc` before making changes, and close Kile before editing it directly. Merge the relevant sections rather than replacing the entire file. Do not commit the personal Kile configuration or the `.kile/` session and GUI state directory.

The repository-controlled `.kilepr` files are portable project definitions; user-level tool settings remain local. Automatic installation of those settings is outside the current build-system scope.

## 7. Specification maintenance

### 7.1 Shared sources

Maintain shared Chapter 2 and Appendix C primarily while working in the SRS project. The next UIS build automatically incorporates those changes. The shared glossary may be edited in either project.

Shared LaTeX sources must compile correctly in both document contexts. Internal `\ref` and `\nameref` references in shared sources must resolve in both specifications. Avoid unconditional references to labels defined only in one master document. Use explicit document references or bibliographic citations when referring to the other specification.

A reference from shared Chapter 2 to the SRS-only External Interface Requirements section (`sec:EIR`) previously caused an unresolved reference in the UIS. It was corrected by referring to the chapter title explicitly. Cross-document reference packages are not part of the current build architecture.

Ensure that citation keys required by shared content are present in both bibliography databases and that shared glossary definitions remain valid in both contexts.

### 7.2 Bibliography maintenance

The two `.bib` files are controlled source inputs and must be committed to Git. Zotero automatic exports should target the corresponding repository bibliography files. Maintain only the intended export for each database and remove obsolete automatic-export configurations to avoid redundant or stale bibliography files.

Zotero must not be required to build from a Git checkout. Biber operates on the committed bibliography databases. Review bibliography diffs along with other source changes, and verify the affected specifications after an export changes a database.

### 7.3 Source formatting and requirements identifiers

Maintain the current working LaTeX sources using one sentence per input line where practical. Preserve paragraph boundaries and LaTeX constructs; do not mechanically split commands, tables, verbatim content, or other syntax in ways that alter document semantics. This convention improves Git diffs and reviewability. Historical source baselines retain their original formatting where preserved.

For UIS v0.3.x revisions, preserve inherited UIREQ-001 through UIREQ-254 identifiers, assign new requirements beginning at UIREQ-301, and never reuse deleted identifiers. Record added, revised, and deleted identifiers in the existing LaTeX change-log comments. Track specification review work through GitHub Issues and associate corrections with the relevant issue and verification evidence.

### 7.4 Analysis models and images

Maintain authoritative PlantUML sources under `docs/uml/`. The existing diagram-generation workflow is separate from ordinary specification compilation. Generated diagrams and paginated UML listing inputs required by the specifications are currently retained in Git until their generation is fully reproducible and integrated into a controlled workflow.

Retain original editable artwork and required image assets. Do not treat every image or PDF in the repository as a disposable compilation artifact. The specification build must not regenerate UML assets implicitly or alter authoritative sources.

## 8. Verification and change control

Use the following verification policy during development:

| Change | Minimum verification |
| --- | --- |
| SRS-only source or bibliography | `make verify-srs` |
| UIS-only source or bibliography | `make verify-uis` |
| Shared Chapter 2, Appendix C, or Glossary | `make verify` |
| Shared images or analysis-model listings | `make verify` |
| Build infrastructure | `make rebuild` followed by `make verify` |

Run `make verify` before committing specification changes as the recommended standard pre-commit procedure. This is a maintenance convention, not an installed Git hook.

Review Git diffs, including bibliography and shared-source changes. Check whitespace using `git diff --check` and, after staging, `git diff --cached --check`. Verify that generated build products are not staged. Build infrastructure changes should be committed separately from substantive requirements revisions where practical.

For requirements-review issues, successful compilation is necessary but not sufficient for closure. Verify the actual requirement corrections, affected documents and models, and issue-specific acceptance criteria.

### 8.1 Version and release management

Git is the authoritative source history. Annotated tags identify controlled specification baselines; GitHub Issues track changes and their disposition. GitHub Releases distribute published specification PDFs.

Each specification maintains its version, status, and date through its own `Version.tex` (`\DocVersion`, `\DocStatus`, and `\DocDate`). These values are used in the document and PDF metadata. Do not increment the specification version merely because build infrastructure changes.

The `specs-v0.3.0-draft-baseline` tag identifies the normalized working draft established before build-system development. Version 0.3.0 has not yet been released as of the initial qualification. Historical release PDFs remain authoritative for their published content; reconstructed historical source tags have documented asset and glossary limitations.

Generated specification PDFs and auxiliary files are not committed to the source repository. At release milestones, publish verified PDFs as release assets and retain the independent specification archive. Required PDF artwork and software test-document PDFs are distinct from generated specification outputs and may be tracked under the applicable Git exclusion policy.

Release preparation includes strict verification and visual inspection of typography, layout, references, diagrams, and metadata. Release packaging and optional PDF post-processing are not yet automated. Do not post-process an authoritative build PDF in place in a way that invalidates its associated SyncTeX database.

### 8.2 Git exclusions

The repository ignores the isolated build directories, Kile local session state, Python bytecode for the build utility, and applicable LaTeX auxiliary files. The build infrastructure, project definitions, LaTeX sources, bibliographies, and required supporting assets are controlled inputs.

The principal build-specific exclusions are:

```gitignore
/docs/specs/srs/build/
/docs/specs/uis/build/
/docs/specs/.kile/
/docs/specs/scripts/__pycache__/
```

## 9. Qualification status

Initial local functional qualification was completed on Denali on December 12, 2026, using an isolated Git worktree based on the normalized v0.3.0 draft baseline and the subsequent cross-reference corrections.

The tested capabilities include clean and incremental compilation, bibliography and glossary convergence, strict unresolved-reference detection (including repeated verification of unchanged erroneous sources), independent output directories, aggregate preflight protection, SyncTeX offset integrity and idempotence, error handling, Kile project-specific master selection, bidirectional synchronization, and Live Preview isolation.

The final aggregate preflight regression deliberately introduced a UIS `.acn` conflict. `make all`, `make verify`, and `make rebuild` each returned exit status 2 before compilation or cleanup. Both authoritative PDFs and both SyncTeX databases retained their checksums, and the conflicting file remained unchanged. Removing the deliberate conflict restored normal incremental operation.

### 9.1 Reference measurements

| Measurement | SRS | UIS |
| --- | ---: | ---: |
| PDF pages | 84 | 89 |
| PDF bytes | 1,454,956 | 1,634,601 |
| Citation keys | 55 | 55 |
| SyncTeX input paths normalized after forced compilation | 40 | 41 |
| SyncTeX offset records corrected | 31 | 32 |
| SyncTeX offset records validated | 170 | 180 |

| Aggregate operation | Elapsed time |
| --- | ---: |
| Clean rebuild during SyncTeX integration qualification | 85.526 s |
| Final strict verification | 16.874 s |
| Final incremental recovery build | 0.367 s |

These are observed reference measurements for the tested draft and environment, not normative performance requirements, fixed acceptance thresholds, or expected values for future specification revisions. Matching file sizes do not establish byte-identical PDFs.

### 9.2 Known limitations and outstanding qualification

- Kile simultaneous-project ambiguity is accepted; operate with one specification project open at a time (KP-11).
- Inverse synchronization into generated glossary and Minted content is accepted (KP-12).
- Live Preview does not guarantee fully converged bibliography and glossary content.
- Independently initiated concurrent authoritative builds are not protected by interprocess locking.
- The expanded `_minted` preflight check has not been separately exercised with a regular file or dangling symbolic link.
- Font and dependency portability beyond the qualified Arch Linux installation remains to be established.
- Fresh-checkout qualification of the committed build infrastructure remains pending at the time of this draft.
- OpenShell/Codex and automated build environment qualification remain pending.
- Reproducible UML asset generation and automated release packaging remain separate development activities.
- Existing nonfatal typesetting, font, and bibliography warnings remain subject to document-quality review.

## 10. Guidance for automated development agents

Use the repository-controlled Makefile rather than constructing an independent LaTeX compilation sequence. Kile and Zotero are not required for authoritative builds.

Before editing, inspect the repository state and the applicable specification sources. Preserve unrelated user changes, shared-source organization, requirement identifiers, and document version metadata. Do not introduce generated artifacts into source directories or commit generated specification PDFs.

After editing, run the applicable verification target; verify both documents whenever shared inputs change. Report command exit status, unresolved references or citations, remaining relevant warnings, and any environmental blockers. Do not claim verification succeeded solely because a PDF exists, and do not suppress errors or change document content merely to make compilation succeed without documenting the correction.

Use the existing build system as the reference implementation when qualifying a new environment. Install or resolve missing dependencies explicitly rather than weakening shell-escape restrictions, bypassing preflight checks, or modifying the build architecture to conceal environmental problems.
