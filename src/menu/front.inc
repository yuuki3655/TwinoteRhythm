; Front end (title, song select, results, options): shared definitions.
; All front-end code and graphics live in one ROMX bank: every file uses the
; section fragment FRONT_SECTION, so the linker keeps them together and code
; can read its graphics directly. The core calls the screens with farcall.

IF !DEF(FRONT_INC)
DEF FRONT_INC EQU 1

INCLUDE "src/menu/menu_gfx.inc"

MACRO front_section
    SECTION FRAGMENT "Front end", ROMX
ENDM

DEF FRONT_LCDC EQU LCDCF_ON | LCDCF_BGON | LCDCF_OBJON | LCDCF_BLK01 | LCDCF_BG9800

; Row buffer: up to ROWBUF_ROWS screen rows (32 bytes each) built in WRAM by
; the Update routine and copied to map $9800 by FrontRowsVBlank (GDMA).
DEF ROWBUF_ROWS  EQU 14
DEF ROWBUF_BYTES EQU ROWBUF_ROWS * 32

; OAM attribute bits (hardware.inc has none yet)
DEF OAMB_BANK1 EQU 3
DEF OAMB_XFLIP EQU 5
DEF OAMF_BANK1 EQU 1 << OAMB_BANK1
DEF OAMF_XFLIP EQU 1 << OAMB_XFLIP

DEF REPEAT_DELAY EQU 18         ; frames before a held direction repeats
DEF REPEAT_RATE  EQU 5

ENDC
