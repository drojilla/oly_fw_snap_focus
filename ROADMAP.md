# Snap Focus roadmap
- [x] Fork and research branch created.
- [x] SF-004: Run input-free upstream checks, obtain exact stock input and reproduce HSL build offline.
- [ ] SF-005: Map manual-focus input and dispatch. See [ring events and MF queue](research/penf_snap_focus/SF-005.md).
- [ ] SF-006: Identify lens transport and focus commands.
- [x] SF-007: Establish whether focus distance or position feedback exists. See [offline findings](research/penf_snap_focus/SF-007.md).
- [ ] SF-008: Identify safe positioning contract, limits and completion semantics.
- [x] SF-009: Build offline controller and calibration model for M.Zuiko 17mm f/1.8. See [offline controller and calibration](research/penf_snap_focus/SF-009.md).
- [x] SF-010: Validate bounded native probes, failure paths and candidate preimages. See [offline validation](research/penf_snap_focus/SF-010.md).
- [x] SF-011: Design UI and persistence without interfering with HSL. See [offline UI and persistence](research/penf_snap_focus/SF-011.md).
- [ ] SF-012: Separately approve physical validation after risk review; hardware evidence required before release.
Full Press Snap and automatic depth-of-field priority are later milestones. No E-P5 support in initial scope.
