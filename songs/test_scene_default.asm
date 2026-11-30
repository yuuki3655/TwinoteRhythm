; Test song for tests/test_scene.py: no scene script (the default scene),
; 150 BPM (23.89 frames per beat), music on pulse 1 for the equalizer and a
; few notes to hit.

INCLUDE "song.inc"

    song_begin TestSceneDefault, "TEST SCENE DEF", 150, TSD_Audio, TSD_Chart, TSD_Sounds, 0, 1200

TSD_Audio:
    audio_header TSD_Pulse1, 0, 0, 0

TSD_Pulse1:
    duty_env 2, $F3
.loop
    note C_4, 24
    note E_4, 24
    note G_4, 24
    rest 24
    jump_pat .loop

TSD_Chart:
    chart_note 120, PAD_A, 0
    chart_note 240, PAD_B, 0
    chart_note 360, PAD_SELECT, 0
    chart_end 1200

TSD_Sounds:
    sound CH_PULSE2, C_5, 8, 2, $F3, 0
