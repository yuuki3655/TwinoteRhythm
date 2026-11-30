; Audio test song: note/rest lengths and frame-exact retriggers.
INCLUDE "song.inc"

    song_begin TestAudioTiming, "TEST TIMING", 120, TAT_Audio, TAT_Chart, TAT_Sounds, 0, 300

TAT_Audio:
    audio_header TAT_Pulse1, 0, 0, TAT_Noise

; Triggers at frames 0, 1, 3, 10; rest 23-27; 28; 283; channel ends at 293.
TAT_Pulse1:
    duty_env 2, $F0
    note C_4, 1
    note D_4, 2
    note E_4, 7
    note F_4, 13
    rest 5
    note G_4, 255
    note A_4, 10
    end_channel

; Hits at frames 0, 3, 6, 9; ends at 12.
TAT_Noise:
    loop_begin 4
    noise_hit $20, 3
    loop_end
    end_channel

TAT_Chart:
    chart_end 300

TAT_Sounds:
    sound CH_PULSE1, C_5, 1, 2, $F0, 0
