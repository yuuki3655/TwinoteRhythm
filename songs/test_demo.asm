; Test song for tests/test_demo.py and test_core.py: its chart has every kind
; of note, one kind per bar, and test_demo.py plays it perfectly. The music is
; a loop, with the same silence at both ends as songc songs.

INCLUDE "song.inc"

; Like songc songs: 2 s of silence before the music (DEMO_LEAD, song frames)
; and 2 s after it (DEMO_TAIL). Chart frames are song frames, so they include
; the lead; the music itself starts at the lead (song_begin's 9th argument).
DEF DEMO_LEAD  EQU 119          ; round(2 * 59.7275)
DEF DEMO_STEPS EQU 84           ; 8th notes in the chart (10.5 bars)
DEF DEMO_MUSIC EQU 21 * 60      ; 21 loops of 60 frames (a bar = 2 loops)
DEF DEMO_TAIL  EQU 119
    ASSERT DEMO_STEPS * 15 <= DEMO_MUSIC

; Song frame of 8th note N (120 BPM: 15 frames per 8th, 8 per bar)
DEF S EQUS "DEMO_LEAD + 15 *"

    song_begin TestDemo, "TEST DEMO", 120, TestDemo_Audio, TestDemo_Chart, TestDemo_Sounds, 0, DEMO_LEAD + DEMO_MUSIC + DEMO_TAIL, DEMO_LEAD, 0, 1

TestDemo_Audio:
    audio_header TestDemo_Pulse1, 0, 0, 0

TestDemo_Pulse1:
    duty_env 2, $F3
    loop_begin DEMO_MUSIC / 60
    note C_4, 15
    note E_4, 15
    note G_4, 15
    note C_5, 15
    loop_end
    end_channel

; Sounds: a short note per lane (SELECT C5, START E5, B G5, A C6), then the
; same pitches held for a beat (long notes). D-pad notes are silent.
DEF SND_SEL   EQU 0
DEF SND_STA   EQU 1
DEF SND_B     EQU 2
DEF SND_A     EQU 3
DEF LONG      EQU 4             ; + the lane's sound

TestDemo_Chart:
    ; bar 1: button notes, one per lane, then the two chords
    chart_note S(0), PAD_SELECT, SND_SEL
    chart_note S(1), PAD_START, SND_STA
    chart_note S(2), PAD_B, SND_B
    chart_note S(3), PAD_A, SND_A
    chart_note S(4), PAD_SELECT, SND_SEL
    chart_note S(4), PAD_START, SND_STA
    chart_note S(6), PAD_B, SND_B
    chart_note S(6), PAD_A, SND_A

    ; bar 2: D-pad taps, the four directions then the four diagonals
    chart_note S(8), PAD_UP, SOUND_SILENT
    chart_note S(9), PAD_DOWN, SOUND_SILENT
    chart_note S(10), PAD_LEFT, SOUND_SILENT
    chart_note S(11), PAD_RIGHT, SOUND_SILENT
    chart_note S(12), PAD_UP | PAD_LEFT, SOUND_SILENT
    chart_note S(13), PAD_UP | PAD_RIGHT, SOUND_SILENT
    chart_note S(14), PAD_DOWN | PAD_LEFT, SOUND_SILENT
    chart_note S(15), PAD_DOWN | PAD_RIGHT, SOUND_SILENT

    ; bar 3: combination notes (a D-pad tap and a button note each)
    chart_note S(16), PAD_LEFT, SOUND_SILENT                ; LEFT+B
    chart_note S(16), PAD_LEFT | PAD_B, SND_B
    chart_note S(18), PAD_UP, SOUND_SILENT                  ; UP+A
    chart_note S(18), PAD_UP | PAD_A, SND_A
    chart_note S(20), PAD_DOWN | PAD_RIGHT, SOUND_SILENT    ; DOWN+RIGHT+START
    chart_note S(20), PAD_DOWN | PAD_RIGHT | PAD_START, SND_STA
    chart_note S(22), PAD_UP | PAD_LEFT, SOUND_SILENT       ; UP+LEFT+SELECT
    chart_note S(22), PAD_UP | PAD_LEFT | PAD_SELECT, SND_SEL

    ; bar 4: Up and Down long notes, with button notes on them
    chart_hold S(24), S(28), PAD_UP, SOUND_SILENT
    chart_note S(25), PAD_UP | PAD_B, SND_B
    chart_note S(26), PAD_UP | PAD_A, SND_A
    chart_hold S(28), S(32), PAD_DOWN, SOUND_SILENT
    chart_note S(29), PAD_DOWN | PAD_SELECT, SND_SEL
    chart_note S(30), PAD_DOWN | PAD_START, SND_STA

    ; bar 5: Left and Right long notes, a tap of the other axis inside one
    chart_hold S(32), S(36), PAD_LEFT, SOUND_SILENT
    chart_note S(33), PAD_UP, SOUND_SILENT
    chart_note S(34), PAD_LEFT | PAD_B, SND_B
    chart_hold S(36), S(40), PAD_RIGHT, SOUND_SILENT
    chart_note S(38), PAD_RIGHT | PAD_A, SND_A

    ; bar 6: two long notes at once (Right starts during Up: a dart, then
    ; two rails)
    chart_hold S(40), S(48), PAD_UP, SOUND_SILENT
    chart_hold S(42), S(46), PAD_RIGHT, SOUND_SILENT
    chart_note S(43), PAD_UP | PAD_RIGHT | PAD_A, SND_A
    chart_note S(46), PAD_UP | PAD_B, SND_B

    ; bar 7: a long note on every button
    chart_hold S(48), S(50), PAD_SELECT, LONG + SND_SEL
    chart_hold S(50), S(52), PAD_START, LONG + SND_STA
    chart_hold S(52), S(54), PAD_B, LONG + SND_B
    chart_hold S(54), S(56), PAD_A, LONG + SND_A

    ; bar 8: B notes during an A long note, an A note right on its end
    chart_hold S(56), S(62), PAD_A, LONG + SND_A
    chart_note S(57), PAD_B, SND_B
    chart_note S(58), PAD_B, SND_B
    chart_note S(59), PAD_B, SND_B
    chart_note S(60), PAD_B, SND_B
    chart_note S(62), PAD_A, SND_A

    ; bar 9: a combination long note (LEFT+B: a Left tap and a B long
    ; note), then a START long note during a Down long note (DOWN+START)
    chart_hold S(64), S(68), PAD_LEFT | PAD_B, LONG + SND_B
    chart_note S(64), PAD_LEFT, SOUND_SILENT
    chart_hold S(66), S(72), PAD_DOWN, SOUND_SILENT
    chart_hold S(69), S(71), PAD_DOWN | PAD_START, LONG + SND_STA

    ; bar 10: two button long notes at once, SELECT+START then B+A
    chart_hold S(72), S(76), PAD_SELECT, LONG + SND_SEL
    chart_hold S(72), S(76), PAD_START, LONG + SND_STA
    chart_hold S(76), S(80), PAD_B, LONG + SND_B
    chart_hold S(76), S(80), PAD_A, LONG + SND_A

    ; bar 11: the end
    chart_note S(80), PAD_SELECT, SND_SEL
    chart_note S(80), PAD_A, SND_A
    chart_end DEMO_LEAD + DEMO_MUSIC + DEMO_TAIL

TestDemo_Sounds:
    sound CH_PULSE1, C_5, 12, 2, $F3, 0
    sound CH_PULSE1, E_5, 12, 2, $F3, 0
    sound CH_PULSE1, G_5, 12, 2, $F3, 0
    sound CH_PULSE1, C_6, 12, 2, $F3, 0
    sound CH_PULSE1, C_5, 30, 2, $F4, 0
    sound CH_PULSE1, E_5, 30, 2, $F4, 0
    sound CH_PULSE1, G_5, 30, 2, $F4, 0
    sound CH_PULSE1, C_6, 30, 2, $F4, 0
