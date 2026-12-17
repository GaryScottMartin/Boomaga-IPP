# Kile Integration for Boomaga-IPP Specifications

**Status:** Accepted as tested, 2026-12-17  
**Qualification platform:** Denali — Arch Linux, KDE Plasma, Kile 2.9.94-3

## 1. Purpose and scope

This document describes the optional Kile development environment for the Boomaga-IPP (BIPP) Software Requirements Specification (SRS) and User Interface Specification (UIS).

GNU Make and latexmk remain the authoritative specification build system. Kile provides editing, compilation invocation, integrated PDF viewing, bidirectional SyncTeX navigation and Live Preview. Kile is not required for command-line or OpenShell builds.

The integration permits ordinary LaTeX documents and BIPP specifications to be developed on the same workstation without changing global tool selections when switching workflows.

## 2. Configuration architecture

Paths in this document are relative to the repository root unless otherwise indicated.

| Component | Location | Responsibility |
| --- | --- | --- |
| Makefile | `docs/specs/Makefile` | Authoritative build entry points and artifact protection |
| latexmk configuration | `docs/specs/latexmkrc` | Compilation and auxiliary processing |
| SyncTeX normalizer | Specification build system (`normalize-synctex.py`) | Normalize authoritative SyncTeX paths and offsets |
| SRS project | `docs/specs/software-requirement-spec.kilepr` | SRS project membership and tool overrides |
| UIS project | `docs/specs/user-interface-spec.kilepr` | UIS project membership and tool overrides |
| Local Kile configuration | `~/.config/kilerc` | Reusable tool definitions and ordinary document defaults |
| Transient Kile state | `.kile/` | Local IDE state, excluded from version control |

The project files are version controlled. The complete workstation `kilerc` is not version controlled; it contains settings unrelated to BIPP.

| Operation | Ordinary documents | BIPP projects |
| --- | --- | --- |
| Standard QuickBuild | LuaLaTeX + ViewPDF | BIPP-Build + ViewPDF |
| Compilation authority | Kile's selected compiler | GNU Make and latexmk |
| PDF and SyncTeX location | Source directory | Document-local `build/` |
| ViewPDF and ForwardPDF | Global viewer settings | Project-specific relative directory |

The authoritative outputs are `docs/specs/srs/build/Software-Requirements-Spec.pdf` and `docs/specs/uis/build/User-Interface-Spec.pdf`, with corresponding `.synctex.gz` files.

## 3. Prerequisites

Install Kile and the specification build toolchain before configuring the integration. The qualified workstation used Kile 2.9.94-3, TeX Live 2026, LuaHBTeX 1.24.0, latexmk 4.87, Biber 2.24, Xindy 2.5.1 and GNU Make 4.4.1. These versions record the tested environment, not independently established minimum requirements.

The commands below use KDE Frameworks 6 utilities `kwriteconfig6` and `kreadconfig6`. The build toolchain and required fonts must already be available. Verify the command-line build independently of Kile.

## 4. Local workstation configuration

Completely exit Kile before editing its configuration. Start and exit Kile once if its configuration has not yet been initialized.

Back up the existing configuration:

```bash
cp -a ~/.config/kilerc \
    ~/.config/kilerc.pre-bipp-$(date +%Y%m%d-%H%M%S)
```

### 4.1. Required custom compilation tool

The following is the qualified tool definition in `kilerc`:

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

Kile invokes this tool from the master document's source directory. Make changes to its parent directory and dispatches the `document` target using the source filename. Do not substitute a direct LuaLaTeX invocation for the authoritative build.

### 4.2. Project-selectable QuickBuild configuration

```ini
[Tool/QuickBuild/BIPP]
class=Sequence
close=no
menu=Quick
sequence=BIPP-Build(Default),ViewPDF(Document Viewer)
type=Sequence
```

This is a configuration of Kile's standard QuickBuild action, not a separate QuickBuild tool. The former `BIPP-Quick` custom tool has been retired.

### 4.3. Installation commands

The following commands install the two definitions and register the custom compilation tool without replacing the entire `kilerc`:

```bash
(
    set -euo pipefail

    write_group() {
        local group="$1" key value
        while IFS='=' read -r key value; do
            kwriteconfig6 --file kilerc --group "$group" \
                --key "$key" "$value"
        done
    }

    write_group 'Tool/BIPP-Build/Default' <<'CONFIG'
class=Compile
close=no
command=/usr/bin/make
from=tex
menu=Compile
options=-C .. document SOURCE='%source'
to=pdf
type=Process
CONFIG

    write_group 'Tool/QuickBuild/BIPP' <<'CONFIG'
class=Sequence
close=no
menu=Quick
sequence=BIPP-Build(Default),ViewPDF(Document Viewer)
type=Sequence
CONFIG

    kwriteconfig6 --file kilerc --group Tools \
        --key BIPP-Build Default
    kwriteconfig6 --file kilerc --group ToolsGUI \
        --key BIPP-Build 'Compile,application-x-executable'
)
```

Use a single slash-containing group argument for Kile tool groups. Multiple `--group` arguments create nested KConfig groups, which are not the same as Kile's literal slash-containing group names.

### 4.4. Ordinary document defaults

The qualified workstation retains these global selections:

```ini
[Tools]
QuickBuild=LuaLaTeX+ViewPDF
ViewPDF=Document Viewer
ForwardPDF=Document Viewer
LuaLaTeX=Default
LuaQuick=Default
```

These are excerpts, not replacement configuration sections. Other ordinary document workflows may be retained if compatible with the project integration.

The qualified global viewer definitions are:

```ini
[Tool/ViewPDF/Document Viewer]
class=View
from=pdf
relDir=
to=pdf
type=DocumentViewer

[Tool/ForwardPDF/Document Viewer]
class=ForwardDVI
from=pdf
relDir=
to=pdf
type=DocumentViewer
```

On a workstation previously configured to put ordinary outputs in `build/`, restore source-directory behavior if desired:

```bash
for tool in ViewPDF ForwardPDF; do
    kwriteconfig6 --file kilerc \
        --group "Tool/$tool/Document Viewer" --key relDir ""
done
for tool in LuaLaTeX LuaQuick; do
    kwriteconfig6 --file kilerc \
        --group "Tool/$tool/Default" --key relDir ""
done
```

Do not globally select `QuickBuild=BIPP` or globally set the standard viewers' relative directory to `build` merely to support BIPP. The project files supply those settings.

## 5. Version-controlled project configuration

Both `.kilepr` files contain the following settings:

```ini
[Tool/ForwardPDF/Document Viewer]
relDir=build

[Tool/ViewPDF/Document Viewer]
relDir=build

[Tools]
ForwardPDF=Document Viewer
MakeIndex=
QuickBuild=BIPP
ViewPDF=Document Viewer
```

These are excerpts from the project files; retain all existing project membership and document settings. No manual changes to these sections are required after checking out the qualified project files.

Source inspection of Kile 2.9.94 (`src/kiletoolmanager.cpp`, `Manager::currentGroup`, `retrieveEntryMap`, `configure`) established that an explicit tool configuration takes precedence over implicit selection. Implicit selection consults the active project, applicable queued tool configuration, then global selection. The selected global definition must exist; Kile subsequently merges the applicable project parameter overrides. The project override group is determined by the project's tool selection, even when the initial global definition was selected explicitly.

This mechanism allows BIPP to reuse the standard PDF viewers rather than maintain duplicate viewer definitions. It also explains why project-specific settings not exposed by the project configuration dialog can work.

## 6. Operating procedure

### 6.1. Authoritative compilation and viewing

1. Open the appropriate SRS or UIS `.kilepr` project.
2. Keep only one BIPP specification project active/open at a time to avoid ambiguity involving shared source files.
3. Disable Live Preview when invoking the authoritative compilation/viewing sequence.
4. Invoke standard QuickBuild to run BIPP-Build and display the resulting PDF. BIPP-Build is also available independently in the compilation menu.
5. Use the standard ViewPDF and forward/inverse search operations for the authoritative PDF.

For ordinary documents, close the BIPP project before invoking ordinary QuickBuild. No global configuration change is required.

Shared chapters and glossary sources are maintained as common sources. Rebuild both specifications after changes affecting both documents. Generated-content synchronization may not map every PDF location to a directly editable source line.

### 6.2. Live Preview

The qualified Live Preview compiler configuration uses:

```ini
[Tool/LivePreview-LuaLaTeX/Default]
command=lualatex
options=--synctex=1 --interaction=nonstopmode --output-directory=%dir_target %source
```

This is a partial definition: preserve the remaining standard Live Preview tool settings.

Perform a full authoritative compilation after opening a BIPP project before enabling Live Preview. This is the established workaround for occasional Kile Live Preview startup crashes.

Live Preview is an editing aid, not an authoritative build. Its output must remain isolated from the authoritative build and must not introduce conflicting source-local artifacts. Disable it before returning to authoritative QuickBuild or independent PDF viewing.

### 6.3. Build failures and artifact protection

The Makefile rejects conflicting source-local compilation artifacts before compiling. It reports the offending paths without automatically deleting or relocating them. Inspect and relocate such artifacts before retrying. Do not indiscriminately delete source-directory files.

A failed BIPP-Build prevents the remaining QuickBuild viewer operation from running. An existing PDF may still be present from a previous successful build; its existence is not evidence of a successful current compilation.

## 7. Verification and qualification

The integration was accepted by the project maintainer on 2026-12-17, following testing on Denali. This qualification is for the local Kile integration, not for the OpenShell image or a different workstation.

| ID | Acceptance criterion | Result |
| --- | --- | --- |
| KILE-01 | Ordinary LuaLaTeX compilation | PASS |
| KILE-02 | Ordinary PDF viewing | PASS |
| KILE-03 | Ordinary forward and inverse search | PASS |
| KILE-04 | SRS and UIS authoritative QuickBuild | PASS |
| KILE-05 | Independent PDF viewing from `build/` | PASS |
| KILE-06 | BIPP forward and inverse search, including included chapters | PASS |
| KILE-07 | Live Preview operation and isolation | Conditional PASS; see Section 8 |
| KILE-08 | Workflow switching without global configuration changes | PASS |
| KILE-09 | Configuration persistence across Kile restarts | PASS |
| KILE-10 | Project overrides retained after project save | PASS |
| KILE-11 | Failed-build handling and recovery | PASS |

**Disposition:** Ten unconditional passes and one conditional pass; integration accepted as tested. All five post-retirement regression checks passed: ordinary letter, SRS and UIS standard QuickBuild; absence of BIPP-Quick from the menu; continued independent availability of BIPP-Build.

The KILE-11 test introduced a marked SRS source-local `.aux` file. The Makefile rejected it, Kile suppressed subsequent viewing, the artifact contents and authoritative PDF/SyncTeX modification timestamps remained unchanged, and standard QuickBuild succeeded after removal of the test artifact. No byte-for-byte output comparison was performed.

The Live Preview isolation test found no matching generated artifacts in the SRS or UIS source directories. An initial Live Preview crash was observed; after BIPP-Build, the preview and subsequent authoritative build succeeded.

### 7.1. Configuration checks

With Kile closed, inspect the installed configuration:

```bash
for group in 'Tool/BIPP-Build/Default' 'Tool/QuickBuild/BIPP'; do
    printf '\n--- %s ---\n' "$group"
    for key in class command options sequence type; do
        printf '%s=' "$key"
        kreadconfig6 --file kilerc --group "$group" --key "$key"
    done
done

for tool in QuickBuild ViewPDF ForwardPDF; do
    printf '%s=' "$tool"
    kreadconfig6 --file kilerc --group Tools --key "$tool"
done

for tool in ViewPDF ForwardPDF; do
    printf '%s relDir=' "$tool"
    kreadconfig6 --file kilerc \
        --group "Tool/$tool/Document Viewer" --key relDir
done
```

From `docs/specs/`, check the project selections and overrides:

```bash
for project in software-requirement-spec.kilepr user-interface-spec.kilepr; do
    printf '\n--- %s ---\n' "$project"
    kreadconfig6 --file "$PWD/$project" --group Tools --key QuickBuild
    for tool in ViewPDF ForwardPDF; do
        kreadconfig6 --file "$PWD/$project" --group Tools --key "$tool"
        kreadconfig6 --file "$PWD/$project" \
            --group "Tool/$tool/Document Viewer" --key relDir
    done
done
```

Expected project values are `BIPP`, followed by `Document Viewer` and `build` for each viewer.

## 8. Known limitations and observations

### 8.1. Empty tool configuration values not persisted (KILE-DEF-04)

Kile 2.9.94's `Manager::saveEntryMap()` in `src/kiletoolmanager.cpp` skips empty values rather than writing or deleting them. Clearing an existing relative-directory value in the GUI can therefore leave the previous value intact. This was confirmed by source inspection and observed configuration behavior.

With Kile closed, use `kwriteconfig6` to write an explicit empty value as shown in Section 4.4. A relative directory of `.` also selects the base directory, but the qualified global configuration uses empty values.

### 8.2. Intermittent Live Preview startup crash (KILE-OBS-01)

The maintainer has occasionally encountered a crash when enabling Live Preview immediately after opening a file, predating the project-specific integration. Running a full compilation before enabling Live Preview is a previously established workaround and was successful during qualification.

The root cause is unknown. No corresponding recent core dump or kernel crash diagnostic was identified during this investigation. No upstream issue search was performed. The incident is not established as a BIPP integration regression. Live Preview remains conditionally qualified; the authoritative build workflow is unaffected in the tested cases.

### 8.3. Other diagnostic observations

The user journal from 2026-12-16 contained the following warnings. The identifiers are local documentation labels, not GitHub or upstream issue numbers.

| ID | Observation | Disposition |
| --- | --- | --- |
| KILE-DEF-01 | Missing `KComboBox::activated(QString)` signal connections | Possible Qt migration issue; investigate upstream if needed |
| KILE-DEF-02 | Spell-check configuration widgets without matching settings | Configuration schema inconsistency; impact not established |
| KILE-DEF-03 | Invalid regular expression containing `\output` in LaTeX diagnostic processing | Potential diagnostic parsing defect; impact not established |
| KILE-OBS-02 | Duplicate document registration warnings on startup | Monitor if recurrent |

SyncTeX warnings concerning the shared Chapter 2 source were also observed near a Kile process termination. Their causal relationship to the Live Preview incident is unestablished. These warnings do not negate the successful functional tests.

No upstream fixes are claimed, and no changes to Kile source code were made for this integration.

## 9. Maintenance and rollback

Recheck the integration after Kile, Qt, KDE Frameworks or specification toolchain upgrades. At minimum, repeat ordinary QuickBuild, both BIPP QuickBuild workflows, independent viewing, bidirectional synchronization, Live Preview isolation and persistence checks. Repeat the deliberate artifact-conflict test if tool sequencing or build failure handling changes.

Keep workstation-specific configuration backups outside the repository. To roll back local settings, close Kile and restore the appropriate saved `kilerc` after preserving the current configuration. Restore matching project configuration from the desired Git revision if necessary; do not discard unrelated project edits. A local configuration rollback alone may leave project selections referring to missing tool definitions.

The command-line build remains available independently of Kile. From `docs/specs/`, use `make srs`, `make uis`, `make all` or `make verify` as appropriate. Do not use Kile-generated source-local artifacts as substitutes for authoritative outputs.

Stage only intended specification configuration and documentation changes when committing this integration. Unrelated OpenShell qualification work must not be included inadvertently.
