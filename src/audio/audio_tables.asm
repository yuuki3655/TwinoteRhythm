; Audio driver: constant data (period table, default wave, off sound).

INCLUDE "hardware.inc"
INCLUDE "song.inc"
INCLUDE "core.inc"

SECTION "Audio tables", ROM0

; GB period values, period = round(2048 - 131072 / freq), 12-TET with
; A_4 = 440 Hz. Entries 0-71 are C_2..B_7 for the pulse channels.
; The wave channel runs at half the pulse frequency for the same period
; (65536 / (2048 - period)), so it reads entry pitch + 12: that is why the
; table has a 7th row (C_8..B_8). Both channels sound at the written pitch.
AudioPeriods::
    dw   44,  157,  263,  363,  457,  547,  631,  711,  786,  856,  923,  986 ; octave 2
    dw 1046, 1102, 1155, 1205, 1253, 1297, 1339, 1379, 1417, 1452, 1486, 1517 ; octave 3
    dw 1547, 1575, 1602, 1627, 1650, 1673, 1694, 1714, 1732, 1750, 1767, 1783 ; octave 4
    dw 1798, 1812, 1825, 1837, 1849, 1860, 1871, 1881, 1890, 1899, 1907, 1915 ; octave 5
    dw 1923, 1930, 1936, 1943, 1949, 1954, 1959, 1964, 1969, 1974, 1978, 1982 ; octave 6
    dw 1985, 1989, 1992, 1995, 1998, 2001, 2004, 2006, 2009, 2011, 2013, 2015 ; octave 7
    dw 2017, 2018, 2020, 2022, 2023, 2025, 2026, 2027, 2028, 2029, 2030, 2031 ; octave 8 (wave only)
.end
    ASSERT .end - AudioPeriods == (NUM_PITCHES + 12) * 2

; Wave pattern used until a song's wave channel sets its own (triangle).
AudioDefaultWave::
    db $01, $23, $45, $67, $89, $AB, $CD, $EF
    db $FE, $DC, $BA, $98, $76, $54, $32, $10

; SOUND_NONE: the built-in off sound, a short dull noise "clunk".
; Same 8-byte layout as a song's sound table entry. (The 15-bit LFSR starts
; all ones, so the first output comes after 15 shift clocks: ~9 ms here.)
AudioOffSound::
    sound CH_NOISE, $55, 6, 0, $A1, 0

; Menu sounds (SE_*), 5 bytes each, all on pulse 1: one note that the sweep
; and the envelope shape. The hardware plays it to its end by itself, also
; while a screen loads and AudioUpdate doesn't run: the envelope fades to 0,
; and an upward sweep stops the channel when it runs out of range.
;   menu_sound pitch, frames, duty (0-3), NR12 envelope, NR10 sweep
MACRO menu_sound
    ASSERT (\2) >= 1 && (\2) <= SE_MAX_FRAMES
    ASSERT ((\4) & $0F) >= 1 && ((\4) & $0F) <= 7  ; fades out
    db (\5), (\3) << 6, (\4), (\1), (\2)
ENDM

AudioMenuSounds::
    menu_sound E_6,  5, 2, $71, $00     ; SE_MOVE: a tick
    menu_sound A_5,  6, 1, $81, $47     ; SE_CHANGE: a short chirp
    menu_sound C_5, 18, 2, $A2, $37     ; SE_CONFIRM: rises
    menu_sound G_5, 12, 2, $91, $3F     ; SE_BACK: falls
.end
    ASSERT .end - AudioMenuSounds == NUM_SES * 5
