; Test chart for tests/test_play_notes.py: every D-pad note shape. Taps in
; the four directions, the four diagonal arrows, a combo note with two
; directions, then a long note in each direction with a note on its body,
; then two long notes at once (a Right one starting during an Up one: its
; head is the up-right arrow), and two starting together (Down + Left).

INCLUDE "song.inc"

    song_begin TestPlayNotes, "TEST PLAY NOTES", 120, TestPlayNotes_Audio, TestPlayNotes_Chart, TestPlayNotes_Sounds, 0, 1750

TestPlayNotes_Audio:
    audio_header 0, 0, 0, 0

TestPlayNotes_Chart:
    chart_note 100, PAD_UP, SOUND_SILENT
    chart_note 130, PAD_DOWN, SOUND_SILENT
    chart_note 160, PAD_LEFT, SOUND_SILENT
    chart_note 190, PAD_RIGHT, SOUND_SILENT
    chart_note 230, PAD_UP | PAD_LEFT, SOUND_SILENT     ; diagonals: one arrow each
    chart_note 260, PAD_UP | PAD_RIGHT, SOUND_SILENT
    chart_note 290, PAD_DOWN | PAD_LEFT, SOUND_SILENT
    chart_note 320, PAD_DOWN | PAD_RIGHT, SOUND_SILENT
    chart_note 360, PAD_UP | PAD_LEFT, SOUND_SILENT     ; combo note: arrow (a tap)
    chart_note 360, PAD_UP | PAD_LEFT | PAD_A, 0        ; + A
    chart_hold 420, 560, PAD_UP, SOUND_SILENT
    chart_note 500, PAD_RIGHT, SOUND_SILENT             ; a tap on the Up hold's body
    chart_hold 620, 760, PAD_DOWN, SOUND_SILENT
    chart_note 690, PAD_LEFT, SOUND_SILENT              ; Left arrow on the Down hold
    chart_note 690, PAD_DOWN | PAD_LEFT | PAD_B, 0      ; + B
    chart_hold 820, 960, PAD_LEFT, SOUND_SILENT
    chart_note 890, PAD_UP, SOUND_SILENT                ; Up tap on the Left hold
    chart_hold 1020, 1160, PAD_RIGHT, SOUND_SILENT
    chart_note 1090, PAD_UP, SOUND_SILENT               ; Up tap on the Right hold
    chart_hold 1200, 1400, PAD_UP, SOUND_SILENT
    chart_hold 1240, 1400, PAD_RIGHT, SOUND_SILENT      ; overlaps the Up hold
    chart_hold 1480, 1640, PAD_DOWN, SOUND_SILENT       ; two starting together:
    chart_hold 1480, 1640, PAD_LEFT, SOUND_SILENT       ; one down-left arrow
    chart_end 1700

TestPlayNotes_Sounds:
    sound CH_PULSE1, C_5, 8, 2, $F3, 0
