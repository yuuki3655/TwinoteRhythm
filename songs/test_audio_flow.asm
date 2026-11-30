; Audio test song: loop, call/return, jump, tie.
INCLUDE "song.inc"

    song_begin TestAudioFlow, "TEST FLOW", 120, TAF_Audio, TAF_Chart, TAF_Sounds, 0, 60

TAF_Audio:
    audio_header TAF_Pulse1, TAF_Pulse2, 0, 0

; Expected triggers (frame pitch): 0 C4, 4 D4, 8 C4, 12 D4, 16 C4, 20 D4,
; 24 A4, 27 B4, 30 E4, (tie: none at 34), 40 F4, 44 G4; ends at 48.
TAF_Pulse1:
    duty_env 2, $F0
    loop_begin 3
    note C_4, 4
    note D_4, 4
    loop_end
    call_pat TAF_Sub
    note E_4, 4
    tie 6
    note F_4, 4
    jump_pat .tail
    note B_7, 1                 ; skipped
.tail
    note G_4, 4
    end_channel

TAF_Sub:
    note A_4, 3
    note B_4, 3
    ret_pat

; An endless jump loop with no wait must not hang the driver.
TAF_Pulse2:
.spin
    duty_env 2, $F0
    jump_pat .spin

TAF_Chart:
    chart_end 60

TAF_Sounds:
    sound CH_PULSE1, C_5, 1, 2, $F0, 0
