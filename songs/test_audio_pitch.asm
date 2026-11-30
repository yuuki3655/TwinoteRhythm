; Audio test song: pitch table on every channel, instrument registers.
INCLUDE "song.inc"

    song_begin TestAudioPitch, "TEST PITCH", 120, TAP_Audio, TAP_Chart, TAP_Sounds, 0, 60

TAP_Audio:
    audio_header TAP_Pulse1, TAP_Pulse2, TAP_Wave, TAP_Noise

TAP_Pulse1:
    duty_env 1, $F0
    note A_4, 10
    note C_2, 10
    note B_7, 10
    end_channel

TAP_Pulse2:
    duty_env 3, $A7
    note C_5, 30
    end_channel

TAP_Wave:
    wave_inst TAP_WavePattern, 1
    note A_4, 10
    note C_2, 10
    note B_7, 10
    end_channel

TAP_Noise:
    noise_hit $34, 30
    end_channel

TAP_WavePattern:
    db $00, $11, $22, $33, $44, $55, $66, $77, $88, $99, $AA, $BB, $CC, $DD, $EE, $FF

TAP_Chart:
    chart_end 60

TAP_Sounds:
    sound CH_PULSE1, C_5, 1, 2, $F0, 0
