; Audio test song: sweep, envelope, pan, wave instruments, noise.
INCLUDE "song.inc"

    song_begin TestAudioInst, "TEST INST", 120, TAI_Audio, TAI_Chart, TAI_Sounds, 0, 60

TAI_Audio:
    audio_header TAI_Pulse1, 0, TAI_Wave, TAI_Noise

TAI_Pulse1:
    sweep $15
    duty_env 2, $F0
    pan 1                       ; right only
    note C_4, 10
    envelope $82
    sweep $00
    pan 3
    note C_4, 10
    end_channel

TAI_Wave:
    wave_inst TAI_WaveA, 1
    note A_4, 8
    rest 8                      ; frames 8-15: DAC off, wave RAM readable
    wave_inst TAI_WaveB, 2
    note C_4, 8
    rest 8                      ; frames 24-31
    end_channel

TAI_Noise:
    pan 2                       ; left only
    noise_hit $57, 10
    envelope $C1
    noise_hit $21, 10
    end_channel

TAI_WaveA:
    db $01, $23, $45, $67, $89, $AB, $CD, $EF, $FE, $DC, $BA, $98, $76, $54, $32, $10
TAI_WaveB:
    db $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF, $00, $00, $00, $00, $00, $00, $00, $00

TAI_Chart:
    chart_end 60

TAI_Sounds:
    sound CH_PULSE1, C_5, 1, 2, $F0, 0
