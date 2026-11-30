; Minimal Game Boy / Game Boy Color hardware definitions.
; Only what the engine actually uses; extend as needed.

IF !DEF(HARDWARE_INC)
DEF HARDWARE_INC EQU 1

; --- LCD -------------------------------------------------------------
DEF rLCDC EQU $FF40
DEF rSTAT EQU $FF41
DEF rSCY  EQU $FF42
DEF rSCX  EQU $FF43
DEF rLY   EQU $FF44

DEF LCDCF_OFF     EQU %00000000
DEF LCDCF_ON      EQU %10000000
DEF LCDCF_BGON    EQU %00000001
DEF LCDCF_OBJON   EQU %00000010
DEF LCDCF_BLK01   EQU %00010000 ; BG/Win tiles at $8000
DEF LCDCF_BG9800  EQU %00000000

DEF SCRN_Y EQU 144              ; first VBlank scanline

; --- CGB palettes ----------------------------------------------------
DEF rBCPS EQU $FF68             ; BG palette index
DEF rBCPD EQU $FF69             ; BG palette data
DEF rOCPS EQU $FF6A             ; OBJ palette index
DEF rOCPD EQU $FF6B             ; OBJ palette data
DEF BCPSF_AUTOINC EQU %10000000

; --- CGB misc --------------------------------------------------------
DEF rKEY1 EQU $FF4D             ; speed switch
DEF rVBK  EQU $FF4F             ; VRAM bank
DEF rSVBK EQU $FF70             ; WRAM bank
DEF rHDMA1 EQU $FF51            ; DMA source high
DEF rHDMA2 EQU $FF52            ; DMA source low
DEF rHDMA3 EQU $FF53            ; DMA destination high
DEF rHDMA4 EQU $FF54            ; DMA destination low
DEF rHDMA5 EQU $FF55            ; DMA length/mode/start

; --- Interrupts ------------------------------------------------------
DEF rIF EQU $FF0F
DEF rIE EQU $FFFF
DEF IEF_VBLANK EQU %00000001
DEF IEF_STAT   EQU %00000010
DEF IEF_TIMER  EQU %00000100

DEF rLYC EQU $FF45
DEF rDMA EQU $FF46
DEF rWY  EQU $FF4A
DEF rWX  EQU $FF4B
DEF STATF_LYC EQU %01000000     ; STAT interrupt on LY == LYC

; --- Joypad ----------------------------------------------------------
DEF rP1 EQU $FF00
DEF P1F_GET_DPAD EQU %00100000  ; write to select the D-pad
DEF P1F_GET_BTN  EQU %00010000  ; write to select the buttons
DEF P1F_GET_NONE EQU %00110000

; Combined pad byte (buttons in the low nibble, D-pad in the high nibble).
; Used for hJoyHeld/hJoyPressed AND for chart "combo" bytes.
DEF PADB_A      EQU 0
DEF PADB_B      EQU 1
DEF PADB_SELECT EQU 2
DEF PADB_START  EQU 3
DEF PADB_RIGHT  EQU 4
DEF PADB_LEFT   EQU 5
DEF PADB_UP     EQU 6
DEF PADB_DOWN   EQU 7
DEF PAD_A      EQU 1 << PADB_A
DEF PAD_B      EQU 1 << PADB_B
DEF PAD_SELECT EQU 1 << PADB_SELECT
DEF PAD_START  EQU 1 << PADB_START
DEF PAD_RIGHT  EQU 1 << PADB_RIGHT
DEF PAD_LEFT   EQU 1 << PADB_LEFT
DEF PAD_UP     EQU 1 << PADB_UP
DEF PAD_DOWN   EQU 1 << PADB_DOWN
DEF PAD_BUTTONS EQU $0F
DEF PAD_DPAD    EQU $F0

; --- Audio --------------------------------------------------------------
DEF rNR10 EQU $FF10
DEF rNR11 EQU $FF11
DEF rNR12 EQU $FF12
DEF rNR13 EQU $FF13
DEF rNR14 EQU $FF14
DEF rNR21 EQU $FF16
DEF rNR22 EQU $FF17
DEF rNR23 EQU $FF18
DEF rNR24 EQU $FF19
DEF rNR30 EQU $FF1A
DEF rNR31 EQU $FF1B
DEF rNR32 EQU $FF1C
DEF rNR33 EQU $FF1D
DEF rNR34 EQU $FF1E
DEF rNR41 EQU $FF20
DEF rNR42 EQU $FF21
DEF rNR43 EQU $FF22
DEF rNR44 EQU $FF23
DEF _AUD3WAVERAM EQU $FF30      ; 16 bytes of wave pattern
DEF rNR50 EQU $FF24             ; master volume
DEF rNR51 EQU $FF25             ; panning
DEF rNR52 EQU $FF26             ; sound on/off

; --- MBC5 ------------------------------------------------------------
DEF rROMB0 EQU $2000            ; ROM bank low 8 bits
DEF rROMB1 EQU $3000            ; ROM bank bit 8

; --- Memory ----------------------------------------------------------
DEF _VRAM     EQU $8000
DEF _VRAM_END EQU $A000

ENDC
