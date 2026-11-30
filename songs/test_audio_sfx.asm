; Audio test song: player sounds over music, pause/resume, stop.
INCLUDE "song.inc"

    song_begin TestAudioSfx, "TEST SFX", 120, TAS_Audio, TAS_Chart, TAS_Sounds, 0, 6000

TAS_Audio:
    audio_header TAS_Pulse1, TAS_Pulse2, TAS_Wave, TAS_Noise

; A note every 10 frames: C_4 at frames 0, 20, 40 ..., E_4 at 10, 30, 50 ...
TAS_Pulse1:
    duty_env 2, $F0
.loop
    note C_4, 10
    note E_4, 10
    jump_pat .loop

; A sustained tone (keeps the output non-silent).
TAS_Pulse2:
    duty_env 1, $F0
.loop
    note G_3, 200
    jump_pat .loop

; Note 12 frames, rest 8 (wave RAM readable): period 20.
TAS_Wave:
    wave_inst TAS_MusicWave, 1
.loop
    note C_3, 12
    rest 8
    jump_pat .loop

TAS_Noise:
.loop
    rest 200
    jump_pat .loop

TAS_MusicWave:
    db $01, $23, $45, $67, $89, $AB, $CD, $EF, $FE, $DC, $BA, $98, $76, $54, $32, $10
TAS_SfxWave:
    db $F0, $F0, $F0, $F0, $F0, $F0, $F0, $F0, $0F, $0F, $0F, $0F, $0F, $0F, $0F, $0F

TAS_Chart:
    chart_end 6000

TAS_Sounds:
    sound CH_PULSE1, C_6, 15, 0, $F0, 0          ; 0
    sound CH_PULSE1, G_6, 8, 3, $F0, 0           ; 1
    sound CH_WAVE, C_5, 6, 2, 0, TAS_SfxWave     ; 2
    sound CH_NOISE, $33, 5, 0, $F1, 0            ; 3
