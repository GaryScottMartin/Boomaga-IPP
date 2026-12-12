
# Boomaga-IPP specification build system
#
# GNU Make provides build orchestration.
# Latexmk manages LaTeX dependencies and compilation convergence.

.DEFAULT_GOAL := all

# Serialize targets within a single Make invocation.
.NOTPARALLEL:

# Build tools and configuration.
LATEXMK := latexmk
LATEXMK_FLAGS := -norc -r ../latexmkrc
VERIFY_FLAGS := -Werror -g

# Normalize SyncTeX input paths after successful compilation.
SYNCTEX_NORMALIZER := scripts/normalize-synctex.py

# Specification master documents.
SRS_MAIN := Software-Requirements-Spec.tex
UIS_MAIN := User-Interface-Spec.tex

# Isolated build directories.
SRS_BUILD := srs/build
UIS_BUILD := uis/build

SRS_SYNCTEX := $(SRS_BUILD)/$(basename $(SRS_MAIN)).synctex.gz
UIS_SYNCTEX := $(UIS_BUILD)/$(basename $(UIS_MAIN)).synctex.gz

# Generated files prohibited in specification source directories.
GENERATED_EXTS := aux acn acr alg bbl bcf blg \
                  fdb_latexmk fls glo gls glg \
                  hst lof log lot out pdf run.xml \
                  synctex.gz toc ver xdy

.PHONY: check-srs check-uis

# Reject residual source-local compilation artifacts.
check-srs:
	@$(MAKE) --no-print-directory check-source \
	    SPEC_DIR=srs JOB="$(basename $(SRS_MAIN))"

check-uis:
	@$(MAKE) --no-print-directory check-source \
	    SPEC_DIR=uis JOB="$(basename $(UIS_MAIN))"

.PHONY: check-source

check-source:
	@failed=0; \
	for ext in $(GENERATED_EXTS); do \
	    file="$(SPEC_DIR)/$(JOB).$$ext"; \
	    if [ -e "$$file" ] || [ -L "$$file" ]; then \
	        printf 'Conflicting artifact: %s\n' "$$file" >&2; \
	        failed=1; \
	    fi; \
	done; \
	if [ -e "$(SPEC_DIR)/_minted" ] || \
	   [ -L "$(SPEC_DIR)/_minted" ]; then \
	    printf 'Conflicting artifact: %s/_minted\n' \
	        "$(SPEC_DIR)" >&2; \
	    failed=1; \
	fi; \
	if [ "$$failed" -ne 0 ]; then \
	    printf '%s\n' \
	        'ERROR: Source-local compilation artifacts detected.' \
	        'Relocate these artifacts before building.' >&2; \
	    exit 1; \
	fi

.PHONY: all srs uis document
.PHONY: verify verify-srs verify-uis
.PHONY: clean rebuild help

# Default build.
all: check-srs check-uis srs uis

# Incremental specification builds.
srs: check-srs
	mkdir -p "$(SRS_BUILD)"
	cd srs && $(LATEXMK) $(LATEXMK_FLAGS) \
	    -outdir="../$(SRS_BUILD)" "$(SRS_MAIN)"
	$(SYNCTEX_NORMALIZER) "$(SRS_SYNCTEX)"

uis: check-uis
	mkdir -p "$(UIS_BUILD)"
	cd uis && $(LATEXMK) $(LATEXMK_FLAGS) \
	    -outdir="../$(UIS_BUILD)" "$(UIS_MAIN)"
	$(SYNCTEX_NORMALIZER) "$(UIS_SYNCTEX)"

# Document-aware build dispatch for editor integration.
document:
ifeq ($(notdir $(SOURCE)),$(SRS_MAIN))
	$(MAKE) srs
else ifeq ($(notdir $(SOURCE)),$(UIS_MAIN))
	$(MAKE) uis
else
	@printf '%s\n' \
	    "ERROR: Unrecognized specification source." \
	    "SOURCE must identify $(SRS_MAIN) or $(UIS_MAIN)." >&2
	@exit 2
endif

# Strict verification builds.
# Force recompilation so unresolved references cannot be
# overlooked when Latexmk considers a document up to date.
verify: check-srs check-uis verify-srs verify-uis

verify-srs: check-srs
	mkdir -p "$(SRS_BUILD)"
	cd srs && $(LATEXMK) $(LATEXMK_FLAGS) \
	    $(VERIFY_FLAGS) \
	    -outdir="../$(SRS_BUILD)" "$(SRS_MAIN)"
	$(SYNCTEX_NORMALIZER) "$(SRS_SYNCTEX)"

verify-uis: check-uis
	mkdir -p "$(UIS_BUILD)"
	cd uis && $(LATEXMK) $(LATEXMK_FLAGS) \
	    $(VERIFY_FLAGS) \
	    -outdir="../$(UIS_BUILD)" "$(UIS_MAIN)"
	$(SYNCTEX_NORMALIZER) "$(UIS_SYNCTEX)"

# Remove only the isolated build artifacts.
clean:
	rm -rf -- srs/build uis/build

# Sequential clean build.
rebuild: check-srs check-uis
	$(MAKE) clean
	$(MAKE) all

# Build-system usage.
help:
	@printf '%s\n' \
	    'Boomaga-IPP Specification Build System' \
	    '' \
	    'make                 Build both specifications' \
	    'make srs             Build the SRS' \
	    'make uis             Build the UIS' \
	    'make document        Build the document named by SOURCE' \
	    'make verify          Strictly verify both specifications' \
	    'make verify-srs      Strictly verify the SRS' \
	    'make verify-uis      Strictly verify the UIS' \
	    'make clean           Remove isolated build artifacts' \
	    'make rebuild         Clean and rebuild both specifications' \
	    'make help            Display this information'
