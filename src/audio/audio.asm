; Audio driver: song bytecode player, player sounds (keysounds), song clock.
; API and rules: docs/engine-contract.md. Data encoding: song.inc.
;
; Design
; - One 16-byte state block per channel (wChannels, 64-byte aligned, so a
;   field address is just base | offset). AudioUpdate walks the 4 channels.
; - Timing: CH_WAIT counts down once per AudioUpdate. When it reaches 0 the
;   channel reads commands until a timed one (note/rest/tie/noise_hit) sets
;   CH_WAIT = its length. So a command read at song frame F with length N
;   makes the next command run at frame F+N exactly. At song start CH_WAIT
;   is lead + 1 (SONGHDR_LEAD), so the music's frame 0 runs on update
;   lead + 1, at song frame `lead`. A preview (AudioStartMusic) starts the
;   clock at `lead` with CH_WAIT = 1 instead.
; - Auto notes: the driver walks the auto note list of the chart being
;   played (wAutoNotes: the part notes the chart leaves out) and plays each
;   one's sound at its frame, as a player sound (it takes its channel like
;   a hit's sound). That runs in the main loop (AudioAutoUpdate), not in
;   VBlank: VBlank is already full on some frames, and the play screen
;   reads the joypad right after it.
; - Preview autoplay: in a preview no one plays the notes, so the driver
;   also walks the chart itself (wAutoChart) and plays each note's sound at
;   its frame, as a perfect player would. Without it the preview is only
;   the backing (and the auto notes).
; - Instrument commands (duty_env, envelope, wave_inst, sweep, noise_hit's
;   NR43) only update the state block; every note trigger writes all of the
;   channel's instrument registers. That is what lets the music resume
;   cleanly after a player sound used the channel. Wave RAM is reloaded only
;   when the wanted pattern differs from wWaveLoaded.
; - Player sounds: CH_SFX = frames left. While non-zero the music still
;   advances on that channel but skips every register write; when it counts
;   down to 0 the channel is silenced and the next music note plays normally.
; - Menu sounds (AudioPlaySE): built in, on pulse 1. They use the player
;   sounds' CH_SFX; wSEActive marks the one sounding. AudioStopSong leaves it
;   alone, so a sound played right before a screen change isn't cut off, and
;   a song that starts does too if it ends before the music's first frame.
; - NR51 (panning) is written only from AudioUpdate (and zeroed by
;   AudioPause; set by AudioPlaySE when no song plays, so nothing pans), so
;   main-loop callers never race VBlank over it. Player
;   sounds use the channel's current music panning.

INCLUDE "hardware.inc"
INCLUDE "song.inc"
INCLUDE "core.inc"

DEF AUDIO_ON      EQU $80       ; NR52: sound on
DEF WAVE_DAC_ON   EQU $80       ; NR30: wave DAC on
DEF NOTE_TRIGGER  EQU $80       ; NRx4: restart the channel

; Channel state block
RSRESET
DEF CH_PTR      RW 1            ; bytecode pointer; high byte 0 = channel stopped
DEF CH_WAIT     RB 1            ; updates left until the next command
DEF CH_LOOPPTR  RW 1            ; loop_begin target
DEF CH_LOOPCNT  RB 1            ; passes left, 0 = no loop open
DEF CH_RETPTR   RW 1            ; call_pat return address
DEF CH_DUTY     RB 1            ; pulse: NRx1 (duty << 6); wave: NR32 (vol << 5)
DEF CH_ENV      RB 1            ; NRx2 envelope (pulse, noise)
DEF CH_SWEEP    RB 1            ; NR10 (pulse 1)
DEF CH_NR43     RB 1            ; NR43 (noise)
DEF CH_WAVEPTR  RW 1            ; wave pattern (wave)
DEF CH_SFX      RB 1            ; player sound frames left, 0 = none
DEF CH_SPARE    RB 1
DEF CH_SIZEOF   RB 0
    ASSERT CH_SIZEOF == 16
    ; The note trigger reads these in order.
    ASSERT CH_ENV == CH_DUTY + 1 && CH_SWEEP == CH_ENV + 1
    ASSERT CH_NR43 == CH_SWEEP + 1 && CH_WAVEPTR == CH_NR43 + 1
    ASSERT CH_WAIT == 2 && CH_PTR == 0

DEF MAX_CMDS EQU 16             ; per channel per frame (guards endless loops)
DEF MAX_AUTO_EVENTS EQU 24      ; events AutoWalk reads per list per call

; hl = address of field \1 of the current channel (clobbers a)
MACRO chfield
    ldh a, [hAudBase]
    or \1
    ld l, a
    ld h, HIGH(wChannels)
ENDM

SECTION "Audio", ROM0

AudioInit::
    ld a, 1
    ld [wAudioBank], a
    ld a, AUDIO_ON
    ldh [rNR52], a
    ld a, $77
    ldh [rNR50], a
    ; Clear all driver RAM.
    ld hl, wAudioRAM
    ld b, wAudioRAM.end - wAudioRAM
    xor a
.clear
    ld [hli], a
    dec b
    jr nz, .clear
    ld a, $FF
    ld [wMusicPan], a
    ldh [rNR51], a
    jp SilenceAll

; hl = song header (the song's bank is mapped and stays mapped).
; Called from the main loop: VBlank may run in the middle of this, so the
; song only becomes "playing" at the very end.
; The clock starts at frame 0; every channel waits SONGHDR_LEAD frames (the
; lead-in), so the music's first frame plays at song frame `lead`. The auto
; notes of the chart being played (wPlayDiff) play by themselves.
AudioStartSong::
    ld b, 0
    jr StartSong

; hl = song header: like AudioStartSong, but skip the lead-in: the clock
; starts at frame `lead` and the music plays at once (song select preview).
; The note sounds and auto notes of the chart that would play (SongChart
; for wDifficulty) play by themselves (autoplay), since no one plays.
AudioStartMusic::
    ld b, 1
StartSong:                      ; b = 0 play, 1 preview
    ldh a, [hCurROMBank]        ; the song's bank: AudioUpdate maps it itself
    ld [wAudioBank], a
    xor a
    ld [wAudioPlaying], a       ; not playing: AudioAutoUpdate does nothing
    ld [wAudioPaused], a
    push hl
    push bc
    ld a, b
    and a
    ld a, [wPlayDiff]           ; play: the chart being played
    jr z, .chart
    ld a, [wDifficulty]         ; preview: the chart that would play
.chart
    call SongChart              ; a = its difficulty, de = the chart; keeps hl
    pop bc
    dec b
    jr z, .preview
    ld de, 0                    ; play: the player plays the chart's notes
.preview
    inc b
    ld c, a
    ld a, e
    ld [wAutoChart], a
    ld a, d
    ld [wAutoChart + 1], a
    push hl                     ; its auto notes: [hl + SONGHDR_AUTOS + 2 * c]
    ld a, c
    add a
    add SONGHDR_AUTOS
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hli]
    ld [wAutoNotes], a
    ld a, [hl]
    ld [wAutoNotes + 1], a
    pop hl
    ld de, SONGHDR_LEAD
    add hl, de
    ld e, [hl]                  ; e = lead
    ld d, 0
    dec de                      ; the clock before its first update: lead - 1
    ld c, 1                     ; channels: commands on the first update
    dec b
    jr z, .clockSet
    ld c, [hl]                  ; with the lead-in: the first update makes it
    inc c                       ; frame 0, the channels wait lead + 1 updates
    ld de, $FFFF
.clockSet
    ld a, e                     ; not playing yet: VBlank leaves it alone
    ld [wSongFrame], a
    ld a, d
    ld [wSongFrame + 1], a
    inc de                      ; the clock's first frame: lead (preview) or 0
    ld hl, wAutoChart           ; the events before it make no sound
    call SkipEventsBefore
    ld hl, wAutoNotes
    call SkipEventsBefore
    pop hl
    push bc                     ; c = first wait
    push hl
    ld de, SONGHDR_SOUNDS
    add hl, de
    ld a, [hli]
    ld [wSoundTable], a
    ld a, [hl]
    ld [wSoundTable + 1], a
    pop hl
    ld de, SONGHDR_AUDIO
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a                     ; hl = audio header (4 channel pointers)
    ld de, wChannels
    ld c, 4
.channel
    ld a, [hli]
    ld [de], a
    inc de
    ld a, [hli]
    ld [de], a
    inc de
    push hl
    ld hl, AudioChannelTemplate
    ld b, AudioChannelTemplate.end - AudioChannelTemplate
.copy
    ld a, [hli]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
    inc de                      ; CH_SFX: the silencing below clears it
    inc de
    pop hl
    dec c
    jr nz, .channel
    pop bc
    ld hl, wChannels + CH_WAIT
    ld de, CH_SIZEOF
    ld b, 4
.wait
    ld [hl], c
    add hl, de
    dec b
    jr nz, .wait
    ld a, [wChannels + CH_SFX]  ; a menu sound may ring out in the lead-in,
    cp c                        ; but it never takes a note's place
    jr c, .keepSE
    xor a
    ld [wSEActive], a
.keepSE
    call SilenceSong
    xor a
    ld [wWaveLoaded], a         ; other song bank: wave RAM must be reloaded
    ld [wWaveLoaded + 1], a
    ld a, $FF
    ld [wMusicPan], a
    ld a, 1
    ld [wPanDirty], a
    ld [wAudioPlaying], a       ; last: now VBlank may play it
    ret

AudioStopSong::
    xor a
    ld [wAudioPlaying], a
    ld [wAudioPaused], a
    ld [wAutoChart], a
    ld [wAutoChart + 1], a
    ld [wAutoNotes], a
    ld [wAutoNotes + 1], a
    ld [wSoundTable], a         ; the song bank may go away
    ld [wSoundTable + 1], a
    call SilenceSong
    ld a, $FF
    ld [wMusicPan], a
    ld a, 1
    ld [wPanDirty], a
    ret

; Freeze music, player sounds and the clock; mute the output.
AudioPause::
    ld a, 1
    ld [wAudioPaused], a        ; first, so VBlank stops touching NR51
    xor a
    ldh [rNR51], a
    ret

; Continue exactly where AudioPause stopped. Output comes back on the next
; AudioUpdate, together with the next frame of music.
AudioResume::
    ld a, 1
    ld [wPanDirty], a
    xor a
    ld [wAudioPaused], a
    ret

; Silence all channels and cancel player sounds. SilenceSong: but a menu
; sound (pulse 1) plays on.
SilenceSong:
    ld b, CH_PULSE1 + 1
    ld a, [wSEActive]
    and a
    jr nz, SilenceAll.loop
SilenceAll:
    ld b, CH_PULSE1
.loop
    ld a, b
    swap a
    add LOW(wChannels) + CH_SFX
    ld l, a
    ld h, HIGH(wChannels)
    ld [hl], 0
    call SilenceChannel
    inc b
    ld a, b
    cp 4
    jr nz, .loop
    ret

; b = channel. Turns its DAC off (the channel stops; NR52 bit clears).
; Clobbers a, c.
SilenceChannel:
    ld a, b
    cp CH_WAVE
    jr z, .wave
    add a
    add a
    add b
    add LOW(rNR12)              ; NR12, NR22, -, NR42
    ld c, a
    xor a
    ldh [c], a
    ret
.wave
    xor a
    ldh [rNR30], a
    ret

; ---------------------------------------------------------------------------
; Once per frame, from VBlank: advance the clock, then play that frame's
; events (player sound ends, channel bytecode).
; ---------------------------------------------------------------------------
; Bank-safe wrapper: the song data is read from the song's bank, whatever
; bank the interrupted code had mapped.
AudioUpdate::
    ldh a, [hCurROMBank]
    push af
    ld a, [wAudioBank]
    rombank
    call AudioUpdateInner
    pop af
    rombank
    ret

AudioUpdateInner:
    ld a, [wAudioDebugCmd]      ; test mailbox: 1 pause, 2 resume, 3 stop
    and a
    call nz, DebugCommand
    ld a, [wAudioPaused]
    and a
    ret nz
    ld a, [wPanDirty]
    and a
    jr z, .panDone
    xor a
    ld [wPanDirty], a
    ld a, [wMusicPan]
    ldh [rNR51], a
.panDone
    ld a, [wAudioPlaying]
    and a
    jr z, .clockDone
    ld hl, wSongFrame
    inc [hl]
    jr nz, .clockDone
    inc hl
    inc [hl]
.clockDone
    ld a, LOW(wChannels)
    ldh [hAudBase], a
    xor a
    ldh [hAudCh], a
.loop
    call UpdateChannel
    ldh a, [hAudBase]
    add CH_SIZEOF
    ldh [hAudBase], a
    ldh a, [hAudCh]
    inc a
    ldh [hAudCh], a
    cp 4
    jr nz, .loop
    ; Test mailbox: a sound requested now behaves like one requested by the
    ; main loop right after this VBlank.
    ld a, [wAudioDebugRequest]
    and a
    ret z
    xor a
    ld [wAudioDebugRequest], a
    ld a, [wAudioDebugSound]
    jp AudioPlaySound

; ---------------------------------------------------------------------------
; Once per frame, from the main loop: play the auto sounds due now. In a
; preview first the sound of every chart note and hold start (wAutoChart),
; the way the player's hit would sound, then (play and preview) every auto
; note (wAutoNotes). The core calls it a few scanlines after the VBlank
; that played the music's notes of this frame: on the song select before
; MenuUpdate, in play right after PlayfieldUpdate, which reads the joypad
; first (VBlank may already end late: nothing else goes before that).
; A frame the main loop missed (an Update longer than a frame) plays its
; sounds late, on the next call. Paused: nothing (the clock waits too).
; ---------------------------------------------------------------------------
AudioAutoUpdate::
    ld a, [wAudioPlaying]
    and a
    ret z
    ld a, [wAudioPaused]
    and a
    ret nz
    di                          ; VBlank moves the clock
    ld a, [wSongFrame]
    ld e, a
    ld a, [wSongFrame + 1]
    ei
    ld d, a                     ; de = now
    and e
    inc a
    ret z                       ; $FFFF: the song's first update hasn't run
    ldh a, [hCurROMBank]
    push af
    ld a, [wAudioBank]
    rombank
    ld hl, wAutoChart           ; 0 in play: the player plays the notes
    call AutoWalk
    ld hl, wAutoNotes
    call AutoWalk
    pop af
    rombank
    ret

; hl = wAutoChart or wAutoNotes (the next event of a chart or auto note
; list, 0 = none), de = now: play the sound of each note, hold start and auto
; note at or before now (at most MAX_AUTO_EVENTS events), and move the
; pointer past them. Keeps de.
AutoWalk:
    push hl                     ; the pointer, for the end
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ld b, MAX_AUTO_EVENTS
.event
    ld a, h
    or l
    jr z, .save                 ; off, or the list has ended
    ld a, e                     ; now - frame
    sub [hl]
    inc hl
    ld a, d
    sbc [hl]
    dec hl
    jr c, .save                 ; after now: wait for it
    push hl
    inc hl
    inc hl
    ld a, [hli]                 ; type
    cp CHART_AUTO
    jr z, .play                 ; sound
    inc hl
    cp CHART_NOTE
    jr z, .play                 ; combo, sound
    inc hl
    inc hl
    cp CHART_HOLD
    jr nz, .next                ; keysound (chart_end: NextListEvent ends it)
.play                           ; (hold: dir, dw end, sound) hl -> sound
    ld a, [hl]
    push bc
    push de
    call AudioPlaySoundInner    ; the song's bank is mapped
    pop de
    pop bc
.next
    pop hl
    call NextListEvent
    dec b
    jr nz, .event
.save                           ; hl = next event (0 = done)
    ld b, h
    ld c, l
    pop hl
    ld [hl], c
    inc hl
    ld [hl], b
    ret

; hl = wAutoChart or wAutoNotes, de = a song frame: move that list's pointer
; past its events before that frame (a preview starts after the lead-in).
; The song's bank is mapped. Keeps bc, de.
SkipEventsBefore:
    push bc
    push hl
    ld a, [hli]
    ld h, [hl]
    ld l, a
.event
    ld a, h
    or l
    jr z, .save                 ; none, or the list has ended
    ld a, [hli]                 ; frame - de
    sub e
    ld a, [hld]
    sbc d
    jr nc, .save                ; at or after that frame
    call NextListEvent
    jr .event
.save
    ld b, h
    ld c, l
    pop hl
    ld [hl], c
    inc hl
    ld [hl], b
    pop bc
    ret

; hl = an event of a chart or auto note list -> hl = the next event, 0 after
; chart_end. Keeps bc, de.
NextListEvent:
    inc hl
    inc hl
    ld a, [hli]                 ; type
    cp CHART_END
    jr z, .end
    cp CHART_AUTO
    jr z, .one                  ; auto: sound
    cp CHART_HOLD
    jr nz, .two                 ; note, keysound: combo, sound
    inc hl                      ; hold: dir, dw end, sound
    inc hl
.two
    inc hl
.one
    inc hl
    ret
.end
    ld hl, 0
    ret

DebugCommand:
    ld b, a
    xor a
    ld [wAudioDebugCmd], a
    ld a, b
    dec a
    jp z, AudioPause
    dec a
    jp z, AudioResume
    dec a
    jp z, AudioStopSong
    ret

; One channel's frame. hAudBase/hAudCh select the channel.
UpdateChannel:
    chfield CH_SFX
    ld a, [hl]
    and a
    jr z, .music
    dec [hl]
    jr nz, .music
    ldh a, [hAudCh]             ; player sound over: silence until the
    ld b, a                     ; music's next note
    ASSERT CH_PULSE1 == 0
    and a
    jr nz, .over
    ld [wSEActive], a           ; (or a menu sound)
.over
    call SilenceChannel
.music
    ld a, [wAudioPlaying]
    and a
    ret z
    chfield CH_WAIT
    dec [hl]
    ret nz
    dec hl
    ld a, [hld]
    and a
    ret z                       ; channel unused or ended
    ld d, a
    ld e, [hl]                  ; de = bytecode pointer
    ld b, MAX_CMDS + 1
.next
    dec b
    jr z, .yield
    ld a, [de]
    inc de
    cp AUD_REST
    jr c, .note
    cp AUD_END
    jp z, .end
    sub AUD_REST
    cp (.tableEnd - .table) / 2
    jr nc, .next                ; unknown opcode: skip the byte
    add a
    add LOW(.table)
    ld l, a
    adc HIGH(.table)
    sub l
    ld h, a
    ld a, [hli]
    ld h, [hl]
    ld l, a
    jp hl

.table
    dw .rest                    ; $80 AUD_REST
    dw .tie                     ; $81 AUD_TIE
    dw .dutyEnv                 ; $82 AUD_DUTY_ENV
    dw .waveInst                ; $83 AUD_WAVE
    dw .noiseHit                ; $84 AUD_NOISE
    dw .envelope                ; $85 AUD_ENV
    dw .pan                     ; $86 AUD_PAN
    dw .loopBegin               ; $87 AUD_LOOP_BEGIN
    dw .loopEnd                 ; $88 AUD_LOOP_END
    dw .jump                    ; $89 AUD_JUMP
    dw .call                    ; $8A AUD_CALL
    dw .ret                     ; $8B AUD_RET
    dw .sweep                   ; $8C AUD_SWEEP
.tableEnd
    ASSERT (.tableEnd - .table) / 2 == AUD_SWEEP - AUD_REST + 1

.yield                          ; too many commands without a wait
    ld a, 1
    jp SetWait

.note                           ; a = pitch
    ld c, a
    ld a, [de]
    inc de
    call SetWait
.trigger                        ; c = pitch (ignored on noise)
    chfield CH_SFX
    ld a, [hl]
    and a
    ret nz                      ; a player sound owns the channel
    chfield CH_DUTY
    ld a, [hli]
    ld d, a
    ld a, [hli]
    ld e, a                     ; hl -> CH_SWEEP
    ldh a, [hAudCh]
    ld b, a
    cp CH_WAVE
    jr z, .trigWave
    jr nc, .trigNoise
    ld l, [hl]                  ; sweep
    jp TriggerChannel
.trigNoise
    inc hl
    ld c, [hl]                  ; NR43
    jp TriggerChannel
.trigWave
    inc hl
    inc hl
    ld a, [hli]
    ld h, [hl]
    ld l, a                     ; wave pattern
    jp TriggerChannel

.rest
    ld a, [de]
    inc de
    call SetWait
    chfield CH_SFX
    ld a, [hl]
    and a
    ret nz
    ldh a, [hAudCh]
    ld b, a
    jp SilenceChannel

.tie
    ld a, [de]
    inc de
    jp SetWait

.noiseHit
    ld a, [de]
    inc de
    ld c, a
    ldh a, [hAudCh]
    cp CH_NOISE
    jr nz, .tie                 ; not the noise channel: just wait
    chfield CH_NR43
    ld [hl], c
    ld a, [de]
    inc de
    call SetWait
    jr .trigger

.dutyEnv
    ld a, [de]
    inc de
    rrca
    rrca
    and $C0
    ld c, a
    chfield CH_DUTY
    ld [hl], c
    inc hl
    ld a, [de]
    inc de
    ld [hl], a                  ; CH_ENV
    jp .next

.waveInst
    chfield CH_WAVEPTR
    ld a, [de]
    inc de
    ld [hli], a
    ld a, [de]
    inc de
    ld [hl], a
    ld a, [de]
    inc de
    and 3
    swap a
    add a                       ; NR32 bits 6-5
    ld c, a
    chfield CH_DUTY
    ld [hl], c
    jp .next

.envelope
    ld a, [de]
    inc de
    ld c, a
    chfield CH_ENV
    ld [hl], c
    jp .next

.pan                            ; bit0 right, bit1 left
    ld a, [de]
    inc de
    push bc
    ld c, a
    and 2
    add a
    add a
    add a
    ld b, a                     ; left -> bit 4
    ld a, c
    and 1
    or b
    ld c, a                     ; NR51 bits for channel 0
    ld b, ~$11                  ; mask that clears channel 0's bits
    ldh a, [hAudCh]
    and a
    jr z, .panShifted
.panShift
    sla c
    rlc b
    dec a
    jr nz, .panShift
.panShifted
    ld a, [wMusicPan]
    and b
    or c
    ld [wMusicPan], a
    ldh [rNR51], a
    pop bc
    jp .next

.loopBegin
    ld a, [de]
    inc de
    ld c, a
    chfield CH_LOOPCNT
    ld [hl], c
    chfield CH_LOOPPTR
    ld [hl], e
    inc hl
    ld [hl], d
    jp .next

.loopEnd
    chfield CH_LOOPCNT
    ld a, [hl]
    and a
    jp z, .next                 ; no loop open
    dec [hl]
    jp z, .next                 ; last pass done
    chfield CH_LOOPPTR
    ld a, [hli]
    ld d, [hl]
    ld e, a
    jp .next

.jump
    ld a, [de]
    inc de
    ld c, a
    ld a, [de]
    ld d, a
    ld e, c
    jp .next

.call
    ld a, [de]
    inc de
    ld c, a
    ld a, [de]
    inc de
    push af
    chfield CH_RETPTR
    ld [hl], e
    inc hl
    ld [hl], d
    pop af
    ld d, a
    ld e, c
    jp .next

.ret
    chfield CH_RETPTR
    ld a, [hli]
    ld d, [hl]
    ld e, a
    jp .next

.sweep
    ld a, [de]
    inc de
    ld c, a
    chfield CH_SWEEP
    ld [hl], c
    jp .next

.end
    chfield CH_PTR + 1
    ld [hl], 0
    chfield CH_SFX
    ld a, [hl]
    and a
    ret nz
    ldh a, [hAudCh]
    ld b, a
    jp SilenceChannel

; a = frames until the next command; also saves de as the bytecode pointer.
; Keeps bc, de.
SetWait:
    ld h, a
    ldh a, [hAudBase]
    or CH_WAIT
    ld l, a
    ld a, h
    ld h, HIGH(wChannels)
    ld [hld], a                 ; CH_WAIT
    ld [hl], d                  ; CH_PTR + 1
    dec hl
    ld [hl], e                  ; CH_PTR
    ret

; ---------------------------------------------------------------------------
; Start a note on channel b.
;   c = pitch (C_2 = 0 .. B_7 = 71); noise: c = NR43
;   d = pulse: NRx1 (duty << 6); wave: NR32 (volume << 5)
;   e = NRx2 envelope (pulse, noise)
;   l = NR10 sweep (pulse 1); wave: hl = pattern (0 = keep wave RAM)
; Clobbers everything.
; ---------------------------------------------------------------------------
TriggerChannel:
    push hl
    ld a, b
    add LOW(wAudioTrigCount)
    ld l, a
    ld h, HIGH(wAudioTrigCount)
    inc [hl]
    pop hl
    ld a, b
    cp CH_WAVE
    jr z, .wave
    jr nc, .noise
    and a
    jr nz, .pulse
    ld a, l
    ldh [rNR10], a
.pulse
    push de
    ld l, c
    ld h, 0
    add hl, hl
    ld de, AudioPeriods
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a                     ; hl = period
    pop de
    call DebugPeriod
    ld a, b
    add a
    add a
    add b
    add LOW(rNR11)              ; NR11 or NR21
    ld c, a
    ld a, d
    ldh [c], a                  ; duty
    inc c
    ld a, e
    ldh [c], a                  ; envelope
    inc c
    ld a, l
    ldh [c], a                  ; period low
    inc c
    ld a, h
    or NOTE_TRIGGER
    ldh [c], a                  ; period high + trigger
    ret

.noise
    ld a, e
    ldh [rNR42], a
    ld a, c
    ldh [rNR43], a
    ld a, NOTE_TRIGGER
    ldh [rNR44], a
    ld l, c
    ld h, 0
    jr DebugPeriod

.wave
    ld a, h
    or l
    jr z, .waveReady
    ld a, [wWaveLoaded]
    cp l
    jr nz, .loadWave
    ld a, [wWaveLoaded + 1]
    cp h
    jr z, .waveReady
.loadWave
    ld a, l
    ld [wWaveLoaded], a
    ld a, h
    ld [wWaveLoaded + 1], a
    xor a
    ldh [rNR30], a              ; DAC off before touching wave RAM
    push bc
    ld c, LOW(_AUD3WAVERAM)
    REPT 16
    ld a, [hli]
    ldh [c], a
    inc c
    ENDR
    pop bc
.waveReady
    ld a, WAVE_DAC_ON
    ldh [rNR30], a
    ld a, d
    ldh [rNR32], a
    ld a, c
    add 12                      ; see AudioPeriods
    ld l, a
    ld h, 0
    add hl, hl
    ld de, AudioPeriods
    add hl, de
    ld a, [hli]
    ld h, [hl]
    ld l, a
    ldh [rNR33], a
    ld a, h
    or NOTE_TRIGGER
    ldh [rNR34], a
    ; fall through

; Test hook: wAudioPeriod[b] = hl. Keeps bc, de, hl.
DebugPeriod:
    push de
    ld a, b
    add a
    add LOW(wAudioPeriod)
    ld e, a
    ld d, HIGH(wAudioPeriod)
    ld a, l
    ld [de], a
    inc e
    ld a, h
    ld [de], a
    pop de
    ret

; ---------------------------------------------------------------------------
; a = sound ID: play entry a of the song's sound table on its channel.
; SOUND_NONE ($FF) plays the built-in off sound; SOUND_SILENT ($FE) plays
; nothing. The sound owns the channel
; for its frame count; a new sound on the same channel replaces it.
; Safe to call from the main loop (VBlank may interrupt it): the channel is
; claimed before its registers are touched. Ignored while paused.
; ---------------------------------------------------------------------------
AudioPlaySound::
    ld c, a
    ldh a, [hCurROMBank]
    push af
    ld a, [wAudioBank]
    rombank
    ld a, c
    call AudioPlaySoundInner
    pop af
    rombank
    ret

AudioPlaySoundInner:
    cp SOUND_SILENT
    ret z
    ld c, a
    ld a, [wAudioPaused]
    and a
    ret nz
    ld a, c
    ld hl, AudioOffSound
    cp SOUND_NONE
    jr z, .entry
    ld a, [wSoundTable]
    ld e, a
    ld a, [wSoundTable + 1]
    ld d, a
    or e
    ret z                       ; no song: only the off sound exists
    ld l, c
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, de
.entry
    ld a, [hli]
    and 3
    ld b, a                     ; channel
    swap a
    add LOW(wChannels) + CH_SFX
    ld e, a
    ld d, HIGH(wChannels)
    ld a, $FF                   ; claim: VBlank can't end it before we finish
    ld [de], a
    push de
    ld a, [hli]
    ld c, a                     ; pitch or NR43
    ld a, [hli]
    push af                     ; frames
    ld a, [hli]
    ld d, a                     ; duty or wave volume
    ld a, [hli]
    ld e, a                     ; envelope
    inc hl
    ld a, [hli]
    ld h, [hl]
    ld l, a                     ; wave pattern (0 = keep)
    ld a, b
    cp CH_WAVE
    ld a, d
    jr z, .waveVolume
    rrca
    rrca
    and $C0
    ld d, a
    ld a, b
    and a
    jr nz, .trigger
    ld l, a                     ; pulse 1: sweep off
    ld [wSEActive], a           ; it replaces a menu sound
    jr .trigger
.waveVolume
    and 3
    swap a
    add a
    ld d, a
.trigger
    call TriggerChannel
    pop af
    pop hl
    ld [hl], a                  ; CH_SFX = frames
    ret

; a = SE_*: play a menu sound, on pulse 1. It takes the channel like a
; player sound, and plays on through AudioStopSong (screen changes). Callable
; from the main loop and from banked code. Ignored while paused.
AudioPlaySE::
    ld c, a
    ld a, [wAudioPaused]
    and a
    ret nz
    ld a, [wAudioPlaying]       ; a song pans as it likes; the menu is centered
    and a
    jr nz, .panned
    dec a                       ; $FF. VBlank writes wMusicPan ($FF too) if any
    ldh [rNR51], a
.panned
    ld a, c
    add a
    add a
    add c                       ; * 5
    add LOW(AudioMenuSounds)
    ld l, a
    adc HIGH(AudioMenuSounds)
    sub l
    ld h, a
    ld a, $FF                   ; claim: VBlank can't end it before we finish
    ld [wChannels + CH_PULSE1 * CH_SIZEOF + CH_SFX], a
    ld [wSEActive], a
    ld a, [hli]
    ld b, a                     ; NR10
    ld a, [hli]
    ld d, a                     ; NR11
    ld a, [hli]
    ld e, a                     ; NR12
    ld a, [hli]
    ld c, a                     ; pitch
    ld a, [hl]
    push af                     ; frames
    ld l, b
    ld b, CH_PULSE1
    call TriggerChannel
    pop af
    ld [wChannels + CH_PULSE1 * CH_SIZEOF + CH_SFX], a
    ret

; Channel defaults at song start (everything between CH_PTR and CH_SFX).
AudioChannelTemplate:
    db 1                        ; CH_WAIT: set by StartSong (lead + 1, or 1)
    dw 0                        ; CH_LOOPPTR
    db 0                        ; CH_LOOPCNT (no loop open)
    dw 0                        ; CH_RETPTR
    db $A0                      ; CH_DUTY: pulse duty 50% (bits 7-6), wave volume 100% (bits 6-5)
    db $F3                      ; CH_ENV
    db 0                        ; CH_SWEEP (off)
    db $44                      ; CH_NR43
    dw AudioDefaultWave         ; CH_WAVEPTR
.end
    ASSERT .end - AudioChannelTemplate == CH_SFX - CH_WAIT
    ASSERT CH_SIZEOF - CH_SFX == 2

; ---------------------------------------------------------------------------
SECTION "Audio WRAM", WRAM0, ALIGN[6]
wAudioRAM:
wChannels:      ds 4 * CH_SIZEOF    ; must stay first (64-byte aligned)
; Test hooks (16-byte aligned block, page-safe indexing)
wAudioTrigCount::   ds 4        ; +1 on every note trigger, per channel
wAudioPeriod::      ds 4 * 2    ; last period written per channel (noise: NR43)
wAudioDebugSound::  db          ; sound ID to play ...
wAudioDebugRequest:: db         ; ... when this is non-zero (polled by AudioUpdate)
wAudioDebugCmd::    db          ; 1 = AudioPause, 2 = AudioResume, 3 = AudioStopSong
    ASSERT HIGH(wAudioTrigCount) == HIGH(wAudioPeriod + 7)

wSongFrame::    dw              ; the song clock: frame now playing
wAudioPlaying:: db              ; 1 while a song runs (also while paused)
wAudioPaused::  db
wSoundTable:    dw              ; current song's sound table, 0 = none
wWaveLoaded:    dw              ; pattern now in wave RAM, 0 = unknown
wMusicPan:      db              ; NR51 as the music wants it
wPanDirty:      db              ; write wMusicPan to NR51 on the next update
wAutoChart::    dw              ; preview autoplay: next chart event, 0 = off
wAutoNotes::    dw              ; next auto note (list event), 0 = none
wSEActive::     db              ; non-zero while a menu sound has pulse 1
wAudioRAM.end:

SECTION "Audio HRAM", HRAM
hAudBase:   db                  ; LOW address of the current channel block
hAudCh:     db                  ; current channel 0-3

SECTION "Audio bank", WRAM0
wAudioBank:: db              ; ROM bank of the playing song (mapped by AudioUpdate)
