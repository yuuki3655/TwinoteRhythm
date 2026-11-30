; Test chart: several D-pad directions newly pressed in the same frame, and
; a button without the direction of a D-pad note on its frame, a button note
; that needs a diagonal, and two long notes at once.

INCLUDE "song.inc"

    song_begin TestPlayDpad, "TEST PLAY DPAD", 120, TestPlayDpad_Audio, TestPlayDpad_Chart, TestPlayDpad_Sounds, 0, 960

TestPlayDpad_Audio:
    audio_header 0, 0, 0, 0

TestPlayDpad_Chart:
    ; a Left long note and an Up tap start together
    chart_hold 100, 160, PAD_LEFT, SOUND_SILENT
    chart_note 100, PAD_UP, SOUND_SILENT
    ; a two-direction (diagonal) tap
    chart_note 220, PAD_UP | PAD_RIGHT, SOUND_SILENT
    ; a Left tap and an A note together (songc adds the tap's Left to the A)
    chart_note 320, PAD_LEFT, 1
    chart_note 320, PAD_LEFT | PAD_A, 2
    ; a Left long note with a LEFT+A note on its head
    chart_hold 380, 440, PAD_LEFT, 3
    chart_note 380, PAD_LEFT | PAD_A, 4
    ; UP+LEFT+A: a diagonal tap (needs both directions) and an A note
    chart_note 480, PAD_UP | PAD_LEFT, 6
    chart_note 480, PAD_UP | PAD_LEFT | PAD_A, 5
    ; an Up long note, and a Right one during it (drawn as an up-right rail)
    chart_hold 520, 640, PAD_UP, 6
    chart_hold 560, 620, PAD_RIGHT, 7
    ; LEFT+SELECT and DOWN+RIGHT+START: a tap and a button note each
    chart_note 720, PAD_LEFT, SOUND_SILENT
    chart_note 720, PAD_LEFT | PAD_SELECT, 8
    chart_note 780, PAD_DOWN | PAD_RIGHT, SOUND_SILENT
    chart_note 780, PAD_DOWN | PAD_RIGHT | PAD_START, 9
    chart_end 860

TestPlayDpad_Sounds:
    FOR N, 10
        sound CH_PULSE1, C_5 + N, 12, 2, $F3, 0
    ENDR
