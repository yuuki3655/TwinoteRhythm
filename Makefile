# Build the GBC ROM with RGBDS.

TITLE   := TWINOTE RHYTHM
NAME    := twinote_rhythm
ROM     := build/$(NAME).gbc

RGBASM  ?= rgbasm
RGBLINK ?= rgblink
RGBFIX  ?= rgbfix

# The main checkout, also when building inside a git worktree.
MAIN_ROOT   := $(abspath $(shell git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/..)
PYTHON      ?= $(if $(wildcard $(MAIN_ROOT)/.venv/bin/python),$(MAIN_ROOT)/.venv/bin/python,python3)
SAMEBOY     ?= sameboy
SAMEBOY_TEST?= sameboy_tester
# Expansions: song folders kept outside this repository, listed by whoever
# builds them: EXPANSIONS="/path/a /path/b" (see docs/expansions.md).
EXPANSIONS ?=

ASMFLAGS  := -I src/include -I . -Wall
LINKFLAGS :=
# -C: CGB only, -m 0x1B: MBC5+RAM+BATTERY, -r 2: 8 KiB SRAM, -p 0xFF: pad, -v: checksums
FIXFLAGS  := -C -m 0x1B -r 0x02 -p 0xFF -v -t "$(TITLE)"

INCS       := $(shell find src -name '*.inc') $(wildcard songs/scenes/*.asm)
# sorted: the link order, so the ROM, is the same in every checkout
SRCS       := $(sort $(shell find src -name '*.asm'))
HAND_SONGS := $(wildcard songs/*.asm)
PY_SONGS   := $(wildcard songs/*.py)
GEN_SONGS  := $(patsubst songs/%.py,build/songs/%.asm,$(PY_SONGS))
SONGC_SRCS := $(shell find tools/songc -name '*.py' 2>/dev/null)

# Scene art: songs/scenes/<stem>/*.png -> build/scenes/<stem>/ (tools/scenegfx.py).
# A song's objects get SONG_GFX_DIR = that folder (docs/custom-scenes.md).
SCENEGFX     := tools/scenegfx.py
SCENE_ART    := $(wildcard songs/scenes/*/*.png)
SCENE_STAMPS := $(patsubst songs/scenes/%/,build/scenes/%/gfx.stamp,$(sort $(dir $(SCENE_ART))))

CODE_OBJS := $(patsubst %.asm,build/obj/%.o,$(SRCS) $(HAND_SONGS)) \
             $(patsubst build/%.asm,build/obj/gen/%.o,$(GEN_SONGS))
OBJS      := $(CODE_OBJS) build/obj/gen/song_list.o

# Each expansion builds its own ROM, build/$(NAME)_<name>.gbc: every song
# above plus the expansion's songs, never another expansion's. <name> is the
# folder's name without twinoterhythm_ and _songs. An expansion's files go to
# build/<name>/, so a few names are taken.
x_name = $(patsubst twinoterhythm_%_songs,%,$(notdir $(1)))
X_DIRS  := $(abspath $(EXPANSIONS))
X_NAMES := $(foreach d,$(X_DIRS),$(call x_name,$(d)))
X_TAKEN := all run smoke test clean web obj songs scenes
$(foreach d,$(X_DIRS),$(if $(wildcard $(d)/.),,$(error EXPANSIONS: no folder $(d))))
$(if $(filter $(X_TAKEN),$(X_NAMES)),$(error EXPANSIONS: an expansion can't be named $(filter $(X_TAKEN),$(X_NAMES))))
$(if $(filter-out $(words $(X_NAMES)),$(words $(sort $(X_NAMES)))),$(error EXPANSIONS: two expansions named alike: $(X_NAMES)))

.PHONY: all run smoke test clean web run-web test-web
.SECONDARY:
.SECONDEXPANSION:

# $$(X_ROMS): X_ROMS is only set further down.
all: $(ROM) $$(X_ROMS)

build/obj/%.o: %.asm $(INCS) $(SCENE_STAMPS)
	@mkdir -p $(dir $@)
	$(RGBASM) $(ASMFLAGS) -D SONG_GFX_DIR=build/scenes/$(notdir $*) -o $@ $<

build/obj/gen/%.o: build/%.asm $(INCS) $(SCENE_STAMPS)
	@mkdir -p $(dir $@)
	$(RGBASM) $(ASMFLAGS) -D SONG_GFX_DIR=build/scenes/$(notdir $*) -o $@ $<

build/scenes/%/gfx.stamp: $$(wildcard songs/scenes/%/*.png) $(SCENEGFX)
	@mkdir -p $(dir $@)
	$(PYTHON) $(SCENEGFX) songs/scenes/$* $(dir $@)
	@touch $@

# Python scores -> song assembly (tools/songc).
build/songs/%.asm: songs/%.py $(SONGC_SRCS) $(wildcard songs/scenes/*.asm)
	@mkdir -p $(dir $@)
	PYTHONPATH=tools $(PYTHON) -m songc $< -o $@

# Table of every song's bank + header.
build/song_list.asm: $(HAND_SONGS) $(GEN_SONGS) tools/gen_song_list.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/gen_song_list.py $@ $(HAND_SONGS) $(GEN_SONGS)

$(ROM): $(OBJS)
	@mkdir -p $(dir $@)
	$(RGBLINK) $(LINKFLAGS) -m $(@:.gbc=.map) -n $(@:.gbc=.sym) -o $@ $^
	$(RGBFIX) $(FIXFLAGS) $@

# --- Expansions ($(EXPANSIONS)) ---------------------------------------------
# $(1): the folder, $(2): the name. `make <name>` builds its ROM and
# `make run-<name>` opens it in SameBoy.
define EXPANSION
X_$(2)_ROM    := build/$(NAME)_$(2).gbc
X_$(2)_HAND   := $$(wildcard $(1)/*.asm)
X_$(2)_PY     := $$(wildcard $(1)/*.py)
X_$(2)_GEN    := $$(patsubst $(1)/%.py,build/$(2)/songs/%.asm,$$(X_$(2)_PY))
X_$(2)_SCENES := $$(wildcard $(1)/scenes/*.asm)
X_$(2)_ART    := $$(wildcard $(1)/scenes/*/*.png)
X_$(2)_STAMPS := $$(patsubst $(1)/scenes/%/,build/$(2)/scenes/%/gfx.stamp,$$(sort $$(dir $$(X_$(2)_ART))))
X_$(2)_SONGS  := $$(patsubst $(1)/%.asm,build/$(2)/obj/%.o,$$(X_$(2)_HAND)) \
                 $$(patsubst build/$(2)/%.asm,build/$(2)/obj/gen/%.o,$$(X_$(2)_GEN))
X_$(2)_OBJS   := $(CODE_OBJS) $$(X_$(2)_SONGS) build/$(2)/obj/gen/song_list.o
X_ROMS        += $$(if $$(strip $$(X_$(2)_HAND) $$(X_$(2)_PY)),$$(X_$(2)_ROM))

build/$(2)/obj/%.o: $(1)/%.asm $(INCS) $$(X_$(2)_SCENES) $$(X_$(2)_STAMPS)
	@mkdir -p $$(dir $$@)
	$$(RGBASM) $$(ASMFLAGS) -D SONG_GFX_DIR=build/$(2)/scenes/$$(notdir $$*) -o $$@ $$<

build/$(2)/obj/gen/%.o: build/$(2)/%.asm $(INCS) $$(X_$(2)_SCENES) $$(X_$(2)_STAMPS)
	@mkdir -p $$(dir $$@)
	$$(RGBASM) $$(ASMFLAGS) -D SONG_GFX_DIR=build/$(2)/scenes/$$(notdir $$*) -o $$@ $$<

build/$(2)/scenes/%/gfx.stamp: $$$$(wildcard $(1)/scenes/%/*.png) $(SCENEGFX)
	@mkdir -p $$(dir $$@)
	$$(PYTHON) $$(SCENEGFX) $(1)/scenes/$$* $$(dir $$@)
	@touch $$@

build/$(2)/songs/%.asm: $(1)/%.py $$(SONGC_SRCS) $$(X_$(2)_SCENES)
	@mkdir -p $$(dir $$@)
	PYTHONPATH=tools $$(PYTHON) -m songc $$< -o $$@

build/$(2)/song_list.asm: $(HAND_SONGS) $(GEN_SONGS) $$(X_$(2)_HAND) $$(X_$(2)_GEN) tools/gen_song_list.py
	@mkdir -p $$(dir $$@)
	$$(PYTHON) tools/gen_song_list.py $$@ $(HAND_SONGS) $(GEN_SONGS) $$(X_$(2)_HAND) $$(X_$(2)_GEN)

$$(X_$(2)_ROM): $$(X_$(2)_OBJS)
	@mkdir -p $$(dir $$@)
	$$(RGBLINK) $$(LINKFLAGS) -m $$(@:.gbc=.map) -n $$(@:.gbc=.sym) -o $$@ $$^
	$$(RGBFIX) $$(FIXFLAGS) $$@

.PHONY: $(2) run-$(2)
$(2): $$(if $$(filter $$(X_$(2)_ROM),$$(X_ROMS)),$$(X_$(2)_ROM),$(2)-missing)
run-$(2): $(2)
	$$(SAMEBOY) $$(X_$(2)_ROM)

.PHONY: web-$(2) run-web-$(2)
web-$(2): $(2)
	$$(PYTHON) tools/build_web.py $$(X_$(2)_ROM) build/web-$(2) $(1)

run-web-$(2): web-$(2)
	$$(PYTHON) -m http.server $$(WEB_PORT) --bind 127.0.0.1 --directory build/web-$(2)

.PHONY: $(2)-missing
$(2)-missing:
	@echo "no songs in $(1)" >&2; exit 1
endef

X_ROMS :=
$(foreach d,$(X_DIRS),$(eval $(call EXPANSION,$(d),$(call x_name,$(d)))))

# Launch in SameBoy (the .sym file gives you labels in its debugger).
run: $(ROM)
	$(SAMEBOY) $(ROM)

# Headless smoke run in SameBoy's tester; writes a screenshot next to the ROM.
smoke: $(ROM)
	$(SAMEBOY_TEST) --cgb --length 5 $(ROM)

# The web player (web/, docs/web-player.md): a ROM and an emulator, as a folder
# that any web server can serve. `make web` is the core ROM. `make web-<name>` is
# an expansion's, in build/web-<name>, if it has a web/page.toml. run-web and
# run-web-<name> serve it on this computer (browsers won't run it from a file).
WEB_PORT ?= 8000
web: $(ROM)
	$(PYTHON) tools/build_web.py $(ROM) build/web

run-web: web
	$(PYTHON) -m http.server $(WEB_PORT) --bind 127.0.0.1 --directory build/web

# The player's tests, in Node (20 or later). Not part of make test.
NODE ?= node
test-web: web
	$(NODE) --test web/tests/*.test.mjs

# Automated tests (PyBoy + pytest). Set up once: see docs/development.md.
# The song tests also play the songs of the expansions in EXPANSIONS.
# TEST_JOBS: how many tests run at once (auto: one per CPU, 0: no parallelism).
TEST_JOBS ?= auto
test: all
	EXPANSION_NAMES="$(X_NAMES)" $(PYTHON) -m pytest -q -n $(TEST_JOBS) --dist worksteal tests

clean:
	rm -rf build
