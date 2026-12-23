/* Private, detached MN10300 ABI. Caller owns aligned snapshots and output.
   d0/d1/a0/a1 are scratch. All keys and file lengths are checked before use. */

.section .text.identity,"ax"
/* a1 points at exactly 16 bytes. Reject either reserved identity. */
valid_key:
 mov a1,a0
 mov 4,d1
 clr d0
 mov -1,d2
.Lkey:
 mov (a0),d3
 or d3,d0
 and d3,d2
 inc4 a0
 add -1,d1
 bne .Lkey
 cmp -1,d2
 bne .Lkey_done
 clr d0
.Lkey_done:
 ret [d2,d3],12

/* Unsigned byte order, not a comparison of little-endian words. */
compare_keys:
 clr d2
.Lbyte:
 movbu (d2,a0),d0
 movbu (d2,a1),d1
 sub d1,d0
 bne .Ldifferent
 inc d2
 cmp 16,d2
 bcs .Lbyte
.Ldifferent:
 ret [d2],8

/* Validate the independent mount and the complete BIN directory even
   without SD. A null, zero-length inventory is the SD-only case. */
.global inventory
inventory:
 mov a1,a3
 mov (16,a3),d0
 cmp 16,d0
 bne .Lbad_inventory
 call valid_key,[d2,d3],12
 cmp 0,d0
 beq .Lbad_inventory
 mov (20,a3),a1
 mov (24,a3),d0
 cmp 0,a1
 bne .Lbin
 cmp 0,d0
 bne .Lbad_inventory
 ret [d2,d3,a2,a3],20
.Lbin:
 mov a3,a0
 call directory,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20
.Lbad_inventory:
 mov -1,d0
 ret [d2,d3,a2,a3],20

.section .text.parser,"ax"
/* a0 lookup key, a1 aligned file, d0 byte count. Return -1 on bad
   framing or directory, 0 on miss, otherwise the address of seven pairs. */
.global directory
directory:
 mov a0,a2
 mov a1,a3
 cmp 60,d0
 bcs .Lbad_file
 cmp 192,d0
 bhi .Lbad_file
 mov (a3),d1
 cmp 0x50414e53,d1
 bne .Lbad_file
 movbu (4,a3),d1
 cmp 4,d1
 bne .Lbad_file
 movhu (6,a3),d1
 cmp 122,d1
 bne .Lbad_file
 movhu (8,a3),d1
 cmp 3101,d1
 bne .Lbad_file
 movhu (10,a3),d1
 cmp d0,d1
 bne .Lbad_file
 movbu (5,a3),d1
 mov 44,d2
 mulu d2,d1
 add 16,d1
 cmp d0,d1
 bne .Lbad_file
 add -4,d0
 mov a3,d3
 add d0,d3
 mov -1,d0
.Lcrc_byte:
 movbu (a1),d1
 inc a1
 xor d1,d0
 mov 8,d2
.Lcrc_bit:
 mov d0,d1
 lsr 1,d0
 and 1,d1
 beq .Lnext_bit
 xor 0xedb88320,d0
.Lnext_bit:
 add -1,d2
 bne .Lcrc_bit
 cmp d3,a1
 bne .Lcrc_byte
 not d0
 mov (a1),d1
 cmp d1,d0
 beq .Lscan
.Lbad_file:
 mov -1,d0
 ret [d2,d3,a2,a3],20
.Lscan:
 add 12,a3
 clr d2
 bra .Lrecord
.Lordered:
 mov a3,a0
 add -44,a0
 mov a3,a1
 call compare_keys,[d2],8
 cmp 0,d0
 bge .Lbad_file
.Lrecord:
 mov a3,a1
 call valid_key,[d2,d3],12
 cmp 0,d0
 beq .Lbad_file
 mov a2,a0
 call compare_keys,[d2],8
 cmp 0,d0
 bne .Ladvance
 mov a3,d2
 add 16,d2
.Ladvance:
 add 44,a3
 cmp d3,a3
 bne .Lordered
 mov d2,d0
 ret [d2,d3,a2,a3],20

/* Present wire rows and explicit rows share the full effective window.
   d0 is 0 for wire BIN, 1 for wire SD, 2/3 for explicit BIN/SD.
   d1 is an independent minimum in mm or zero. Explicit input starts
   with count, then (slot, packed pair) words. Only wire 0,0 is absent.
   Locals at sp+4..20 hold minimum, mode, end, seen and previous+1. */
.global rows
rows:
 mov a0,a2
 mov a1,a3
 mov d1,(4,sp)
 mov d0,(8,sp)
 clr d1
 mov d1,(16,sp)
 mov d1,(20,sp)
 call clear_rows,[],4
 mov (8,sp),d0
 mov 7,d1
 cmp 2,d0
 bcs .Lwire
 mov (a3),d1
 inc4 a3
 cmp 32,d1
 bhi .Lreject
 add d1,d1
.Lwire:
 asl2 d1
 add a3,d1
 mov d1,(12,sp)
 mov -1,d3
.Lloop:
 mov (12,sp),d1
 cmp d1,a3
 beq .Lfinish
 mov (8,sp),d0
 cmp 2,d0
 bcc .Lexplicit
 inc d3
 mov (a3),d1
 cmp 0,d1
 beq .Lskip
 bra .Lpair
.Lexplicit:
 mov (a3),d3
 inc4 a3
 cmp 6,d3
 bhi .Linvalid
.Lpair:
 movhu (a3),d0
 movhu (2,a3),d1
 cmp 0,d1
 bne .Lradius
 inc d1
.Lradius:
 cmp d1,d0
 bcs .Linvalid
 add d1,d0
 cmp 65535,d0
 bhi .Linvalid
 mov 1,d2
 asl d3,d2
 mov (8,sp),d0
 and 1,d0
 beq .Lloose
 mov (20,sp),d0
 cmp d0,d3
 bcs .Lreject
 mov d3,d0
 inc d0
 mov d0,(20,sp)
 bra .Lfilter
.Lloose:
 mov (16,sp),d0
 mov d0,d1
 or d2,d0
 mov d0,(16,sp)
 and d2,d1
 bne .Lduplicate
.Lfilter:
 cmp 6,d3
 beq .Lstore
 mov preset_mm,a0
 mov d3,d0
 add d0,d0
 movhu (d0,a0),d0
 mov (4,sp),d1
 cmp d1,d0
 bcs .Lskip
.Lstore:
 mov (a2),d0
 or d2,d0
 mov (a3),d1
 bra .Lsave
.Lduplicate:
 mov (a2),d0
 not d2
 and d2,d0
 clr d1
.Lsave:
 mov d0,(a2)
 mov d3,d0
 inc d0
 asl2 d0
 mov d1,(d0,a2)
.Lskip:
 inc4 a3
 jmp .Lloop
.Linvalid:
 mov (8,sp),d0
 and 1,d0
 beq .Lskip
.Lreject:
 mov a2,a0
 call clear_rows,[],4
 mov -1,d0
 ret [d2,d3,a2,a3],40
.Lfinish:
 mov (a2),d0
 ret [d2,d3,a2,a3],40

.global clear_rows
clear_rows:
 mov 32,d1
 clr d0
.Lzero:
 add -4,d1
 mov d0,(d1,a0)
 cmp 0,d1
 bne .Lzero
 ret [],4

.section .rodata.parser,"a"
.global preset_mm
preset_mm:
 .short 300,500,1000,2000,3000,5000

.section .text.worker_and_policy,"ax"
/* Output is select result (SD rows pointer, zero or -1), whole source
   (none/BIN/SD), mask and seven retained pairs. Never merge profiles. */
.global mount
mount:
 mov a0,a2
 mov a1,a3
 call clear_rows,[],4
 clr d0
 mov d0,(32,a2)
 mov d0,(36,a2)
 call inventory,[d2,d3,a2,a3],20
 cmp -1,d0
 beq .Lveto
 mov d0,d2
 mov (28,a3),a1
 cmp 0,a1
 beq .Lfallback
 mov (32,a3),d0
 mov a3,a0
 call directory,[d2,d3,a2,a3],20
 cmp -1,d0
 beq .Lfallback
 cmp 0,d0
 beq .Lfallback
 mov d0,(a2)
 mov d0,a1
 mov 1,d0
 mov (36,a3),d1
 mov a2,a0
 add 8,a0
 call rows,[d2,d3,a2,a3],40
 cmp -1,d0
 beq .Lveto
 cmp 0,d0
 beq .Lfallback
 mov 2,d0
 bra .Lsource
.Lfallback:
 cmp 0,d2
 beq .Ldone
 mov d2,a1
 clr d0
 mov (36,a3),d1
 mov a2,a0
 add 8,a0
 call rows,[d2,d3,a2,a3],40
 cmp 0,d0
 beq .Ldone
 mov 1,d0
.Lsource:
 mov d0,(4,a2)
 bra .Ldone
.Lveto:
 mov -1,d0
 mov d0,(a2)
.Ldone:
 mov (4,a2),d0
 ret [d2,d3,a2,a3],20

.section .text.reader,"ax"
/* Full read_sd audit, independent of the runtime's matching-record rule.
   d0 byte length, d1 synthetic flag, a0 scratch, a1 file. Return boolean. */
.global read_all
read_all:
 mov a1,a3
 mov a0,a2
 mov d1,d2
 mov d0,d3
 add a3,d3
 add -4,d3
 mov a3,a0
 add 12,a0
 call directory,[d2,d3,a2,a3],20
 cmp -1,d0
 beq .Lfailed
 add 12,a3
.Laudit:
 cmp 1,d2
 beq .Laudit_rows
 /* The five fixture keys are 15 zero bytes followed by 1..5. */
 clr d0
.Lprefix:
 movbu (d0,a3),d1
 cmp 0,d1
 bne .Laudit_rows
 inc d0
 cmp 15,d0
 bne .Lprefix
 movbu (15,a3),d1
 cmp 5,d1
 bls .Lfailed
.Laudit_rows:
 mov a2,a0
 mov a3,a1
 add 16,a1
 mov 1,d0
 clr d1
 call rows,[d2,d3,a2,a3],40
 cmp 0,d0
 ble .Lfailed
 add 44,a3
 cmp d3,a3
 bne .Laudit
 mov 1,d0
 ret [d2,d3,a2,a3],20
.Lfailed:
 clr d0
 ret [d2,d3,a2,a3],20
