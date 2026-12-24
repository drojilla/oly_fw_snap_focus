/* Snap-side code only. No observation site, interrupt frame or stock
   context is mapped. Sections named .bridge retain external relocations. */

.section .text.identity,"ax"
/* Bind the actual built-in table and its link-time length. */
.global bind_table
bind_table:
 mov calibration,a1
 mov a1,(20,a0)
 mov calibration_size,d0
 mov d0,(24,a0)
 ret [d2,d3,a2,a3],20

.section .text.reader,"ax"
/* a1 snapshot: the first 40 bytes are the mount descriptor. Then
   client status, independently observed copy length and verified EOF.
   A bad transfer ignores the file, never promotes a stale scratch tail. */
.global checked_read
checked_read:
 mov (40,a1),d0
 cmp 0,d0
 bne .Lignore
 mov (48,a1),d0
 cmp 1,d0
 bne .Lignore
 mov (32,a1),d0
 cmp 192,d0
 bhi .Lignore
 mov (44,a1),d1
 cmp d1,d0
 beq .Lloaded
.Lignore:
 clr d0
 mov d0,(28,a1)
 mov d0,(32,a1)
.Lloaded:
 ret [d2,d3,a2,a3],20

/* Point the snapshot destination at the caller-owned 512-byte sector that
   follows the 80-byte header. The reader establishes it on every request, so
   the null that checked_read leaves in a reused snapshot never reaches the
   stock client. a0 = snapshot. Returns the staging pointer in d0. */
.global stage
stage:
 mov a0,d0
 add 80,d0
 mov d0,(28,a0)
 ret [d2,d3,a2,a3],20

.section .text.worker_and_policy,"ax"
/* Recheck private load attempt, lens and card generations at commit.
   Word at +76 attests to quiescence and idle photo worker context. */
.global publish
publish:
 mov a0,a2
 mov a1,a3
 mov (76,a3),d0
 cmp 1,d0
 bne .Lwithdraw
 mov 52,d2
 mov 64,d3
.Lgeneration:
 mov (d2,a3),d0
 cmp 0,d0
 beq .Lwithdraw
 mov (d3,a3),d1
 cmp d0,d1
 bne .Lwithdraw
 add 4,d2
 add 4,d3
 cmp 64,d2
 bcs .Lgeneration
 call checked_read,[d2,d3,a2,a3],20
 mov a2,a0
 mov a3,a1
 call mount,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20
.Lwithdraw:
 call clear_rows,[],4
 mov d0,(32,a2)
 mov d0,(36,a2)
 ret [d2,d3,a2,a3],20

.section .bridge.reader,"ax"
/* calibration_loading/sd_reader.py request() records the call shape.
   symbols.json binds the client to its stock entry and frame. The
   count is metadata. Independent evidence is still required. */
.global request_snapshot
request_snapshot:
 mov a1,a3
 mov a0,a2
 call need_idle_worker,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lrefuse
 mov a3,a0
 call sample_identity,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lrefuse
 mov a3,a0
 call bind_table,[d2,d3,a2,a3],20
 clr d0
 mov d0,(44,a3)
 mov d0,(48,a3)
 mov d0,(76,a3)
 mov a3,a0
 call stage,[d2,d3,a2,a3],20
 mov d0,a1
 mov path,a0
 mov 512,d0
 mov d0,(32,a3)
 mov a3,d1
 add 32,d1
 clr d0
 call file_client_60ab6162,[d2,d3,a2,a3],32
 mov d0,(40,a3)
 mov a3,a0
 call need_copy_and_eof,[d2,d3,a2,a3],20
 mov a3,a1
 mov a2,a0
 call publish,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20
.Lrefuse:
 mov a2,a0
 call clear_rows,[],4
 mov d0,(32,a2)
 mov d0,(36,a2)
 ret [d2,d3,a2,a3],20

.section .text.guards,"ax"
/* Locks.accept after selection of the per-key record. a0 = clock,
   a1 = sequence, edge (0 level, 1 down, 2/3/4 repeat/long/up),
   generation, previous generation (0 for none), control-valid bit. */
.global accept
accept:
 mov (a0),d1
 mov (a1),d2
 cmp d1,d2
 bls .Lno
 mov (4,a1),d0
 mov (8,a1),d1
 cmp 0,d0
 bne .Ledge
 cmp 0,d1
 beq .Lcommit
 bra .Lno
.Ledge:
 cmp 4,d0
 bhi .Lno
 mov (16,a1),d3
 cmp 1,d3
 bne .Lno
 cmp 0,d1
 beq .Lno
 mov (12,a1),d3
 cmp 1,d0
 bne .Lcontinuation
 cmp 0,d3
 bne .Lno
 cmp d2,d1
 bne .Lno
 bra .Lcommit
.Lcontinuation:
 cmp d3,d1
 bne .Lno
.Lcommit:
 mov d2,(a0)
 mov 1,d0
 ret [d2,d3,a2,a3],20
.Lno:
 clr d0
 ret [d2,d3,a2,a3],20

.section .bridge.guards,"ax"
.global serialized
serialized:
 mov a0,a2
 mov a1,a3
 call need_lock_and_snapshot,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lclosed
 mov a2,a0
 mov a3,a1
 call accept,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lreject_edge
 call need_ordered_dispatch,[d2,d3,a2,a3],20
 bra .Lunlock
.Lreject_edge:
 call need_withdraw_and_forget,[d2,d3,a2,a3],20
.Lunlock:
 call need_unlock,[d2,d3,a2,a3],20
.Lclosed:
 ret [d2,d3,a2,a3],20

.section .text.input,"ax"
/* cycle(slot, direction, mask, wrap) on validated slots and +/-1. */
.global cycle
cycle:
 mov (a1),d0
 mov (4,a1),d1
 mov (8,a1),d2
 mov 6,d3
.Lstep:
 add d1,d0
 cmp 6,d0
 bls .Ltest
 mov (12,a1),a0
 cmp 0,a0
 beq .Lsame
 cmp 0,d0
 blt .Lback
 clr d0
 bra .Ltest
.Lback:
 mov 6,d0
.Ltest:
 mov 1,d1
 asl d0,d1
 and d2,d1
 bne .Lfound
 mov (4,a1),d1
 add -1,d3
 bne .Lstep
.Lsame:
 mov (a1),d0
.Lfound:
 ret [d2,d3,a2,a3],20

.section .bridge.input,"ax"
.global select_input
select_input:
 mov a0,a2
 mov a1,a3
 call need_photo_and_assignment,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lbypass
 mov a3,a1
 call cycle,[d2,d3,a2,a3],20
 mov (a3),d1
 cmp d1,d0
 beq .Lbypass
 mov a2,a0
 mov a3,a1
 call need_selection_event,[d2,d3,a2,a3],20
.Lbypass:
 ret [d2,d3,a2,a3],20

.section .text.lens,"ax"
/* Apply supplied transport facts to the linked controller. Its request,
   retry, stop, copy and cancellation rules own the whole state change. */
.global transaction
transaction:
 mov (a1),d0
 cmp 5,d0
 bcs .Lrefused
 cmp 16,d0
 bhi .Lrefused
 call controller,[],4
 ret [d2,d3,a2,a3],20
.Lrefused:
 mov -1,d0
 ret [d2,d3,a2,a3],20

.section .bridge.lens,"ax"
/* Separate intent from any future stock operation. Recheck attempt
   ownership at the service boundary, including after withdrawal. */
.global drive
drive:
 mov a0,a2
 mov a1,a3
 call need_serial_owner,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lcancel
 mov a2,a0
 mov a3,a1
 call transaction,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lcancel
 mov (a3),d0
 cmp 5,d0
 beq .Lbegin
 cmp 7,d0
 beq .Lwait
 cmp 8,d0
 bne .Lexit
 mov (48,a2),d0
 cmp 0,d0
 beq .Lexit
 call need_fresh_query,[d2,d3,a2,a3],20
 bra .Lexit
.Lwait:
 mov (44,a2),d0
 cmp 0,d0
 beq .Lexit
 call need_independent_stop,[d2,d3,a2,a3],20
 bra .Lexit
.Lbegin:
 mov (16,a2),d0
 mov (4,a3),d1
 cmp d1,d0
 bne .Lexit
 mov (24,a2),d0
 call need_position_request,[d2,d3,a2,a3],20
 bra .Lexit
.Lcancel:
 call need_cancel_or_drain,[d2,d3,a2,a3],20
.Lexit:
 ret [d2,d3,a2,a3],20

.section .bridge.display,"ax"
.global redraw
redraw:
 mov a0,a2
 mov a1,a3
 call need_live_panel,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lhide_panel
 mov a2,a0
 mov a3,a1
 call display,[d2,d3,a2,a3],20
 cmp 1,d0
 bne .Lhide_panel
 mov a2,a0
 call need_draw_view,[d2,d3,a2,a3],20
 bra .Lpainted
.Lhide_panel:
 call need_hide_view,[d2,d3,a2,a3],20
.Lpainted:
 ret [d2,d3,a2,a3],20

.section .text.locks,"ax"
/* Binding.resolve. d0 result is unknown/other/focus/hold/toggle/
   denied/mixed/split. Context is ordinary/target/alternate. The
   descriptor table stores key, arrow, custom and shortcut as bytes. */
.global resolve
resolve:
 mov (a1),d2
 mov lock_keys,a0
 mov 18,d3
.Lfind:
 movbu (a0),d1
 cmp d2,d1
 beq .Lbinding
 inc4 a0
 add -1,d3
 bne .Lfind
 bra .Lunknown
.Lbinding:
 mov (4,a1),d1
 cmp 7,d1
 bne .Lunknown
 mov (8,a1),d2
 cmp 2,d2
 bhi .Lunknown
 mov (12,a1),d3
 cmp -1,d3
 beq .Laction
 cmp 2,d3
 bhi .Lunknown
.Laction:
 mov (16,a1),d1
 mov (20,a1),d0
 cmp 0,d0
 beq .Lnormal
 movbu (1,a0),d0
 cmp 1,d0
 bne .Lunknown
 cmp 33,d1
 beq .Lother
 bra .Lunknown
.Lnormal:
 cmp 1,d2
 bne .Lordinary
 movbu (2,a0),d0
 cmp 1,d0
 bne .Lordinary
 cmp 7,d1
 beq .Lremap
 cmp 9,d1
 beq .Lremap
 cmp -1,d1
 bne .Lunknown
.Lremap:
 mov remap_values,a0
 mov (24,a1),d1
 mov 12,d3
.Lsearch:
 movhu (a0),d0
 cmp d0,d1
 beq .Lfocus
 add 2,a0
 add -1,d3
 bne .Lsearch
.Lunknown:
 clr d0
 ret [d2,d3,a2,a3],20
.Lordinary:
 cmp 9,d1
 beq .Lfocus
 cmp 7,d1
 beq .Lprofile
 cmp 0,d2
 bne .Lunknown
 cmp -1,d1
 beq .Lother
 mov 6,d0
 cmp -2,d1
 beq .Lreturn
 inc d0
 cmp -3,d1
 beq .Lreturn
 cmp 8,d1
 bne .Lunknown
 mov (24,a1),d1
 cmp 46,d1
 beq .Ltoggle
 cmp 2247,d1
 beq .Ltoggle
 bra .Lunknown
.Lprofile:
 mov (24,a1),d1
 cmp 2247,d1
 bne .Lunknown
 cmp -1,d3
 beq .Lunknown
 cmp 2,d3
 bne .Lael
 cmp 0,d2
 bne .Lfocus
 mov (28,a1),d1
 cmp 1,d1
 beq .Lfocus
 mov 5,d0
 bra .Lreturn
.Lael:
 cmp 0,d2
 bne .Lother
 mov (32,a1),d1
 cmp 1,d1
 beq .Ltoggle
 mov 3,d0
 bra .Lreturn
.Ltoggle:
 mov 4,d0
 bra .Lreturn
.Lother:
 mov 1,d0
 bra .Lreturn
.Lfocus:
 mov 2,d0
.Lreturn:
 ret [d2,d3,a2,a3],20

.section .bridge.locks,"ax"
.global route_lock
route_lock:
 mov a0,a2
 mov a1,a3
 call resolve,[d2,d3,a2,a3],20
 cmp 0,d0
 beq .Luncertain
 mov a2,a0
 mov a3,a1
 call need_press_owner,[d2,d3,a2,a3],20
 cmp 0,d0
 beq .Luncertain
 call need_lock_transition,[d2,d3,a2,a3],20
 bra .Lrouted
.Luncertain:
 call need_reconcile,[d2,d3,a2,a3],20
.Lrouted:
 ret [d2,d3,a2,a3],20

/* Each local entry only observes a supplied live flag. The rest of the
   site-specific contract (context, replay, rejoin) is unqualified. */
.macro observer id
.global observe_\id
observe_\id:
 cmp 1,d0
 bne 1f
 mov \id,d0
 call need_observation,[d2,d3,a2,a3],20
1:
 ret [d2,d3,a2,a3],20
.endm
.section .bridge.local_1,"ax"
.irp id,1,2,3,4,5,6,7,8,9,10,11
 observer \id
.endr
.section .bridge.local_2,"ax"
.irp id,12,13,14
 observer \id
.endr
.section .bridge.local_4,"ax"
.irp id,15,16,17,18,19,20
 observer \id
.endr
.section .bridge.local_5,"ax"
.irp id,21,22,23,24,25,26,27,28,29,30
 observer \id
.endr

.section .text.lens,"ax"
/* Supply a START event from the mounted snapshot, never an SD/BIN mix.
   The caller validates generation continuity and supplies its positive
   session in the word after the 40-byte result. Reject an invalid limit
   before narrowing it and invalidate any old calibration on failure. */
.global lookup
lookup:
 clr d0
 mov d0,(32,a0)
 mov d0,(36,a0)
 mov d0,(40,a0)
 mov (44,a0),d3
 cmp 65535,d3
 bhi .Lmissing
 mov (a0),d1
 cmp 5,d1
 bne .Lmissing
 mov (40,a1),d2
 cmp 0,d2
 beq .Lmissing
 mov (12,a0),d1
 cmp d2,d1
 bne .Lmissing
 mov (4,a1),d1
 add -1,d1
 cmp 1,d1
 bhi .Lmissing
 mov (28,a0),d1
 mov preset_mm,a2
 clr d2
.Ldistance:
 cmp 12,d2
 beq .Linfinity
 movhu (d2,a2),d0
 cmp d0,d1
 beq .Lrow
 add 2,d2
 bra .Ldistance
.Linfinity:
 cmp -1,d1
 bne .Lmissing
.Lrow:
 mov d2,d0
 lsr 1,d0
 mov 1,d1
 asl d0,d1
 mov (8,a1),d0
 and d1,d0
 beq .Lmissing
 add d2,d2
 add 12,d2
 movhu (d2,a1),d0
 mov d0,(40,a0)
 add 2,d2
 movhu (d2,a1),d0
 cmp d3,d0
 bls .Lcap
 mov d3,d0
.Lcap:
 cmp 0,d0
 bne .Leffective
 inc d0
.Leffective:
 mov d0,(44,a0)
 mov (40,a1),d0
 mov d0,(32,a0)
 mov (28,a0),d0
 mov d0,(36,a0)
 mov 1,d0
 ret [d2,d3,a2,a3],20
.Lmissing:
 clr d0
 ret [d2,d3,a2,a3],20

.section .bridge.identity,"ax"
/* The 16-byte identity has no qualified physical source. */
.global sample_identity
sample_identity:
 clr d0
 mov d0,(16,a0)
 call need_mount_snapshot,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20

.section .bridge.notice,"ax"
.global timed_notice
timed_notice:
 mov a0,a2
 mov a1,a3
 call need_ui_tick,[d2,d3,a2,a3],20
 cmp 1,d0
 beq .Ltimed
 mov 3,d0
 mov d0,(a3)
.Ltimed:
 mov a2,a0
 mov a3,a1
 call notice,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20
