/* Detached UI. All references target the generated English catalogue.
   The renderer and stock clock are separate, unbound dependencies. */
.section .text.notice,"ax"
/* Notice state at a0: generation, last tick, start tick, owner token,
   asset pointer. a1: operation (paint/show/cancel/bad clock), ms,
   requested generation (-1 means current), owner, kind, fits.
   Model time in one u32 epoch. A lower tick cancels before reuse. */
.global notice
notice:
 mov a0,a2
 mov a1,a3
 mov (a3),d2
 cmp 2,d2
 bcc .Lcancel
 cmp 0,d2
 bne .Ladvance_ui
 /* Operation 0 paints read-only: evaluate visibility without advancing or
    cancelling the UI timer. Since round 62 the Python paint does the same;
    only a key (operation 1) or an observed tick moves the UI clock. */
 mov (8,a3),d0
 cmp -1,d0
 beq .Lvisible
 mov (a2),d1
 cmp d1,d0
 bne .Lnone
.Lvisible:
 mov (16,a2),d0
 cmp 0,d0
 beq .Lnone
 mov (4,a2),d1
 mov (4,a3),d0
 cmp d1,d0
 bcs .Lnone
 mov (8,a2),d1
 add 1000,d1
 cmp d1,d0
 bcc .Lnone
 mov (16,a2),d0
 ret [d2,d3,a2,a3],20
.Ladvance_ui:
 mov (4,a3),d3
 mov (4,a2),d0
 mov d3,(4,a2)
 cmp d0,d3
 bcs .Lcancel
 mov d3,d0
 mov (8,a2),d1
 sub d1,d0
 cmp 1000,d0
 bcs .Lshow
.Lcancel:
 mov (16,a2),d0
 cmp 0,d0
 beq .Lshow
 mov (a2),d0
 inc d0
 mov d0,(a2)
 clr d0
 mov d0,(8,a2)
 mov d0,(12,a2)
 mov d0,(16,a2)
.Lshow:
 cmp 1,d2
 bne .Lpaint
 mov (16,a3),d1
 cmp 1,d1
 bhi .Lnone
 mov (a2),d0
 inc d0
 mov d0,(a2)
 mov d3,(8,a2)
 mov (12,a3),d0
 mov d0,(12,a2)
 mov (20,a3),d0
 cmp 1,d0
 bne .Licon
 mov offsets,a0
 add d1,d1
 movhu (d1,a0),d1
 mov messages,a0
 bra .Lasset
.Licon:
 mov notice_icons,a0
 asl 5,d1
.Lasset:
 add d1,a0
 mov a0,(16,a2)
.Lpaint:
 mov (16,a2),d0
 ret [d2,d3,a2,a3],20
.Lnone:
 clr d0
 ret [d2,d3,a2,a3],20

.section .text.display,"ax"
/* a1: Status, slot, SD flag and current notice. Build a view in private
   memory. Six words: status, confirmed, notice, strip, unit, TEST mark.
   The remaining 32 wide characters hold a terminated label. */
.global display
display:
 mov a0,a2
 mov a1,a3
 mov 88,d1
 clr d0
.Lhide:
 add -4,d1
 mov d0,(d1,a2)
 cmp 0,d1
 bne .Lhide
 mov (a3),d2
 cmp 0,d2
 beq .Lhidden
 mov (4,a3),d3
 cmp 6,d3
 bhi .Lhidden
 cmp 2,d2
 bhi .Lstatus
 mov (12,a3),d0
 mov d0,(8,a2)
 cmp 2,d2
 bne .Lstatus
 mov 1,d0
 mov d0,(4,a2)
.Lstatus:
 cmp 9,d2
 bls .Lknown
 mov 3,d2
.Lknown:
 mov offsets,a0
 mov messages,a1
 cmp 3,d2
 bhi .Llater
 inc d2
 bra .Lmessage
.Llater:
 cmp 6,d2
 bhi .Lsetting
 add -4,d2
 mov other_states,a1
 mov other_states+78,a0
 bra .Lmessage
.Lsetting:
 add -2,d2
.Lmessage:
 add d2,d2
 movhu (d2,a0),d0
 add d0,a1
 mov a1,(a2)
 mov labels+112,a0
 mov a0,(16,a2)
 mov labels,a0
 mov d3,d0
 mov 12,d1
 mulu d1,d0
 add d0,a0
 mov a0,d2
 cmp 6,d3
 beq .Lstrip
 mov labels+80,a0
 cmp 2,d3
 bcs .Lfraction
 add 8,a0
 bra .Linteger
.Lfraction:
 add d3,d3
.Linteger:
 asl2 d3
 add d3,a0
.Lstrip:
 mov a0,(12,a2)
 mov heading,a0
 mov (8,a3),d0
 cmp 1,d0
 bne .Llabel
 mov experimental+20,a1
 mov a1,(20,a2)
 mov experimental,a0
.Llabel:
 mov a2,a1
 add 24,a1
 call copy_text,[],4
 mov 32,d0
 movhu d0,(a1)
 add 2,a1
 mov d2,a0
 call copy_text,[],4
 mov 1,d0
.Lhidden:
 ret [d2,d3,a2,a3],20

copy_text:
 movhu (a0),d0
 cmp 0,d0
 beq .Lend
 movhu d0,(a1)
 add 2,a0
 add 2,a1
 bra copy_text
.Lend:
 ret [],4
