# Boomaga-IPP Codex sandbox image

This directory defines the custom image and OpenShell policy for the
persistent Boomaga-IPP Codex sandbox. RI-I08a introduces a controlled
production-candidate construction path. Acceptance of the source does not
activate a new image.

## Requirements

- Qualified standalone OpenShell CLI 0.1.11 and local Docker gateway.
- Existing GitHub provider named `github-BIPP` and working gateway callbacks.
- Clean accepted `main` matching `origin/main` on Denali; local Docker access.
- The exact locally qualified base image and existing rollback image.
- At least 30 GiB available on the Docker storage filesystem, plus the
  authenticated installer’s selected-package capacity gate.

## Image construction

The Dockerfile builds a foundation from the exact qualified base digest,
installs explicitly selected Codex and Rust versions and native development
libraries, and provisions the unchanged qualified TeX Live installation
controls. No TeX Live installation takes place in a Dockerfile RUN.

The full-build entry point below is for a **future explicitly authorized**
production construction; it must not be run during RI-I08b source qualification
or as a substitute for the separately reviewed retained-foundation continuation:

```bash
./openshell/codex/image/build-image.sh --codex-version VERSION --rust-version VERSION \
    --installer-source-dir /absolute/path/to/qualified/capture \
    --repository-checkpoint-dir /absolute/path/to/private/checkpoint
```

Replace both VERSION values with explicitly approved numeric releases.
There is no default version, tag or build-on-launch behavior.

RI-DD-53–55: the three authenticated installer-source files are preserved
outside Git. The production control manifest identifies their exact SHA-256
digests under `installer-source/` in the private build context, not paths
to create in the repository. Supply the sealed capture directory explicitly.
The controller verifies and privately snapshots those files; the bootstrap
independently verifies the snapshots, authorized signature, SHA-512 archive
identity and every source integrity checkpoint. Neither controlled runtime
mode fetches installer-source files from the live repository. Ordinary-user
`--prepare-only` remains a distinct source-maintenance diagnostic only; its
network fetch never invokes normal installation and never grants repository
authorization.

RI-DD-57–58: `repository-authorization.json` is an independent release-specific
authorization inventory. Frozen source or a valid signature alone never
authorizes mirror use. The seventh qualified patch routes strict repository
transfers through the bounded direct-HTTPS policy helper (no redirects,
fallback, proxies, persistent downloads or prefetch). The host approves a single
authenticated metadata observation using a synchronized clock and a persistent
monotonic revision/signature checkpoint. That floor is outside Git and Docker,
explicitly initialized from sealed accepted historical evidence with
`production/repository-checkpoint.py initialize-accepted-floor`. Initialization
must be separately authorized; it never replaces an existing state.

The controller durably advances the checkpoint before publishing a per-run
observation. The exact canonical observation is hashed into the **runtime**
control manifest, not the static Git manifest. The bootstrap privately snapshots
the authorization and observation; the policy helper rechecks freshness,
signed-object identities and authenticated database identity before package
selection and at the installation gate. The host and independent offline
verifier reconcile the recorded identity with the provisioned observation.
No ordinary installation is allowed when the checkpoint is absent, the
endpoint is withdrawn, freshness is not established, or authenticated
metadata differs from the approved run observation. Repo rollover requires
a fresh controlled observation, never fallback or state rollback.

The production controller exports committed source bytes into a private
context, checks the exact base and rollback identities, builds a uniquely
named foundation, runs the authenticated unattended installer in a dedicated
restricted container, and validates the original installation evidence.
A stopped-container snapshot is normalized by metadata only; a distinct
candidate tag is produced, with exactly the snapshot's filesystem layers.

An isolated ordinary-user container verifies the installed tree offline using
the accepted RI-I07c verifier and RI-DD-44–45 execution guard. The additional
production verifier checks all ten specification font identities, resolved
font paths, public TeX commands and the development toolchain. Its writable
workspace is private temporary storage; no persistent filesystem changes are
accepted.

The controller records sealed evidence under
`Qualification/TeX-Live/2026/RI-I08/run.*`, outside Git. On either success or
failure the dedicated Docker resources are retained for explicitly scoped
review and subsequent disposition. No candidate is promoted by this command;
the existing qualified tag, `latest`, host installation and normal sandbox
are not changed. The pinned base and TeX controls are exact; APT repository
content, signed live TeX package inventory and external build inputs remain
time-dependent. Actual build and runtime evidence are required.

## Sandbox creation and reuse

Normally launch through `bipp-codex-start.sh`. The launcher uses the
qualified standalone CLI and normal sandbox `bipp-codex-011`.
It resumes an existing sandbox, or creates one from the exact local image
identity recorded in `production/approved-image.lock`. The lock initially
retains the existing qualified September 2026 rollback image. It does not
refer to a mutable candidate or `latest`.

Explicit fresh recreation uses that same lock, checks the existing checkout
before deleting, and does not build an image. The sandbox's persistent main
process remains `sleep infinity`; exiting Codex leaves the sandbox available.
The repository is cloned into `/sandbox/BIPP`, not copied into the image.

## Repository safety

For an existing checkout, the launcher updates only when:

- `git status --porcelain` is empty; and
- the current `HEAD` is an ancestor of `origin/main`.

If the checkout is dirty, locally ahead, or diverged, the launcher preserves it
and reports the condition instead of resetting, cleaning, or overwriting it.

Before deleting an existing sandbox, `--fresh` additionally verifies that its
work is represented in `origin/main`:

```bash
create-bipp-sandbox.sh --fresh
```

Use the destructive override only after independently preserving the work:

```bash
create-bipp-sandbox.sh --force-fresh
```

## Policy

`bipp-project-policy.yaml` supplies the filesystem and network policy attached
when the sandbox is created. It permits the binaries and endpoints required for
Codex, GitHub Git and REST operations, npm, Rust tooling, Ubuntu packages, and
the Boomaga-IPP build.

Changing the stored YAML file does not automatically change a running
sandbox's effective policy. Apply the revised policy through the host-side
OpenShell policy commands or perform a safe fresh rebuild.

## Verification and activation

`BIPP_VERIFY=1 ./openshell/codex/create-bipp-sandbox.sh` exercises the currently
approved image in the reserved verification sandbox. It performs the
existing Git, Codex, Rust, native-library and cargo check smoke tests, retains
the sandbox for review, and refuses to replace an existing verification
sandbox. It does not build or promote a candidate.

RI-I08b requires actual authenticated installation and independent offline
verification of the new production candidate. RI-I08c separately requires
actual OpenShell-policy acceptance, including the real specification build
workflow (SRS and UIS), and explicitly authorized activation and rollback
handling. The current lock and normal sandbox are preserved throughout
source qualification and candidate verification. Passing a synthetic
regression, a Docker image build, or the legacy smoke test alone cannot
authorize activation.

## Troubleshooting

### Policy fetch fails during provisioning

Inspect the sandbox container log. If it reports that it cannot connect to the
OpenShell server, verify that `host.openshell.internal` resolves to the Docker
network's gateway address and that the gateway's port 8080 is published on that
specific address. Binding only to host loopback is insufficient for sandbox
callbacks.

Do not expose an unauthenticated gateway on every host interface merely to fix
the callback path. Retain the loopback binding and add only the required Docker
gateway-address binding.

### Sandbox fails after a gateway or container restart

OpenShell provides `sandbox stop` and `sandbox start`. The local gateway
uses non-expiring gateway-minted sandbox JWTs so a restarted supervisor can
authenticate again.

If a sandbox cannot be started or inspected, preserve its checkout before
using `--force-fresh`.

### Dockerfile changes do not appear

A normal launch resumes the existing sandbox. Candidate construction,
qualification, acceptance and activation are distinct operations. Only after
explicit activation may a fresh recreation use the newly accepted lock.
The image helper deliberately disables Docker's build cache.

### Git update is skipped

Review the warning and inspect the checkout inside the sandbox. Commit and push
valid work before retrying. The launcher intentionally does not clean files,
reset branches, rebase commits, or resolve divergence automatically.

## Additional documentation

`CONTEXT.md` contains design history, implementation notes, and lessons learned
while developing the image. It is reference material for future maintenance
and for assistants modifying the environment.
