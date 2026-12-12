# Computer recovery workflows

[Português do Brasil](../pt-BR/recovery.md) · [Hardware scan](scan.md) · [Manual input](manual.md) · [Assessment](assess.md)

NMLB inspects a computer and records what it finds. It does not repair hardware, recover files, check or repair filesystems, erase disks, partition disks, restore backups, or install an operating system. Inspection, repair and installation are separate decisions, each with its own checks. Detailed rules for each step live in [Hardware scan](scan.md), [Manual input](manual.md) and [Assessment](assess.md). NMLB commands only inspect and report; they do not repair or install. Booting a live system to run them is a separate step and may write to disks (see caution below).

## Recovery workflow

1. **Protect data.** Back up important files to separate known-good storage; verify backups before touching anything.
2. **Prepare a verified live media.** Get a trusted GNU/Linux image from its official source and verify it against checksums or a signature; write it to a disposable USB stick, confirm the target device, and boot the target in **Try / Live**, not **Install**.
3. **Inspect.** Boot the live session or use a suitable installed Linux environment, run e.g. `nmlb check` — from a trusted checkout `python3 -B -m nmlb check`, or the installed `nmlb check` — and read the result with [Hardware scan](scan.md) and [Assessment](assess.md).
4. **Use manual entry if needed.** If the target cannot run NMLB, cannot boot, or has no suitable live USB, use `nmlb manual` (menu choice **2**) on a suitable Linux computer, answering for the target; the facts are your declarations, not verified hardware. See [Manual input](manual.md).
5. **Decide on separate repair or installation.** Read critical findings, inconclusive facts and operational checks; identify what actually failed. An inspection result is not itself a repair or an installation. Repair or install only after backups, verified media, a confirmed target and a clear plan. Re-scan afterwards and verify data.

Booting a live session is not inherently read-only: automounting or other OS activity in the live environment may write to the target's disks. Do not assume a live boot leaves the target disks unchanged.

## Live media cautions

- Verify the image against checksums or a signature published by the distribution; do not trust checksums served from the same download.
- Writing the image erases the USB stick; confirm it holds no data worth keeping.
- Boot **Try / Live**, not **Install**; do not run an installer, disk formatter or recovery mode that writes just to test NMLB.
- Keep backups and the live USB separate. A live session is usually temporary; copy any saved report or rescued data out before shutting down.
- Confirm which mounted disks hold the only copy before running anything that writes.

## Failing disk cautions

- Disk findings such as `disk_failure`, `smart_failed`, `pending_sectors`, `reallocated_sectors`, `urgent`, `exceeded`, `not_recommended` and health warnings are signals, not proof that a disk is dead or safe.
- Do not format, wipe, restore over or run invasive recovery on a suspect disk while it may hold the only copy; copy readable data to known-good storage first when safe, without repeatedly powering on or retrying the suspect drive.
- A reported physical disk failure means stop relying on the drive and consider known-good replacement or professional recovery; keep the drive as-is unless a verified recovery plan says otherwise.

## Inspection commands

```sh
nmlb check
nmlb scan -o machine.json
nmlb assess machine.json
nmlb manual -o machine.json
```

From a trusted checkout, replace `nmlb` with `python3 -B -m nmlb`.

