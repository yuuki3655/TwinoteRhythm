; Test chart for tests/test_play_perf.py: keysound scans far ahead. After a
; note is judged, its combo's entry becomes the sound of the next note with
; that combo, at most 255 events (KS_SCAN_MAX) ahead; long scans are spread
; over a few frames. The B notes are 151 events apart (a queued scan), the
; A notes 261 (too far: the entry waits until the next A note is loaded).

INCLUDE "song.inc"

    song_begin TestPlayKs, "TEST PLAY KS", 120, TestPlayKs_Audio, TestPlayKs_Chart, TestPlayKs_Sounds, 0, 1000

TestPlayKs_Audio:
    audio_header 0, 0, 0, 0

TestPlayKs_Chart:
    chart_note 120, PAD_B, 0
    chart_note 130, PAD_A, 2
    REPT 150
        chart_keysound 600, PAD_START, 4
    ENDR
    chart_note 700, PAD_B, 1
    REPT 110
        chart_keysound 750, PAD_START, 4
    ENDR
    chart_note 800, PAD_A, 3
    chart_end 900

TestPlayKs_Sounds:
    FOR N, 5
        sound CH_PULSE1, C_5 + N, 8, 2, $F3, 0
    ENDR
