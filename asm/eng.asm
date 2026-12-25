; Geppy-X English engine. Assembled by tools/engine.py (armips -erroronwarning), notes in docs/re/engine.md.
;   EXE    patched copy of SLPS_019.9x: hook sites and a small resident stub in the dead debug menu's code
;   ENG    \ENG.BIN, loaded at ENG_BASE with every module: subtitles for movies (STR) and stage voices (XA)
; R3000: a loaded register can't be used by the next instruction, jump delay slots included.
.psx

; --- game routines and data (docs/re/flow.md, movies.md, text.md)
LoadFile    equ 0x8001EC94      ; (name, dest) blocking read of a whole file
LoadImage   equ 0x800522BC      ; (RECT *, data)
GsDrawOt    equ 0x80043DF4      ; (GsOT *)
FULLWIDTH   equ 0x80012A7C      ; full-width codes of the ROM font, ASCII 0x21.. first, 2 bytes each
HALF_MODE   equ 0x2EC           ; $gp: half-width mode of the card text row
VOICE_ID    equ 0x0C            ; $gp: voice track playing (1-188)
VOICE_ON    equ 0x27A           ; $gp: 1 while it plays
VOICE_LEN   equ 0x278           ; $gp: its length in sectors (150 a second)
VOICE_LEFT  equ 0x26C           ; $gp: sectors left
BUF_X       equ 0x801B9760      ; s16[2] x of the two display buffers
BUF_Y       equ 0x801B9764      ; s16[2] y
BUF_IDX     equ 0x801B97FC      ; s16 buffer being drawn

; --- our memory: above the largest overlay (ends 0x801F6B60), below the deepest stack seen (0x801FDB98)
ENG_BASE    equ 0x801F6C00
XA_CUE      equ 0               ; `state`, the first words of ENG.BIN
MV_CUE      equ 4
MV_ON       equ 8
SUB_TOP     equ 12
ENG_MARK    equ 0x10
ENG_DISC    equ 0x14
ENG_END     equ 0x801FB800      ; the file may not pass this
FILL        equ 0x801FB800      ; 32 rows x 40 bytes, 1 bit a pixel: glyphs
OUTL        equ 0x801FBD00      ; the same, glyphs grown by one pixel
TEX         equ 0x801FC200      ; 14 rows x 96 bytes: 4-bit texture, one bit per layer
PKT         equ 0x801FC740      ; 2 x 0x2E0: sprite packets per display buffer
TEXT        equ 0x801FCD00      ; 256 bytes: an unpacked voice cue (ends 0x801FCE00)

STRIDE      equ 40
GROWS       equ 14              ; glyph rows (subfont.ROWS)
PITCH       equ 15              ; line pitch (subfont.PITCH)
VOICES      equ 188
MAGIC       equ 0x53425547      ; "GUBS" in a movie frame's padding, then u32 cue id (0 = clear), then the text
MOVIE_Y     equ 196             ; screen row of FILL row 0
VOICE_Y     equ 150             ; above the stage HUD
TOP_Y       equ 12              ; for lines that start with ^; the endings' credits begin at row 42

; free VRAM in stages (docs/re/engine.md): texture 48x14 at (272,482), palettes 32x4 at (272,501)
TEX_X       equ 272
TEX_Y       equ 482
PAL_Y       equ 501

; ================================================================ executable
.open EXE_FILE, 0x8000F800

.org 0x8001F808                 ; overlay loader: read our file too
    jal     load_stub

.org 0x80028A54                 ; card text: next character
    j       card_char
    nop

.org 0x80019D0C                 ; movie: a frame's data is ready (returns its address)
    lw      a0, 0x10(fp)
    lw      a1, 0x14(fp)
    jal     movie_frame
    nop
    nop

.org 0x8001994C                 ; movie: a decoded 16-pixel strip goes to VRAM
    jal     strip_hook

.org 0x80015000                 ; stage: draw the frame
    jal     ot_hook
.org 0x8001573C
    jal     ot_hook

.org 0x8001575C                 ; the unreferenced debug menu's code
.area 0x80015A70-0x8001575C
load_stub:                      ; a0 name, a1 dest
    addiu   sp, sp, -0x20
    sw      ra, 0x1C(sp)
    sw      a0, 0x10(sp)
    sw      a1, 0x14(sp)
    lb      t0, 0x178(gp)       ; stage id: stages 1-4 are on disc 1, 5-6 on 2, 7 on 3, 8 on 4, 0x30 and up on 3
    la      t1, stage_disc
    slti    t2, t0, 0x30
    beqz    t2, @@wanted
    li      t4, 3
    andi    t0, t0, 0x0F
    srl     t0, t0, 1
    addu    t0, t0, t1
    lbu     t4, 0(t0)
@@wanted:
    li      t0, ENG_BASE
    lw      t1, ENG_MARK(t0)
    li      t2, 0x31474E45      ; "ENG1": the engine is in memory
    bne     t1, t2, @@load
    lw      t3, ENG_DISC(t0)
    nop
    beq     t3, t4, @@loaded    ; and holds this disc's voices: save the seek to the end of the disc (a second)
@@load:
    la      a0, eng_name
    li      a1, ENG_BASE        ; two instructions: not in the delay slot
    jal     LoadFile
    nop
@@loaded:
    li      t0, ENG_BASE        ; no cue on screen: a new module may have cleared VRAM
    sw      zero, XA_CUE(t0)
    sw      zero, MV_CUE(t0)
    sw      zero, MV_ON(t0)
    lw      a0, 0x10(sp)
    lw      a1, 0x14(sp)
    jal     LoadFile
    nop
    lw      ra, 0x1C(sp)
    nop
    jr      ra
    addiu   sp, sp, 0x20

card_char:                      ; s2 text, s5 = 1; a one-byte character draws the half-width glyph of its full-width code
    lbu     v0, 0(s2)
    nop
    sltiu   v1, v0, 0x80
    beqz    v1, @@double
    sltiu   v1, v0, 0x21
    sh      s5, HALF_MODE(gp)
    beqz    v1, @@glyph
    addiu   v1, v0, -0x20
    beqz    v1, @@next          ; a space
    ori     s0, zero, 0x8140
    j       0x80028AA4          ; NUL or newline: stay on it, so blanks fill the rest of the row
    nop
@@glyph:
    addiu   v0, v0, -0x21
    sll     v0, v0, 1
    lui     v1, hi(FULLWIDTH)
    addu    v1, v1, v0
    lbu     v0, lo(FULLWIDTH)(v1)
    lbu     s0, lo(FULLWIDTH)+1(v1)
    sll     v0, v0, 8
    or      s0, s0, v0
@@next:
    j       0x80028AA4
    addiu   s2, s2, 1
@@double:
    lbu     v1, 1(s2)
    j       0x80028A60
    sll     v0, v0, 8

stage_disc: .byte 1, 1, 1, 1, 2, 2, 3, 4
eng_name:
    .asciiz "\\ENG.BIN;1"
    .align 4
.endarea
.close

; ================================================================ ENG.BIN
.create ENG_FILE, ENG_BASE

state:      .word 0             ; cue on screen in a stage (address in xa_data)
            .word 0             ; MV_CUE: cue id on screen in a movie
            .word 0             ; MV_ON
            .word 0             ; SUB_TOP: the text started with ^
            .ascii "ENG1"       ; ENG_MARK
            .word DISC          ; ENG_DISC

; ---------------------------------------------------------------- movies
; a0 frame data, a1 StHEADER (+6 u16 sectors, +12 u32 bytes used). Returns a0.
movie_frame:
    addiu   sp, sp, -0x18
    sw      ra, 0x14(sp)
    sw      s0, 0x10(sp)
    move    s0, a0
    lw      t0, 8(a1)           ; frame number, from 1
    la      t5, state
    sltiu   t0, t0, 4
    beqz    t0, @@running
    lhu     t0, 6(a1)
    sw      zero, MV_CUE(t5)    ; a movie begins: forget the last one's cue
    sw      zero, MV_ON(t5)
@@running:
    lw      t1, 12(a1)
    sll     t2, t0, 11
    sll     t3, t0, 5
    subu    t2, t2, t3          ; 2016 bytes a sector
    subu    t2, t2, t1
    slti    t3, t2, 12
    bnez    t3, @@done          ; no room for a tag in this frame
    addu    t4, a0, t1
    lw      t0, 0(t4)
    li      t1, MAGIC
    bne     t0, t1, @@done
    lw      t2, 4(t4)
    lw      t3, MV_CUE(t5)
    nop
    beq     t2, t3, @@done
    sw      zero, XA_CUE(t5)    ; a movie overwrites VRAM: draw the stage line again afterwards
    sw      t2, MV_CUE(t5)
    beqz    t2, @@done
    sw      zero, MV_ON(t5)
    jal     render
    addiu   a0, t4, 8
    la      t5, state
    li      t0, 1
    sw      t0, MV_ON(t5)
@@done:
    move    v0, s0
    lw      ra, 0x14(sp)
    lw      s0, 0x10(sp)
    jr      ra
    addiu   sp, sp, 0x18

; a0 RECT (x in 16-bit units of a 24-bit picture), a1 16x240 24-bit pixels. Draws the text in, then uploads.
; Runs in the MDEC callback: t registers and v0/v1 only.
strip_hook:
    la      t0, state
    lw      t1, MV_ON(t0)
    lw      t2, SUB_TOP(t0)
    beqz    t1, @@upload
    lhu     t0, 0(a0)
    li      t1, 0xAAAB          ; x / 12 = byte column
    multu   t0, t1
    li      t3, MOVIE_Y*48
    beqz    t2, @@bottom
    addu    t3, a1, t3
    addiu   t3, a1, TOP_Y*48
@@bottom:
    mflo    t0
    srl     t0, t0, 19
    sltiu   t1, t0, STRIDE
    beqz    t1, @@upload
    la      t1, OUTL
    addu    t1, t1, t0
    li      t4, 32
@@row:
    lbu     t5, 0(t1)
    lbu     t7, 1(t1)
    sll     t5, t5, 8
    or      t5, t5, t7
    beqz    t5, @@next_row
    lbu     t6, FILL-OUTL(t1)
    lbu     t7, FILL-OUTL+1(t1)
    sll     t6, t6, 8
    or      t6, t6, t7
    li      t7, 0x8000
    move    t8, t3
@@pixel:
    and     v0, t5, t7
    beqz    v0, @@next_pixel
    and     v1, t6, t7
    sltu    v1, zero, v1
    subu    v1, zero, v1        ; white glyph, black outline
    sb      v1, 0(t8)
    sb      v1, 1(t8)
    sb      v1, 2(t8)
@@next_pixel:
    srl     t7, t7, 1
    bnez    t7, @@pixel
    addiu   t8, t8, 3
@@next_row:
    addiu   t1, t1, STRIDE
    addiu   t4, t4, -1
    bnez    t4, @@row
    addiu   t3, t3, 48
@@upload:
    j       LoadImage
    nop

; ---------------------------------------------------------------- text -> FILL and OUTL
; a0 text: lines split by \n, at most 2; ^ first puts it at the top of the screen.
render:
    addiu   sp, sp, -0x18
    sw      s0, 0x00(sp)
    sw      s1, 0x04(sp)
    sw      s2, 0x08(sp)
    la      t0, FILL
    addiu   t1, t0, STRIDE*32
@@clear:
    sw      zero, 0(t0)
    addiu   t0, t0, 4
    bne     t0, t1, @@clear
    nop
    lbu     t0, 0(a0)
    li      t1, '^'
    bne     t0, t1, @@not_top
    li      t2, 0
    li      t2, 1
    addiu   a0, a0, 1
@@not_top:
    la      t0, state
    sw      t2, SUB_TOP(t0)
    li      s1, 1              ; first glyph row of line 1
    bnez    t2, @@line
    move    t0, a0
@@count:                        ; one line at the bottom goes in the lower slot
    lbu     t1, 0(t0)
    addiu   t0, t0, 1
    beqz    t1, @@single
    li      t2, 10
    bne     t1, t2, @@count
    nop
    j       @@line
    nop
@@single:
    li      s1, 1+PITCH
@@line:                         ; measure, then centre
    move    t0, a0
    li      s2, 0
    la      t3, font_adv-0x20
@@measure:
    lbu     t1, 0(t0)
    addiu   t0, t0, 1
    sltiu   t2, t1, 0x20
    bnez    t2, @@measured
    addu    t1, t1, t3
    lbu     t1, 0(t1)
    j       @@measure
    addu    s2, s2, t1
@@measured:
    li      t0, 321
    subu    s2, t0, s2
    sra     s2, s2, 1           ; x
    sll     t0, s1, 5
    sll     t1, s1, 3
    addu    t0, t0, t1
    la      t1, FILL
    addu    s0, t0, t1          ; first byte of the line's top row
@@char:
    lbu     t0, 0(a0)
    addiu   a0, a0, 1
    beqz    t0, @@outline
    li      t1, 10
    beq     t0, t1, @@newline
    addiu   t0, t0, -0x20
    la      t1, font_adv
    addu    t1, t1, t0
    lbu     t9, 0(t1)           ; advance
    sll     t1, t0, 5
    sll     t2, t0, 2
    subu    t1, t1, t2          ; 28 bytes a glyph
    la      t2, font_rows
    addu    t1, t1, t2
    srl     t2, s2, 3
    addu    t2, t2, s0
    andi    t3, s2, 7
    li      t4, GROWS
@@glyph_row:
    lhu     t5, 0(t1)
    lbu     t6, 0(t2)
    beqz    t5, @@blank
    sll     t5, t5, 8
    srlv    t5, t5, t3
    srl     t7, t5, 16
    or      t6, t6, t7
    sb      t6, 0(t2)
    lbu     t6, 1(t2)
    srl     t7, t5, 8
    or      t6, t6, t7
    sb      t6, 1(t2)
    lbu     t6, 2(t2)
    nop
    or      t6, t6, t5
    sb      t6, 2(t2)
@@blank:
    addiu   t1, t1, 2
    addiu   t4, t4, -1
    bnez    t4, @@glyph_row
    addiu   t2, t2, STRIDE
    j       @@char
    addu    s2, s2, t9
@@newline:
    slti    t0, s1, 1+PITCH
    bnez    t0, @@line          ; a third line is dropped (the build refuses it)
    addiu   s1, s1, PITCH
@@outline:                      ; grow every pixel by one in all 8 directions
    la      t0, FILL+STRIDE
    la      t1, OUTL+STRIDE
    addiu   t9, t0, STRIDE*30
    li      t2, 0               ; column to the left
    lbu     t3, -STRIDE(t0)
    lbu     t4, 0(t0)
    lbu     t5, STRIDE(t0)
    or      t3, t3, t4
    or      t3, t3, t5          ; this column
@@grow:
    lbu     t4, 1-STRIDE(t0)
    lbu     t5, 1(t0)
    lbu     t6, 1+STRIDE(t0)
    or      t4, t4, t5
    or      t4, t4, t6          ; column to the right
    srl     t5, t3, 1
    or      t5, t5, t3
    sll     t6, t3, 1
    or      t5, t5, t6
    sll     t6, t2, 7
    or      t5, t5, t6
    srl     t6, t4, 7
    or      t5, t5, t6
    sb      t5, 0(t1)
    addiu   t0, t0, 1
    move    t2, t3
    move    t3, t4
    bne     t0, t9, @@grow
    addiu   t1, t1, 1
    la      t0, OUTL            ; rows 0 and 31 stay empty
    li      t2, STRIDE
@@edges:
    sw      zero, 0(t0)
    sw      zero, STRIDE*31(t0)
    addiu   t2, t2, -4
    bnez    t2, @@edges
    addiu   t0, t0, 4
    lw      s0, 0x00(sp)
    lw      s1, 0x04(sp)
    lw      s2, 0x08(sp)
    jr      ra
    addiu   sp, sp, 0x18

; ---------------------------------------------------------------- stage voices
; a0 GsOT. Finds the cue for the voice playing, draws it over the finished frame, then draws the frame.
ot_hook:
    addiu   sp, sp, -0x20
    sw      ra, 0x1C(sp)
    sw      s0, 0x18(sp)
    sw      s1, 0x14(sp)
    move    s0, a0
    lhu     t0, VOICE_ON(gp)
    lw      t1, VOICE_ID(gp)
    li      t2, 1
    bne     t0, t2, @@none
    sltiu   t2, t1, VOICES+1
    beqz    t2, @@none
    sll     t1, t1, 1
    la      t3, xa_data
    addu    t1, t1, t3
    lhu     t1, 0(t1)           ; offset of the track's cues, 0 = none
    lhu     t4, VOICE_LEN(gp)
    beqz    t1, @@none
    lh      t5, VOICE_LEFT(gp)
    addu    s1, t1, t3
    subu    t4, t4, t5          ; sectors played
    bltz    t4, @@none
    nop
@@scan:                         ; cue: u16 start, u16 end, u8 length, text with its NUL
    lbu     t0, 0(s1)
    lbu     t1, 1(s1)
    lbu     t2, 2(s1)
    lbu     t3, 3(s1)
    sll     t1, t1, 8
    or      t0, t0, t1
    slt     t1, t4, t0
    bnez    t1, @@none          ; the next cue is still to come (0xFFFF ends the list)
    sll     t3, t3, 8
    or      t2, t2, t3
    slt     t1, t4, t2
    bnez    t1, @@found
    lbu     t0, 4(s1)
    addiu   s1, s1, 5
    j       @@scan
    addu    s1, s1, t0
@@none:
    la      t0, state
    j       @@draw
    sw      zero, XA_CUE(t0)
@@found:
    la      t0, state
    lw      t1, XA_CUE(t0)
    nop
    beq     t1, s1, @@shown
    sw      s1, XA_CUE(t0)
    sw      zero, MV_CUE(t0)
    sw      zero, MV_ON(t0)
    jal     expand
    addiu   a0, s1, 5
    li      a0, TEXT
    jal     render
    nop
    jal     build_tex
    nop
    la      a0, tex_rect
    li      a1, TEX
    jal     LoadImage
    nop
    la      a0, pal_rect
    jal     LoadImage
    addiu   a1, a0, palettes-pal_rect
@@shown:
    jal     emit
    move    a0, s0
@@draw:
    jal     GsDrawOt
    move    a0, s0
    lw      ra, 0x1C(sp)
    lw      s0, 0x18(sp)
    lw      s1, 0x14(sp)
    jr      ra
    addiu   sp, sp, 0x20

; a0 packed text -> TEXT. Bytes 0x80-0xFF stand for a pair of bytes from the dictionary, which may be pairs again.
expand:
    addiu   sp, sp, -0x28       ; pending second halves: at most 32 deep (tools/subs.py checks)
    li      t0, TEXT
    move    t1, sp
    la      t5, xa_data+2*(VOICES+1)
@@next:
    beq     t1, sp, @@source
    nop
    addiu   t1, t1, -1
    j       @@test
    lbu     t2, 0(t1)
@@source:
    lbu     t2, 0(a0)
    addiu   a0, a0, 1
@@test:
    nop
    sltiu   t3, t2, 0x80
    bnez    t3, @@plain
    addiu   t3, t2, -0x80
    sll     t3, t3, 1
    addu    t3, t3, t5
    lbu     t4, 1(t3)
    lbu     t2, 0(t3)
    sb      t4, 0(t1)
    j       @@test
    addiu   t1, t1, 1
@@plain:
    sb      t2, 0(t0)
    bnez    t2, @@next
    addiu   t0, t0, 1
    jr      ra
    addiu   sp, sp, 0x28

; FILL -> TEX. Four pieces share the texture, one bit each: line 1 x 0-191, line 1 x 192-319, line 2 the same.
build_tex:
    la      t0, FILL+STRIDE     ; line 1, top glyph row
    li      t1, TEX
    li      t9, GROWS
@@row:
    li      t8, 0
@@byte:
    addu    t2, t0, t8
    lbu     t4, 0(t2)
    lbu     t6, STRIDE*PITCH(t2)
    li      t5, 0
    sltiu   v0, t8, 16
    beqz    v0, @@narrow
    li      t7, 0
    lbu     t5, 24(t2)
    lbu     t7, STRIDE*PITCH+24(t2)
@@narrow:
    li      v1, 0
    or      v0, t4, t5
    or      v0, v0, t6
    or      v0, v0, t7
    beqz    v0, @@store
    li      t3, 8
@@bit:                          ; rightmost pixel first, it ends in the top nibble
    sll     v1, v1, 4
    andi    v0, t4, 1
    or      v1, v1, v0
    andi    v0, t5, 1
    sll     v0, v0, 1
    or      v1, v1, v0
    andi    v0, t6, 1
    sll     v0, v0, 2
    or      v1, v1, v0
    andi    v0, t7, 1
    sll     v0, v0, 3
    or      v1, v1, v0
    srl     t4, t4, 1
    srl     t5, t5, 1
    srl     t6, t6, 1
    addiu   t3, t3, -1
    bnez    t3, @@bit
    srl     t7, t7, 1
@@store:
    sw      v1, 0(t1)
    addiu   t8, t8, 1
    slti    v0, t8, 24
    bnez    v0, @@byte
    addiu   t1, t1, 4
    addiu   t9, t9, -1
    bnez    t9, @@row
    addiu   t0, t0, STRIDE
    jr      ra
    nop

; a0 GsOT: link the sprites in at its front-most entry. Black copies one pixel off in 8 directions, then white.
emit:
    lui     t0, hi(BUF_IDX)
    lh      t0, lo(BUF_IDX)(t0)
    la      t9, PKT
    andi    t0, t0, 1
    beqz    t0, @@first
    sll     t0, t0, 1
    addiu   t9, t9, 0x2E0
@@first:
    lui     t1, hi(BUF_X)
    addu    t1, t1, t0
    lh      t2, lo(BUF_X)(t1)
    lh      t3, lo(BUF_Y)(t1)
    andi    t2, t2, 0x7FF
    andi    t3, t3, 0x7FF
    sll     t3, t3, 11
    or      t2, t2, t3
    lui     t3, 0xE500
    or      t2, t2, t3          ; draw offset: this buffer's corner
    sw      t2, 12(t9)
    lui     t3, 0xE200
    sw      t3, 8(t9)           ; no texture window
    li      t3, 0xE1000014      ; 4-bit texture page at (256,256)
    sw      t3, 4(t9)
    li      t0, 0xFFFFFF
    addiu   t1, t9, 16          ; next node
    and     t2, t1, t0
    lui     t3, 0x0300
    or      t2, t2, t3
    sw      t2, 0(t9)
    la      t4, state
    lw      t4, SUB_TOP(t4)
    li      t5, VOICE_Y+1
    beqz    t4, @@bottom
    li      t4, 0               ; pass: 0-7 black, 8 white
    li      t5, TOP_Y+1
@@bottom:
@@pass:
    la      t6, offsets
    addu    t6, t6, t4
    addu    t6, t6, t4
    lb      t7, 0(t6)           ; dx
    lb      t8, 1(t6)           ; dy
    li      t6, 0               ; piece
@@piece:
    andi    v0, t6, 1
    beqz    v0, @@left
    li      v1, 192             ; width
    li      v1, 128
@@left:
    sll     v0, v0, 6
    sll     t2, v0, 1
    addu    v0, v0, t2          ; x = 0 or 192
    addu    v0, v0, t7
    andi    v0, v0, 0xFFFF
    addu    t2, t5, t8
    srl     t3, t6, 1
    beqz    t3, @@line1
    sll     t2, t2, 16
    lui     t3, PITCH
    addu    t2, t2, t3
@@line1:
    or      v0, v0, t2
    sw      v0, 8(t1)
    lui     v0, GROWS
    or      v0, v0, v1
    sw      v0, 16(t1)
    lui     v0, 0x6500          ; sprite, texture colours as they are
    sw      v0, 4(t1)
    addiu   v0, t6, PAL_Y
    sll     v0, v0, 6
    addiu   v0, v0, TEX_X/16+1
    slti    v1, t4, 8
    bnez    v1, @@black
    sll     v0, v0, 16
    lui     v1, 1
    subu    v0, v0, v1          ; the white palette is left of the black one
@@black:
    ori     v0, v0, ((TEX_Y-256)<<8)|((TEX_X-256)*4)
    sw      v0, 12(t1)
    addiu   t2, t1, 20
    and     v0, t2, t0
    lui     v1, 0x0400
    or      v0, v0, v1
    sw      v0, 0(t1)
    move    v1, t1              ; last node so far
    addiu   t6, t6, 1
    slti    v0, t6, 4
    bnez    v0, @@piece
    move    t1, t2
    addiu   t4, t4, 1
    slti    v0, t4, 9
    bnez    v0, @@pass
    nop
    lw      t2, 4(a0)           ; org[0], drawn last
    lui     t5, 0xFF00
    lw      t3, 0(t2)
    lui     t4, 0x0400
    and     t6, t3, t0
    or      t4, t4, t6
    sw      t4, 0(v1)           ; our last node -> what org[0] pointed to
    and     t3, t3, t5
    and     t6, t9, t0
    or      t3, t3, t6
    jr      ra
    sw      t3, 0(t2)

    .align 4
tex_rect:   .halfword TEX_X, TEX_Y, 48, GROWS
pal_rect:   .halfword TEX_X, PAL_Y, 32, 4
palettes:                       ; per piece: white where its bit is set, then black (0x8000: opaque)
    .halfword 0,0x7FFF,0,0x7FFF,0,0x7FFF,0,0x7FFF,0,0x7FFF,0,0x7FFF,0,0x7FFF,0,0x7FFF
    .halfword 0,0x8000,0,0x8000,0,0x8000,0,0x8000,0,0x8000,0,0x8000,0,0x8000,0,0x8000
    .halfword 0,0,0x7FFF,0x7FFF,0,0,0x7FFF,0x7FFF,0,0,0x7FFF,0x7FFF,0,0,0x7FFF,0x7FFF
    .halfword 0,0,0x8000,0x8000,0,0,0x8000,0x8000,0,0,0x8000,0x8000,0,0,0x8000,0x8000
    .halfword 0,0,0,0,0x7FFF,0x7FFF,0x7FFF,0x7FFF,0,0,0,0,0x7FFF,0x7FFF,0x7FFF,0x7FFF
    .halfword 0,0,0,0,0x8000,0x8000,0x8000,0x8000,0,0,0,0,0x8000,0x8000,0x8000,0x8000
    .halfword 0,0,0,0,0,0,0,0,0x7FFF,0x7FFF,0x7FFF,0x7FFF,0x7FFF,0x7FFF,0x7FFF,0x7FFF
    .halfword 0,0,0,0,0,0,0,0,0x8000,0x8000,0x8000,0x8000,0x8000,0x8000,0x8000,0x8000
offsets:    .byte -1,-1, 0,-1, 1,-1, -1,0, 1,0, -1,1, 0,1, 1,1, 0,0

    .align 4
font_rows:  .incbin ROWS_FILE; 95 glyphs x 14 halfwords, bit 15 = leftmost pixel
font_adv:   .incbin ADV_FILE; 95 advances
    .align 4
xa_data:    .incbin XA_FILE     ; u16 offset[189] by track, 128 byte pairs, then cue lists
.if . > ENG_END
    .error "ENG.BIN is too long: shorten or compress the voice cues"
.endif
.close
