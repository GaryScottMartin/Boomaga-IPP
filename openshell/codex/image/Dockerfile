FROM ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e

USER 0:0
WORKDIR /
SHELL ["/bin/sh", "-c"]
ARG CODEX_VERSION
ARG RUST_VERSION

ENV DEBIAN_FRONTEND=noninteractive \
    NPM_CONFIG_UPDATE_NOTIFIER=false

# Install an explicitly selected Codex release.
RUN test -n "$CODEX_VERSION" \
    && HOME=/root npm install --global --prefix /usr/local "@openai/codex@$CODEX_VERSION" \
    && test -x /usr/local/bin/codex \
    && /usr/local/bin/codex --version

# Native build tools and Boomaga-IPP compile-time dependencies.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        git \
        pkgconf \
        libglib2.0-dev \
        libcairo2-dev \
        libpoppler-glib-dev \
        libqpdf-dev \
        libclang-dev \
        bash coreutils diffutils findutils gnupg grep gzip perl procps \
        python3 sed tar util-linux xz-utils fontconfig libcrypt1 poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Keep the immutable Rust installation outside /sandbox.
#
# RUSTUP_HOME contains the installed toolchains.
# RUST_INSTALL_CARGO_HOME contains rustup and its command proxies.
ENV RUSTUP_HOME=/usr/local/lib/rustup \
    RUST_INSTALL_CARGO_HOME=/usr/local/lib/rust-cargo

# Install an explicitly selected Rust release with rustfmt and Clippy.
RUN test -n "$RUST_VERSION" \
    && mkdir -p "$RUSTUP_HOME" "$RUST_INSTALL_CARGO_HOME" \
    && curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs -o /tmp/bipp-rustup.sh \
    && RUSTUP_HOME="$RUSTUP_HOME" \
          CARGO_HOME="$RUST_INSTALL_CARGO_HOME" \
          HOME=/root sh /tmp/bipp-rustup.sh \
            -y \
            --no-modify-path \
            --profile minimal \
            --default-toolchain "$RUST_VERSION" \
            --component rustfmt \
            --component clippy \
    && rm /tmp/bipp-rustup.sh \
    && chmod -R a+rX "$RUSTUP_HOME" "$RUST_INSTALL_CARGO_HOME" \
    && RUSTUP_HOME="$RUSTUP_HOME" \
       CARGO_HOME="$RUST_INSTALL_CARGO_HOME" \
       "$RUST_INSTALL_CARGO_HOME/bin/rustc" --version \
    && RUSTUP_HOME="$RUSTUP_HOME" \
       CARGO_HOME="$RUST_INSTALL_CARGO_HOME" \
       "$RUST_INSTALL_CARGO_HOME/bin/cargo" --version \
    && RUSTUP_HOME="$RUSTUP_HOME" \
       CARGO_HOME="$RUST_INSTALL_CARGO_HOME" \
       "$RUST_INSTALL_CARGO_HOME/bin/rustfmt" --version \
    && RUSTUP_HOME="$RUSTUP_HOME" \
       CARGO_HOME="$RUST_INSTALL_CARGO_HOME" \
       "$RUST_INSTALL_CARGO_HOME/bin/cargo-clippy" --version

# Locate libclang. Ubuntu's unversioned libclang.so is commonly a symbolic link,
# so use find -L rather than limiting the search to regular files.
RUN libclang_file="$(find -L /usr/lib \
        -type f \
        -name 'libclang.so' \
        -print \
        -quit)" \
    && test -n "$libclang_file" \
    && libclang_dir="${libclang_file%/*}" \
    && printf '%s\n' "$libclang_dir" \
        > /usr/local/lib/boomaga-ipp-libclang-path \
    && printf 'export LIBCLANG_PATH=%s\n' "$libclang_dir" \
        > /etc/profile.d/boomaga-ipp-libclang.sh \
    && chmod 0644 \
        /usr/local/lib/boomaga-ipp-libclang-path \
        /etc/profile.d/boomaga-ipp-libclang.sh

# Install stable command paths visible to OpenShell policy enforcement.
#
# The wrappers:
#   * use the immutable image-owned Rust toolchain;
#   * use /sandbox/.cargo for writable registry and Git caches at runtime;
#   * do not create /sandbox/.cargo during the image build;
#   * export LIBCLANG_PATH without depending on shell profile initialization.
RUN set -eu; \
    for command in \
        rustup \
        rustc \
        rustdoc \
        cargo \
        rustfmt \
        cargo-fmt \
        cargo-clippy \
        clippy-driver; \
    do \
        if [ -x "$RUST_INSTALL_CARGO_HOME/bin/$command" ]; then \
            printf '%s\n' \
                '#!/bin/sh' \
                'set -eu' \
                'export RUSTUP_HOME=/usr/local/lib/rustup' \
                'export CARGO_HOME="${CARGO_HOME:-/sandbox/.cargo}"' \
                'if [ -r /usr/local/lib/boomaga-ipp-libclang-path ]; then' \
                '    LIBCLANG_PATH="$(cat /usr/local/lib/boomaga-ipp-libclang-path)"' \
                '    export LIBCLANG_PATH' \
                'fi' \
                "exec /usr/local/lib/rust-cargo/bin/$command \"\$@\"" \
                > "/usr/local/bin/$command"; \
            chmod 0755 "/usr/local/bin/$command"; \
        fi; \
    done

# Verify the native libraries required by Boomaga-IPP.
RUN pkg-config --modversion glib-2.0 \
    && pkg-config --modversion cairo \
    && pkg-config --modversion poppler-glib \
    && pkg-config --modversion libqpdf

# Verify the public wrappers without allowing the build to create the runtime
# Cargo cache under /sandbox.
RUN export CARGO_HOME=/tmp/cargo-image-verification \
    && rustc --version \
    && cargo --version \
    && rustfmt --version \
    && cargo-clippy --version \
    && test -r /usr/local/lib/boomaga-ipp-libclang-path \
    && printf 'LIBCLANG_PATH=%s\n' \
        "$(cat /usr/local/lib/boomaga-ipp-libclang-path)" \
    && rm -rf /tmp/cargo-image-verification

# Prepare the fresh, root-owned controlled installation inputs. No install-tl
# invocation is permitted in Docker build; installation is a separate container.
RUN /usr/bin/python3 -I -c 'import sys; assert sys.version_info >= (3,12)' \
    && /usr/bin/perl -MDigest::SHA -e 1 \
    && test -x /usr/bin/pdftotext \
    && test ! -e /usr/local/texlive && test ! -L /usr/local/texlive \
    && test ! -e /opt/bipp-texlive && test ! -L /opt/bipp-texlive \
    && test ! -e /opt/bipp-qualification && test ! -L /opt/bipp-qualification \
    && test ! -e /usr/local/share/fonts/e && test ! -L /usr/local/share/fonts/e \
    && test ! -L /usr/local/share/fonts \
    && install -d -o root -g root -m 0755 /usr/local/share/fonts

COPY --chown=0:0 controlled/ /opt/bipp-texlive/
COPY --chown=0:0 CONTROLLED.sha256 observe-texlive-RI-I07d.py runtime-execution-policy.py verify-production-image.py spec-fonts.sha256 /opt/bipp-qualification/
COPY --chown=0:0 fonts/ /usr/local/share/fonts/e/

RUN test -d /usr/local/share/fonts && test ! -L /usr/local/share/fonts \
    && test -d /usr/local/share/fonts/e && test ! -L /usr/local/share/fonts/e \
    && chmod 00755 -- /usr/local/share/fonts /usr/local/share/fonts/e \
    && test "$(stat -c '%u:%g:%a' /usr/local/share/fonts)" = 0:0:755 \
    && test "$(stat -c '%u:%g:%a' /usr/local/share/fonts/e)" = 0:0:755 \
    && find /opt/bipp-texlive /opt/bipp-qualification /usr/local/share/fonts/e -type d -exec chmod 0755 {} + \
    && find /opt/bipp-texlive /opt/bipp-qualification /usr/local/share/fonts/e -type f -exec chmod 0644 {} + \
    && chmod 0755 /opt/bipp-texlive/install-texlive.sh \
    && cd /opt/bipp-texlive \
    && sha256sum --check --strict /opt/bipp-qualification/CONTROLLED.sha256 \
    && install -m 0644 verify-texlive-installation.py /opt/bipp-qualification/verify-texlive-installation.py \
    && cmp verify-texlive-installation.py /opt/bipp-qualification/verify-texlive-installation.py \
    && cd /usr/local/share/fonts/e \
    && awk '$2 ~ /^EBGaramond.*VariableFont_wght[.]ttf$/ { print }' /opt/bipp-qualification/spec-fonts.sha256 | sha256sum --check --strict \
    && fc-cache -f /usr/local/share/fonts/e \
    && test ! -L /usr/local/share/fonts && test ! -L /usr/local/share/fonts/e \
    && test "$(stat -c '%u:%g:%a' /usr/local/share/fonts)" = 0:0:755 \
    && test "$(stat -c '%u:%g:%a' /usr/local/share/fonts/e)" = 0:0:755

# Explicit wrappers are needed because OpenShell may set its own PATH.
# Create them before installation; their targets are verified after installation.
RUN set -eu; \
    for command in lualatex latexmk kpsewhich biber makeindex xindy texindy makeglossaries tlmgr texlua pdflatex luahbtex bibtex; do \
        test ! -e "/usr/local/bin/$command" && test ! -L "/usr/local/bin/$command"; \
        printf '%s\n' '#!/bin/sh' 'set -eu' 'export PATH="/usr/local/texlive/2026/bin/x86_64-linux:$PATH"' \
          "exec /usr/local/texlive/2026/bin/x86_64-linux/$command \"\$@\"" > "/usr/local/bin/$command"; \
        chmod 0755 "/usr/local/bin/$command"; \
    done

# The foundation is not an accepted runtime image.
HEALTHCHECK NONE
ENTRYPOINT []
CMD []
