# Computer recovery workflows

[Português do Brasil](../pt-BR/recovery.md) · [Hardware scan](scan.md) · [Manual input](manual.md) · [Assessment](assess.md)

NMLB inspects a computer and records what it finds. It does not repair hardware, recover files, check or repair filesystems, erase disks, partition disks, restore backups, or install an operating system. Inspection, repair and installation are separate decisions, each with its own checks.

## Recovery order

1. **Protect data.** Back up important files to separate known-good storage; verify backups before touching anything.
2. **Inspect.** Boot a trusted GNU/Linux live USB, or use a suitable installed Linux environment; run NMLB; or record known hardware manually. NMLB inspection does not modify what is being checked.
3. **Decide.** Read critical findings, inconclusive facts and operational checks; identify what actually failed. An inspection result is not itself a repair or an installation.
4. **Repair or install separately.** Only after backups, verified media, a confirmed target and a clear plan. Re-scan afterwards and verify data.

## Backup precautions

- Copy important files, documents, keys and other irreplaceable data to separate known-good storage before rescue, repair, installation, partitioning or disk checks. Do not keep the only backup on the disk being checked.
- Check that backups contain what they should and, where it matters, test restoring them. An unverified backup is not a safeguard.
- Writing a GNU/Linux image to a USB stick erases that stick; confirm it holds no data worth keeping. Do not use a backup disk, or a disk containing the only copy, as live USB or installation target.
- Do not write to, reformat, restore over or run invasive recovery on a suspect disk while it holds the only copy. Copy readable data to known-good storage first when safe; physical data recovery or work on a failing disk needs separate expertise and a copy, not experiments on the original.
- Disk capacity reported by NMLB is not free space, health proof or backup. Disk health is often unknown; active SMART queries are disabled. Findings such as `smart_failed`, `disk_failure`, `pending_sectors`, `reallocated_sectors`, `urgent`, `exceeded`, or `not_recommended`, and health warnings call for backup; `wear` reports estimated life consumed; a `candidate` verdict does not prove safety.
- Keep backups and live USB separate. A live session is usually temporary; copy any saved report or rescued data out before shutting down. Confirm which mounted disks hold the only copy before running anything that writes.

## Prepare a trusted GNU/Linux live USB

### Basic checks

- **Image source.** Choose a GNU/Linux distribution you trust that supports this computer's CPU, firmware, storage, network and other hardware, and that provides Python 3.11 or newer if you plan to run NMLB. Obtain the image only from the distribution's official source; use a current, unmodified release for the correct architecture.
- **Image integrity.** Verify the downloaded image against checksums or a signature published by the distribution; for signatures, verify the signing key through a trusted independent channel. Do not trust checksums served from the same compromised download. Reject an image whose checksum or signature does not match.
- **NMLB trust.** Run NMLB only from a trusted checkout or trusted installed package; review local modifications; do not run unknown scripts or copied one-liners against your data.
- **USB stick.** Use a working stick with enough capacity; check for hardware write protection; confirm everything on it is disposable; check that it can be safely erased. Use a second known-good removable disk for backups and reports, not the live USB.
- **Write target.** On the preparation machine, list disks first (for example `lsblk`); unmount partitions on the USB stick; identify exactly which device is the USB stick. Verify the target device once more before writing: choosing an internal disk or backup disk would erase it. Use the distribution-recommended image writer, or an official writing tool, with verify-after-write enabled if available; wait for completion; run `sync`. Media verification in the live environment can check what was written.
- **Boot test.** Boot the live session in inspection-only mode, not installation. Confirm it boots on the target computer before relying on it.

### Prepare the target computer

- Finish backups first; disconnect unnecessary peripherals; connect AC power or a charged battery.
- Save current firmware settings you may change. If you must adjust boot settings, change only what is needed: boot order or one-time boot menu; Secure Boot according to the live distribution's requirements; legacy/CSM mode only if unavoidable and supported; Fast Boot off while diagnosing. Restore originals afterwards. The exact keys and names depend on firmware.
- Select USB boot, choose **Try / Live**, not **Install**, and start a live session. Choose a kernel or safe mode suitable for the hardware. Do not run an installer, disk formatter, recovery mode that writes, or repair tool just to test NMLB. Keep persistence disabled unless you deliberately need it; a trusted read-only or inspection session is safer.
- Inside the live session, confirm you are not on the installed system. Check `python3 --version` for Python 3.11 or newer. Check `uname -m`, storage mounts and which disks contain the only copy before writing anything. NMLB itself needs no network, third-party packages or internet access. Keep backups and reports on separate known-good storage.

### Basic checks before and after

- USB written successfully; correct device was written; checksums or signature verified; write-protect removed; image verified; target powered correctly; UEFI or BIOS boot mode compatible; Secure Boot situation known; target disk not selected for installation; backups complete; live session booted; Python 3.11+ available; NMLB source trusted; output location separate and safe.

## Run NMLB in a suitable Linux environment

### Suitable environment

- **GNU/Linux**, not Android. NMLB rejects other platforms. A trusted live USB session, a rescue Linux installation, or an installed GNU/Linux computer all work; run as a regular user, not root. The live environment's kernel and drivers determine what hardware can be seen; hardware disabled in firmware, absent drivers, or live-image limitations can hide facts.
- **Python 3.11 or newer** on the machine running NMLB. No third-party runtime packages are required.
- The hardware to inspect should be in the target machine, powered on, and visible to this Linux environment. A computer that cannot boot, has no usable OS, or lacks Python 3.11 can still be documented [manually](#record-known-hardware-manually). NMLB cannot inspect a computer that cannot start any Linux environment.
- Run from a trusted checkout as `python3 -B -m nmlb`, or use an installed `nmlb`. Offline operation is normal.

### Inspection commands

```sh
nmlb check
nmlb check --verbose
nmlb check --format json
nmlb check -o assessment.txt
nmlb scan -o machine.json
nmlb assess machine.json
nmlb assess machine.json --format json
nmlb --lang pt-BR check
nmlb --lang en check
```

From a trusted checkout, replace `nmlb` with `python3 -B -m nmlb`. Global options such as `--lang en|pt-BR` come before the command. `nmlb check` scans once and evaluates in memory, printing an assessment; it writes no report unless `-o PATH` is given, in which case `-o PATH` saves the **assessment**. `nmlb scan -o PATH` saves a **MachineReport**; `nmlb assess PATH` evaluates a saved report without scanning this computer; `nmlb assess PATH --format json` produces an AssessmentReport. `nmlb scan -o -` prints machine JSON to stdout; `nmlb assess - < machine.json` reads stdin. Shell redirection bypasses NMLB's safe output checks; prefer `-o PATH`. Want a separate inventory? Use `nmlb scan -o machine.json`, then `nmlb assess machine.json`.

### Save reports safely

- Save into an existing private directory you own, on separate known-good storage when possible; review the JSON before sharing. Hardware descriptions can be identifying; NMLB omits interface names, MAC addresses and raw command output, and scan excludes serial numbers, but other fields can still reveal machine details. Keep personal information out of labels and notes. No report is uploaded.
- Follow [safe output rules](scan.md#saving-safely): trusted ancestors; no symlinks, `..`, shared temporary directories or system trees; choose a fresh name; use `--force` only deliberately on a valid report you own. A live session's in-memory or live-USB temporary files may disappear or not belong to the target; copy verified output to safe storage. Check available space and mounted devices first.
- Review `collectors`, `partial` or `unknown` coverage, `missing_facts`, critical findings, warnings and operational `checks`. `complete` covers only sources examined. An empty list alone cannot prove physical absence; `partial` means incomplete coverage; `unknown` means enumeration was unavailable. A USB device without a driver can be missed. `nmlb check` returns 6 when no hardware facts were detected; still read the output.

### What inspection can and cannot show

- NMLB reads machine, CPU, memory, storage, firmware, battery, network, graphics and OS facts exposed by the currently booted Linux environment; source and uncertainty are recorded; values may be `detected`, `manual`, `estimated`, or `unknown`. Nothing is guessed to fill gaps. OS and hardware facts describe this live or installed environment, not necessarily an OS on the target's internal disk.
- It does not measure free space, test writes, run a RAM test, check or repair filesystems, query active SMART health, test connectivity, verify physical safety, prove remaining disk life, test performance, or confirm compatibility. Disk capacity is not free space; eMMC lifetime values are estimates, not failure-time predictions; driver binding is not proof of link speed, Internet speed or workload success. (Active SMART remains disabled pending physical validation; scan reports health unknown or permission_denied where applicable.)
- `checks` lists operational checks; `missing_facts` lists blockers. Assessment screens the documented Debian 13 amd64 installer profiles against known facts; `candidate` means NMLB's documented initial comparisons found no blocker, not that anything was installed or repaired; `limited` means known shortfalls; `not_evaluable` means facts or references are missing; `not_recommended` means an explicit incompatible CPU, disk failure, or other blocker; verdicts are not physical verification. Verify free space, swap, boot media, hardware support, network service, actual workload, disk health, backups, `missing_facts` and `checks` separately.

## Record known hardware manually

Use `nmlb manual`, or menu choice **2**, when the target cannot run NMLB, cannot boot, has no suitable live USB, has no GNU/Linux or Python 3.11+, or when hardware facts come from a product label, user manual, purchase record or other trusted notes. `nmlb manual` itself needs a suitable GNU/Linux machine with Python 3.11+; it does not require the target to run NMLB. It can run on a different computer; **answer for the target computer**. If no suitable Linux environment exists at all, take notes on paper or a phone and enter them later; do not invent facts.

```sh
nmlb manual -o machine.json
nmlb assess machine.json
nmlb manual --label "Lab PC" -o machine.json
nmlb --lang pt-BR manual -o machine.json
```

- Check manufacturer and model on the product label; check processor specifications; check installed RAM, and usable RAM if known, with correct units; check disk sizes with the units shown; check disk type, interface (SATA/ATA, NVMe, eMMC, SD, USB, Other), fixed vs. removable; check UEFI vs. BIOS, UEFI width, battery, Ethernet, Wi-Fi, video and OS only when known.
- Answer only facts you know. Press **Enter** or type `?` when unsure; type `/q` to cancel. In Portuguese, `Não sei` / `Nao sei` also mean unknown. Leave unknown fields blank or unknown; never guess; never enter serial numbers, personal names or network identifiers. Keep labels descriptive and free of personal information.
- Memory and disk units follow [manual input](manual.md): MB/GB/TB powers of 1000; MiB/GiB/TiB powers of 1024; disk capacity need not match installed RAM units. Fractions of a byte are discarded.
- **Disks.** Count only physical disks you can describe. Do not count partitions, zram, virtual disks or optical devices. Enter `0` only if you know there are none, with complete enumeration; mark the inventory incomplete when unsure. A fixed disk with unknown interface cannot establish eligibility. In `nmlb manual`, disk `health` facts remain unknown; verify health separately. NMLB does not infer disk health from capacity.
- **CPU.** Architecture choices are x86, ARM, RISC-V or other; mark 64-bit support only when confirmed. Running a 32-bit Python process does not exclude a 64-bit CPU.
- **Firmware and boot.** Record BIOS vs. UEFI separately from UEFI width. `nmlb manual` does not ask about Secure Boot; leave it unknown in NMLB and check firmware separately when preparing installation. Boot mode must reflect the target, not the computer running the questionnaire.
- Review numbered answers; edit by number; changing disk count restarts disk questions. **S** saves; **A** saves and assesses. Choose an optional nickname or leave it blank. EOF or cancellation before saving returns 2; Ctrl+C returns 130. All answers may be unknown; a completed unknown report returns 0 with a warning. Type `/q` to cancel.
- A manual MachineReport contains no collector output and no automatically detected hardware. Facts are declarations from you, not verified hardware. `nmlb assess` applies the same rules to known facts but cannot fill `not_evaluable` gaps; verdicts are only as reliable as your source checks. Follow [safe saving](scan.md#saving-safely); review the file before sharing. Save manual reports separately from scan reports; keep originals.

## Inspection vs. repair vs. installation

### Inspection: read-only findings

- **NMLB inspection.** `check`, `scan`, `manual`, `assess`, menu choices **1-4**, verbose output, JSON output and saved reports record or evaluate facts. `nmlb check` writes no report unless `-o PATH`; `-o PATH` on `check` saves an assessment. `nmlb scan` writes machine JSON; `nmlb manual` writes user-entered JSON; `nmlb assess` reads a report; `-o` on assessment saves an assessment, not a system change. Output format, labels and language change reporting, not machine state.
- **No repair or installation.** NMLB does not modify hardware settings, firmware, BIOS/UEFI, boot order, Secure Boot, partitions, filesystems, installed packages, bootloaders, installed OS, disks or backups. Booting a live USB only starts another Linux environment; it is not a repair. Choose live inspection, not an installer; avoid recovery options that mount or modify disks read-write or restore anything unless a separate backup-verified recovery plan says so.
- **Scope limits.** A clean or `candidate` inspection does not prove data safety, disk health, physical safety, restorability, OS installability or future reliability. Stop inspection if backups are incomplete or a disk may hold the only copy.

### Repair: fix what inspection found, separately

- **Separate explicit plan.** A `critical`, `warning`, `smart_failed`, `disk_failure`, `urgent`, `exceeded`, `wear`, `pending_sectors`, `reallocated_sectors`, `unbound`, or `health` finding, a `limited`, `not_recommended`, or `not_evaluable` verdict, or a pending `checks` item calls for investigation, not automatic repair. Review evidence; check logs; confirm root cause; check vendor meaning; distinguish hardware faults from driver, configuration, power, firmware, cable, connector, mount, filesystem, OS or workload problems.
- **Backups first.** Verify backups; preserve originals; avoid repeated attempts on a suspect disk; keep the live USB separate. Suspected physical disk failure means stop relying on the drive and consider known-good replacement or professional recovery; don't run invasive repairs on the only copy. Battery retention percentage is not electrical safety; check battery health only with safe procedures.
- **What NMLB does not do.** It does not reseat RAM, clean contacts, replace failed components, replace disks, repair batteries, repair fans or power supplies, change BIOS/UEFI, restore files, clone disks, run `fsck`, run filesystem repair, scrub arrays, reinstall packages, rebuild bootloaders, restore snapshots, recover deleted files, test physical safety, or perform SMART short/long tests. Physical work requires powering off, safety precautions, correct parts and manufacturer instructions. Software rescue needs its own verified procedure and rollback. Re-run NMLB after repair and verify restored data and normal workloads; keep a record.

### Installation: put an OS on a disk, separately

- **Not an NMLB verdict.** NMLB `check`, `scan`, `assess`, `manual`, verdicts `candidate`, `limited`, `not_evaluable`, `not_recommended`, profiles `light_desktop`, `light_server`, and distribution `debian13` do not install or choose anything. NMLB has no automatic system installation. NMLB screens the documented Debian 13 amd64 installer for initial RAM, raw capacity, CPU architecture, 64-bit support, boot-mode evidence and known blockers; it does not run Debian or any other installer.
- **A `candidate` still needs checks.** Free space; swap; `non_live` installation media; `free_space`; `swap`; `non_live`; `drivers`; `connectivity`; `workload`; `boot`; `health`; `inventory`; `usable_ram`; `network_driver` (`light_server`); `firmware.uefi32_media` when UEFI width is 32; `cpu.*`, `memory.*`, `storage.*`, `firmware.*`, `catalog.*` blockers; disk health; backups; physical safety; vendor hardware support; current kernel drivers; firmware updates; workload requirements; remaining disk life; reliability; restorability. See [assessment](assess.md); `checks` and `missing_facts` name pending items; this list is not permission to install.
- **Separate installation checklist.** Confirm backups restored; choose distribution, version, edition and architecture; verify trusted **non-live installation media**; check UEFI vs. BIOS, UEFI width, Secure Boot and legacy/CSM; check 64-bit CPU and driver support; check disk health; check available space; plan partitions, filesystems, swap, encryption, bootloader location; choose installation type; protect existing data.
- **Confirm target disk.** List disks; verify device name, size, model and contents; confirm nothing else has the only backup or copy; confirm which disk will be erased, reformatted, reused, or have files installed; choose dual boot only with a verified partition plan; require explicit confirmation; don't accept defaults on the wrong disk. Installing onto a disk erases or rewrites what the chosen installer says it will; live inspection did not.
- **Conditions.** Debian's documented installer requirements referenced by NMLB assume swap and non-live installation media; no-desktop `light_server` uses the text installer. Minimum and recommended RAM and raw disk thresholds are only NMLB's initial screening, not a complete installation checklist. Check network only if the chosen installer needs it; offline NMLB inspection does not test it.
- **After installation.** Boot, verify hardware, restore from verified backups onto confirmed targets, verify data, test workloads; re-run NMLB on the installed system or a live USB; keep original data safe until verification completes.
