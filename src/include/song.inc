; Song data format, version 7. The single source of truth for the encoding:
; hand-written songs and songc output both use these macros.
; Spec and rules: docs/engine-contract.md.

IF !DEF(SONG_INC)
DEF SONG_INC EQU 1

INCLUDE "hardware.inc"

DEF SONG_FORMAT_VERSION EQU 7
DEF GB_FPS_X100 EQU 5973        ; 59.7275 Hz; frame times are computed by songc

; ---------------------------------------------------------------------------
; Song header: every song lives in its own ROMX bank, header at $4000.
;   song_begin Name, "TITLE", bpm, audio, chart, sounds, scene, length_frames[, lead[, scene_def[, level]]]
; Defines the label Song_<Name>. scene = 0 means "use the default scene".
; scene_def (default 0) = the song's scene definition (graphics, components,
; hooks: src/scene/scene.inc, docs/custom-scenes.md), 0 = none.
; lead (default 0, at most 254) = lead-in frames: the song clock starts at 0,
; but the music (every channel) and the scene's beat start at frame `lead`.
; Chart frames and the length are song frames, so they include the lead.
; chart and level (default 0) = the NORMAL chart and its level, 1-10
; (MAX_LEVEL; 0 = no level shown). chart = 0: the song has no NORMAL chart.
; Also defines SONG_BPM and SONG_LEAD for the song's scene script.
;
; Difficulties: a song has up to three charts, EASY, NORMAL and HARD, sharing
; its music and sounds. Declare the EASY and HARD charts BEFORE song_begin:
;   song_chart EASY, level, label      (or HARD)
; Any of the three may be missing, but not all of them. The header holds a
; table of NUM_DIFFS entries (DIFF_EASY, DIFF_NORMAL, DIFF_HARD) of
; CHARTENT_SIZE bytes: level (db), chart (dw, 0 = no such chart).
;
; Auto notes: each chart may have an auto note list (chart_auto
; events, see "Chart" below), declared BEFORE song_begin:
;   song_autos EASY, label             (or NORMAL, HARD)
; The header holds their pointers after the chart table, at SONGHDR_AUTOS:
; NUM_DIFFS words, EASY, NORMAL, HARD (0 = no auto notes).
;
; Meters: a song that isn't in 4/4 throughout has a meter map (see
; "Meter map" below), declared BEFORE song_begin:
;   song_meters label
; It only places the playfield's beat lines (dotted) and bar lines (solid).
;
; The header's BPM is a whole number. A song whose BPM isn't has a meter map
; and declares its exact tempo BEFORE song_begin:
;   song_tempo frames per 8th * 65536, beats per frame * 2^24   (both rounded)
; The lines, the scene's beat and scene_wait_beat then go by it.
; ---------------------------------------------------------------------------
DEF SONGHDR_MAGIC   EQU 0       ; 4 bytes "RSNG"
DEF SONGHDR_VERSION EQU 4       ; 1 byte
DEF SONGHDR_TITLE   EQU 5       ; 16 bytes, uppercase ASCII, 0-padded
DEF SONGHDR_BPM     EQU 21      ; dw, display only
DEF SONGHDR_AUDIO   EQU 23      ; dw -> audio header
DEF SONGHDR_METERS  EQU 25      ; dw -> meter map, 0 = 4/4 throughout
DEF SONGHDR_SOUNDS  EQU 27      ; dw -> sound table
DEF SONGHDR_SCENE   EQU 29      ; dw -> scene script, 0 = default
DEF SONGHDR_LENGTH  EQU 31      ; dw, song length in frames (lead + music + tail)
DEF SONGHDR_LEAD    EQU 33      ; db, lead-in frames before the music starts
DEF SONGHDR_SCENE_DEF EQU 34    ; dw -> scene definition, 0 = none
DEF SONGHDR_CHARTS  EQU 36      ; chart table: NUM_DIFFS entries
DEF SONGHDR_AUTOS   EQU 45      ; NUM_DIFFS dw -> auto note list, 0 = none
DEF SONGHDR_SIZEOF  EQU SONGHDR_AUTOS + 3 * 2

DEF DIFF_EASY   EQU 0
DEF DIFF_NORMAL EQU 1
DEF DIFF_HARD   EQU 2
DEF NUM_DIFFS   EQU 3
DEF CHARTENT_LEVEL EQU 0        ; db, 1-10, 0 = none shown
DEF CHARTENT_CHART EQU 1        ; dw -> chart events, 0 = no chart
DEF CHARTENT_SIZE  EQU 3
ASSERT SONGHDR_AUTOS == SONGHDR_CHARTS + NUM_DIFFS * CHARTENT_SIZE
ASSERT SONGHDR_SIZEOF == SONGHDR_AUTOS + NUM_DIFFS * 2
DEF MAX_LEVEL EQU 10

; song_chart EASY|HARD, level, chart label: before song_begin (see above).
MACRO song_chart
    IF STRCMP("\1", "EASY") && STRCMP("\1", "HARD")
        FAIL "song_chart: EASY or HARD (NORMAL is song_begin's chart), got \1"
    ENDC
    ASSERT (\2) >= 0 && (\2) <= MAX_LEVEL, "level must be 0-10 (0 = none)"
    DEF SONG_LEVEL_\1 EQU \2
    DEF SONG_CHART_\1 EQUS "\3"
ENDM

; song_album "NAME": the song's album (optional, one per song, anywhere in
; the song's file). It adds nothing to the song bank: tools/gen_song_list.py
; reads the line and builds the albums the song select pages through with
; Left/Right (SongAlbums). Up to 16 characters of the menu font: uppercase
; letters, digits, space and the symbols from ! to _ except " and \.
MACRO song_album
    ASSERT STRLEN(\1) >= 1 && STRLEN(\1) <= 16, "song_album: 1-16 characters"
    DEF SONG_ALBUM EQUS \1
ENDM

; song_autos EASY|NORMAL|HARD, auto note list label: before song_begin.
MACRO song_autos
    IF STRCMP("\1", "EASY") && STRCMP("\1", "NORMAL") && STRCMP("\1", "HARD")
        FAIL "song_autos: EASY, NORMAL or HARD, got \1"
    ENDC
    DEF SONG_AUTOS_\1 EQUS "\2"
ENDM

; song_meters meter map label: before song_begin.
MACRO song_meters
    DEF SONG_METERS EQUS "\1"
ENDM

; song_tempo frames per 8th * 65536, beats per frame * 2^24: before song_begin.
MACRO song_tempo
    ASSERT (\1) > 0, "song_tempo: frames per 8th"
    ASSERT (\2) > 0 && (\2) < $1000000, "song_tempo: beats per frame, below 1"
    DEF SONG_TEMPO EQU \1
    DEF SONG_STEP EQU \2
ENDM

; One chart table entry: song_chart_entry level, chart
MACRO song_chart_entry
    db \1
    dw \2
ENDM

; One auto note list pointer: song_autos_entry EASY|NORMAL|HARD
MACRO song_autos_entry
    IF DEF(SONG_AUTOS_\1)
        dw SONG_AUTOS_\1
    ELSE
        dw 0
    ENDC
ENDM

MACRO song_begin
    SECTION "Song \1", ROMX[$4000]
    DEF SONG_BPM EQU \3        ; used by scene_wait_beat
    IF _NARG >= 9
        DEF SONG_LEAD EQU \9   ; music and scene start at this song frame
    ELSE
        DEF SONG_LEAD EQU 0
    ENDC
    ASSERT SONG_LEAD >= 0 && SONG_LEAD <= 254, "lead must be 0-254 frames"
Song_\1::
    db "RSNG"
    db SONG_FORMAT_VERSION
    ASSERT STRLEN(\2) <= 16, "song title longer than 16 characters"
    db \2
    ds 16 - STRLEN(\2), 0
    dw \3, \4
    IF DEF(SONG_TEMPO) && !DEF(SONG_METERS)
        FAIL "song_begin: song_tempo needs a meter map (song_meters)"
    ENDC
    IF DEF(SONG_METERS)
        dw SONG_METERS
    ELSE
        dw 0
    ENDC
    dw \6, \7, \8
    db SONG_LEAD
    IF _NARG >= 10
        dw \<10>
    ELSE
        dw 0
    ENDC
    ; chart table: EASY, NORMAL, HARD
    IF DEF(SONG_CHART_EASY)
        song_chart_entry SONG_LEVEL_EASY, SONG_CHART_EASY
    ELSE
        song_chart_entry 0, 0
    ENDC
    IF _NARG >= 11
        ASSERT (\<11>) >= 0 && (\<11>) <= MAX_LEVEL, "level must be 0-10 (0 = none)"
        song_chart_entry \<11>, \5
    ELSE
        song_chart_entry 0, \5
    ENDC
    IF DEF(SONG_CHART_HARD)
        song_chart_entry SONG_LEVEL_HARD, SONG_CHART_HARD
    ELSE
        song_chart_entry 0, 0
    ENDC
    IF !DEF(SONG_CHART_EASY) && !DEF(SONG_CHART_HARD)
        ASSERT (\5) != 0, "song_begin: the song has no chart"
    ENDC
    ; auto note lists: EASY, NORMAL, HARD
    IF (DEF(SONG_AUTOS_EASY) && !DEF(SONG_CHART_EASY)) || (DEF(SONG_AUTOS_HARD) && !DEF(SONG_CHART_HARD))
        FAIL "song_autos: auto notes for a chart the song doesn't have"
    ENDC
    song_autos_entry EASY
    song_autos_entry NORMAL
    song_autos_entry HARD
ENDM

; ---------------------------------------------------------------------------
; Meter map: the meters of the song in order.
;   meter_map pickup         first: the 8ths before the first bar line (0-255).
;                            Holds the exact tempo too (song_tempo).
;   meter bars, 8ths, 8ths, ...
; `bars` bars (1-MAX_METER_BARS; 0 = to the end: the last meter, and only it)
; with lines that many 8ths apart: a bar line, then beat lines. 4/4 = 2, 2, 2, 2;
; 5/4 = 2, 2, 2, 2, 2; 7/8 = 2, 2, 3. The pickup and the lead-in count back in
; the first one.
; ---------------------------------------------------------------------------
DEF MAX_METER_BARS EQU 127      ; (the lead-in's bars are added in a byte)
MACRO meter_map
    ASSERT (\1) >= 0 && (\1) <= 255, "meter_map: a pickup of 0-255 8ths"
    db \1
    IF DEF(SONG_TEMPO)
        dl SONG_TEMPO
        db LOW(SONG_STEP), HIGH(SONG_STEP), SONG_STEP >> 16
    ELSE
        dl 0
        db 0, 0, 0
    ENDC
ENDM
DEF METERMAP_PICKUP EQU 0       ; db
DEF METERMAP_TEMPO  EQU 1       ; dl, 0 = by the header's BPM
DEF METERMAP_STEP   EQU 5       ; 3 bytes, 0 = by the header's BPM
DEF METERMAP_SIZEOF EQU 8       ; the meters follow
MACRO meter
    ASSERT _NARG >= 2, "meter: bars, then at least one spacing in 8ths"
    ASSERT (\1) >= 0 && (\1) <= MAX_METER_BARS, "meter: 0-127 bars"
    db \1
    SHIFT
    REPT _NARG
        ASSERT (\1) >= 1 && (\1) <= 255, "meter: lines are 1-255 8ths apart"
        db \1
        SHIFT
    ENDR
    db 0
ENDM

; ---------------------------------------------------------------------------
; Pitches: C_2 = 0 ... B_7 = 71. Names: C_ Cs D_ Ds E_ F_ Fs G_ Gs A_ As B_
; ---------------------------------------------------------------------------
MACRO def_octave
    DEF C_\1 EQU (\1 - 2) * 12 + 0
    DEF Cs\1 EQU (\1 - 2) * 12 + 1
    DEF D_\1 EQU (\1 - 2) * 12 + 2
    DEF Ds\1 EQU (\1 - 2) * 12 + 3
    DEF E_\1 EQU (\1 - 2) * 12 + 4
    DEF F_\1 EQU (\1 - 2) * 12 + 5
    DEF Fs\1 EQU (\1 - 2) * 12 + 6
    DEF G_\1 EQU (\1 - 2) * 12 + 7
    DEF Gs\1 EQU (\1 - 2) * 12 + 8
    DEF A_\1 EQU (\1 - 2) * 12 + 9
    DEF As\1 EQU (\1 - 2) * 12 + 10
    DEF B_\1 EQU (\1 - 2) * 12 + 11
ENDM
    def_octave 2
    def_octave 3
    def_octave 4
    def_octave 5
    def_octave 6
    def_octave 7
DEF NUM_PITCHES EQU 72

DEF CH_PULSE1 EQU 0
DEF CH_PULSE2 EQU 1
DEF CH_WAVE   EQU 2
DEF CH_NOISE  EQU 3

; ---------------------------------------------------------------------------
; Audio data: audio_header ch1, ch2, ch3, ch4   (0 = channel unused)
; Each channel is a bytecode stream. Lengths are in frames (1-255).
; ---------------------------------------------------------------------------
DEF AUD_NOTE_MAX   EQU NUM_PITCHES - 1 ; $00-$47: note <pitch>, <frames>
DEF AUD_REST       EQU $80      ; frames
DEF AUD_TIE        EQU $81      ; frames: extend current note, no retrigger
DEF AUD_DUTY_ENV   EQU $82      ; duty (0-3), NRx2 envelope   [pulse]
DEF AUD_WAVE       EQU $83      ; dw pattern (16 bytes), volume code 0-3 (NR32 bits 6-5) [wave]
DEF AUD_NOISE      EQU $84      ; NR43 value, frames          [noise]
DEF AUD_ENV        EQU $85      ; NRx2 envelope               [pulse, noise]
DEF AUD_PAN        EQU $86      ; bit0 = right, bit1 = left
DEF AUD_LOOP_BEGIN EQU $87      ; count (1-255); one level per channel
DEF AUD_LOOP_END   EQU $88
DEF AUD_JUMP       EQU $89      ; dw address
DEF AUD_CALL       EQU $8A      ; dw address; one level per channel
DEF AUD_RET        EQU $8B
DEF AUD_SWEEP      EQU $8C      ; NR10 value                  [pulse 1]
DEF AUD_END        EQU $FF      ; channel stops

MACRO audio_header
    dw \1, \2, \3, \4
ENDM
MACRO note
    ASSERT (\1) <= AUD_NOTE_MAX, "pitch out of range"
    ASSERT (\2) >= 1 && (\2) <= 255, "note length must be 1-255 frames"
    db \1, \2
ENDM
MACRO rest
    db AUD_REST, \1
ENDM
MACRO tie
    db AUD_TIE, \1
ENDM
MACRO duty_env
    db AUD_DUTY_ENV, \1, \2
ENDM
MACRO wave_inst
    db AUD_WAVE
    dw \1
    db \2
ENDM
MACRO noise_hit
    db AUD_NOISE, \1, \2
ENDM
MACRO envelope
    db AUD_ENV, \1
ENDM
MACRO pan
    db AUD_PAN, \1
ENDM
MACRO loop_begin
    db AUD_LOOP_BEGIN, \1
ENDM
MACRO loop_end
    db AUD_LOOP_END
ENDM
MACRO jump_pat
    db AUD_JUMP
    dw \1
ENDM
MACRO call_pat
    db AUD_CALL
    dw \1
ENDM
MACRO ret_pat
    db AUD_RET
ENDM
MACRO sweep
    db AUD_SWEEP, \1
ENDM
MACRO end_channel
    db AUD_END
ENDM

; ---------------------------------------------------------------------------
; Sound table (keysounds): 8 bytes per entry, sound ID = index (0-254).
;   sound channel, pitch_or_nr43, frames, duty_or_wavevol, nrx2_env, wave_ptr
; SOUND_NONE ($FF) means "the built-in default off sound".
; SOUND_SILENT ($FE) means "play nothing" (default for D-pad-only presses).
; So a song has at most 254 sounds (IDs 0-253).
; ---------------------------------------------------------------------------
DEF SOUND_SIZEOF EQU 8
DEF SOUND_NONE   EQU $FF
DEF SOUND_SILENT EQU $FE
DEF SOUND_MAX    EQU 254
MACRO sound
    db \1, \2, \3, \4, \5, 0
    dw \6
ENDM

; ---------------------------------------------------------------------------
; Chart: events sorted by frame (absolute frames from song start, 16-bit).
; combo bytes use the PAD_* layout from hardware.inc.
;   chart_note     frame, combo, sound      ; exactly 0 or 1 button bit;
;                                           ; 0 buttons = D-pad tap
;   chart_hold     frame, end_frame, combo, sound ; combo = one D-pad direction,
;                                           ; or one button + the D-pad state
;                                           ; it needs (like chart_note)
;   chart_keysound frame, combo, sound      ; set keysound table entry
;   chart_end      frame
; Chords are several events with the same frame.
;
; Auto note list: one per chart at most (song_autos), its own
; list of events sorted by frame, never inside a chart:
;   chart_auto     frame, sound             ; play this sound at this frame
;   chart_end      frame
; Auto notes are the notes of the song's player parts that the chart leaves
; out. The audio driver plays each one's sound at its song frame (not
; shifted by the timing offset), in play and in the preview, like a player
; sound (it takes its channel). The playfield never reads the list: auto
; notes are not drawn or judged and count for nothing.
; ---------------------------------------------------------------------------
DEF CHART_NOTE     EQU $01      ; dw frame, db type, db combo, db sound
DEF CHART_HOLD     EQU $02      ; dw frame, db type, db combo, dw end, db sound
DEF CHART_KEYSOUND EQU $03      ; dw frame, db type, db combo, db sound
DEF CHART_AUTO     EQU $04      ; dw frame, db type, db sound (auto note lists)
DEF CHART_END      EQU $FF      ; dw frame, db type

MACRO chart_note
    dw \1
    db CHART_NOTE, \2, \3
ENDM
MACRO chart_hold
    IF (\3) & PAD_BUTTONS
        ; a button long note: one button, with the D-pad state it needs
        ASSERT ((\3) & PAD_BUTTONS) == PAD_A || ((\3) & PAD_BUTTONS) == PAD_B || ((\3) & PAD_BUTTONS) == PAD_SELECT || ((\3) & PAD_BUTTONS) == PAD_START, "a button hold has one button"
        ASSERT ((\3) & (PAD_UP | PAD_DOWN)) != (PAD_UP | PAD_DOWN) && ((\3) & (PAD_LEFT | PAD_RIGHT)) != (PAD_LEFT | PAD_RIGHT), "hold: Up+Down or Left+Right"
    ELSE
        ASSERT (\3) == PAD_UP || (\3) == PAD_DOWN || (\3) == PAD_LEFT || (\3) == PAD_RIGHT, "a D-pad hold is one direction"
    ENDC
    dw \1
    db CHART_HOLD, \3
    dw \2
    db \4
ENDM
MACRO chart_keysound
    dw \1
    db CHART_KEYSOUND, \2, \3
ENDM
MACRO chart_auto
    dw \1
    db CHART_AUTO, \2
ENDM
MACRO chart_end
    dw \1
    db CHART_END
ENDM

; ---------------------------------------------------------------------------
; Scene scripts: run by the scene module in step with the song clock.
; A song's scene is a label in the song's bank (header field SONGHDR_SCENE;
; 0 = just the default scene). Scene files live in songs/scenes/ and are
; INCLUDEd by their song (songc does this for songs/scenes/<file>.asm).
;   scene_default              show the shared default scene (mascot, skyline)
;   scene_wait_frame F         wait until music frame F (absolute)
;   scene_wait_beat B          wait until beat B (absolute, integer; SONG_BPM or song_tempo)
;   scene_emote ID, frames     bubble over the mascot (EMOTE_*)
;   scene_asm                  the bytes that follow are code; end it with
;   scene_resume               ...which returns to the script
;   scene_jump label           continue the script at label
;   scene_end                  stop the script (the scene keeps animating)
;   scene_call label           call label (code in the song's bank, ends with
;                              ret; may clobber af bc de hl), then go on
;   scene_set OFFSET, value    wSceneUser + OFFSET = value (OFFSET 0-127)
;   scene_tiles src, first, n  queue n tiles from src (16-byte aligned) for
;                              scene tiles first.. (SceneQueueTiles); a full
;                              queue retries the command next frame
;   scene_show FLAGS           default components shown (SCENE_SHOW_*)
; Waits count from where the music starts (song frame SONG_LEAD): the
; scene's time base starts at the lead. Code that reads wSongFrame itself
; must add SONG_LEAD to music frames.
; Code after scene_asm runs from SceneUpdate (main loop, song bank mapped);
; it may clobber af bc de hl and must not take more than ~20 scanlines.
; ---------------------------------------------------------------------------
DEF SCN_END     EQU $00
DEF SCN_WAIT    EQU $01         ; dw frame
DEF SCN_DEFAULT EQU $02
DEF SCN_EMOTE   EQU $03         ; db emote, db frames
DEF SCN_ASM     EQU $04         ; code follows
DEF SCN_JUMP    EQU $05         ; dw address
DEF SCN_CALL    EQU $06         ; dw address
DEF SCN_SET     EQU $07         ; db offset, db value
DEF SCN_TILES   EQU $08         ; dw source, db first tile, db count
DEF SCN_SHOW    EQU $09         ; db flags

DEF EMOTE_EXCLAIM EQU 0
DEF EMOTE_NOTE    EQU 1
DEF EMOTE_HEART   EQU 2

; music frames from beat 0 to integer beat \1 (same rounding as songc)
DEF SCENE_FPM_X100 EQU 358365   ; 59.7275 frames/s * 60 s * 100
MACRO scene_default
    db SCN_DEFAULT
ENDM
MACRO scene_wait_frame
    db SCN_WAIT
    dw \1
ENDM
MACRO scene_wait_beat
    db SCN_WAIT
    IF DEF(SONG_TEMPO)          ; beat * 2 * SONG_TEMPO / 65536 in 32 bits
        dw (\1) * ((SONG_TEMPO * 2) >> 16) + (((\1) * ((SONG_TEMPO * 2) & $FFFF) + $8000) >> 16)
    ELSE
        dw ((\1) * SCENE_FPM_X100 + SONG_BPM * 50) / (SONG_BPM * 100)
    ENDC
ENDM
MACRO scene_emote
    db SCN_EMOTE, \1, \2
ENDM
MACRO scene_asm
    db SCN_ASM
ENDM
MACRO scene_resume
    ld hl, .resume\@
    jp SceneResume
.resume\@
ENDM
MACRO scene_jump
    db SCN_JUMP
    dw \1
ENDM
MACRO scene_end
    db SCN_END
ENDM
MACRO scene_call
    db SCN_CALL
    dw \1
ENDM
MACRO scene_set
    ASSERT (\1) >= 0 && (\1) < SCENE_USER_SIZE, "scene_set: offset outside wSceneUser"
    db SCN_SET, \1, \2
ENDM
MACRO scene_tiles
    ASSERT (\3) > 0 && (\2) >= 0 && (\2) + (\3) <= SCENE_TILES, "scene_tiles: scene tiles are 0-39"
    db SCN_TILES
    dw \1
    db \2, \3
ENDM
MACRO scene_show
    db SCN_SHOW, \1
ENDM

; Scene resources a song may use (docs/custom-scenes.md)
DEF SCENE_TILES     EQU 40      ; scene tiles 0-39 = VRAM bank 1 tiles 216-255
DEF SCENE_USER_SIZE EQU 128     ; bytes of wSceneUser
DEF SCENE_SHOW_MASCOT  EQU %0001 ; mascot + emote bubble (OAM slots 0-5)
DEF SCENE_SHOW_EQ      EQU %0010 ; equalizer (slots 6-21)
DEF SCENE_SHOW_STARS   EQU %0100 ; stars (slots 22-29)
DEF SCENE_SHOW_WINDOWS EQU %1000 ; skyline windows (attributes of the default box)
DEF SCENE_SHOW_ALL     EQU %1111

ENDC
