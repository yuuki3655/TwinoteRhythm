; Core conventions shared by every module. See docs/engine-contract.md.

IF !DEF(CORE_INC)
DEF CORE_INC EQU 1

; Map ROM bank A into $4000-$7FFF and remember it in hCurROMBank.
; During a song, the song's bank stays mapped the whole time; only switch
; banks outside play (e.g. while loading graphics), and restore it after.
MACRO rombank
    ldh [hCurROMBank], a
    ld [rROMB0], a
ENDM

; Game states (hGameState)
DEF STATE_MENU    EQU 0         ; song select (front end)
DEF STATE_PLAY    EQU 1         ; playfield + scene
DEF STATE_RESULTS EQU 2         ; results (front end)
DEF STATE_TITLE   EQU 3         ; title screen (front end)
DEF STATE_OPTIONS EQU 4         ; options / calibration (front end)

; Menu sounds (AudioPlaySE)
DEF SE_MOVE       EQU 0         ; the cursor moves
DEF SE_CHANGE     EQU 1         ; a value, the difficulty or the album changes
DEF SE_CONFIRM    EQU 2
DEF SE_BACK       EQU 3
DEF NUM_SES       EQU 4
DEF SE_MAX_FRAMES EQU 18        ; no menu sound is longer

; Call a routine in any ROM bank from ROM0 or banked code; the previous bank
; is mapped again afterwards. Clobbers a, b, hl before the call (the target
; gets no register arguments) and af after it.
MACRO farcall
    ld a, BANK(\1)
    ld hl, \1
    call FarCall
ENDM

; MBC5 cartridge RAM (8 KiB, battery backed)
DEF rRAMG        EQU $0000      ; write $0A to enable SRAM, $00 to disable
DEF rRAMB        EQU $4000      ; SRAM bank
DEF CART_SRAM_ENABLE  EQU $0A
DEF CART_SRAM_DISABLE EQU $00
DEF _SRAM        EQU $A000

; Save record (wSaveRecord), filled by SaveReadRecord / given to SaveWriteResult
DEF SAVE_RECORD_SIZE  EQU 8
DEF SAVEREC_SCORE     EQU 0     ; 4 bytes BCD, low byte first
DEF SAVEREC_RANK      EQU 4     ; 0 S .. 4 D, $FF = never played
DEF SAVEREC_FLAGS     EQU 5     ; bit 0 cleared, bit 1 full combo
DEF SAVEREC_PLAYS     EQU 6     ; dw
DEF SAVEF_CLEARED     EQU 1
DEF SAVEF_FULL_COMBO  EQU 2

; Shadow OAM (wShadowOAM, copied every VBlank). Slot ownership in play:
DEF OAM_COUNT        EQU 40
DEF OAM_SCENE_FIRST  EQU 0      ; scene: slots 0-31
DEF OAM_SCENE_COUNT  EQU 32
DEF OAM_PLAY_FIRST   EQU 32     ; playfield: slots 32-39
DEF OAM_PLAY_COUNT   EQU 8

ENDC
