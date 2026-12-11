# Hardware scan

[Português do Brasil](../pt-BR/scan.md)

Use Python 3.11 or later on the Linux computer you want to examine. From the clone, run as a regular user. The scan works offline with the standard library. The `-B` flag prevents Python bytecode writes.

```sh
python -B -m nmlb
python -B -m nmlb --version
python -B -m nmlb scan --help
python -B -m nmlb --lang en scan -o -
python -B -m nmlb scan --label "Lab PC"
```

See the [installation and menu guide](../../README.md). Use `scan --verbose` for collector IDs and statuses on stderr. The JSON stays unchanged.

Global options precede `scan`. Language selection uses `--lang en|pt-BR`, then `NMLB_LANG`, then the message locale, defaulting to English. All output is plain text or JSON, including with `NO_COLOR` or `--no-color`. Android and Termux indicators block scanning. A hidden proot environment may escape detection. Record details manually in that case. Use [assess](assess.md) to interpret a report. Use the [manual questionnaire](manual.md) on Linux or Termux.

## Reading the result

The summary goes to stderr. Use `-o -` for JSON on stdout. With no path, the file is `nmlb-report-YYYYMMDDTHHMMSSZ.json` in the [report library](manual.md#find-and-import-reports), using the observed UTC clock and a suffix for collisions. A label is optional, up to 80 characters. Keep personal information out of it and review the file before sharing. Hardware descriptions can be identifying. No report is uploaded.

The [MachineReport 0.1 schema](../../schemas/machine-0.1.schema.json) defines typed facts. A detected value includes its source in `via`. An unknown value is null with a reason. An estimate includes its calculation basis. Only the questionnaire produces manual declarations.

- CPU model, family, logical processors and positive flag evidence come from `/proc/cpuinfo` (up to 4 MiB for repeated processor records). Missing flags leave capability unknown. Virtualization flags alone cannot establish availability. Physical core count requires a package/core pair in sysfs for every listed processor.
- Usable RAM and swap come from `MemTotal` and `SwapTotal` in `/proc/meminfo`, in units of 1024 bytes. Zero swap is valid. Installed RAM remains unknown. Other reads are limited to 64 KiB each.
- Machine vendor, model and optional BIOS strings come from selected DMI attributes. OS ID and version come from `os-release`, read as data. The kernel release, kernel architecture and Python process width describe the running environment.
- Storage reports raw capacity in bytes from 512-byte sectors, media, bus, removability and model when available. It excludes partitions, optical and virtual devices such as zram and special MMC regions. The card type distinguishes MMC from SD. For MMC the pre-EOL byte and both lifetime bytes remain separate and uninterpreted. Capacity gives no measure of free space.
- An observed EFI directory establishes UEFI boot in this environment. Missing EFI evidence leaves boot mode unknown. The firmware width can differ from the CPU width. Secure Boot remains unknown because this build has no validated EFI variable parser.
- The power supply type identifies battery entries. An entry without a readable `present` flag can supply measurements while physical presence remains unknown. Estimated retention is 100 × full / design using only matching units (µWh or µAh), positive design capacity and full capacity between zero and 150% of design. The upper bound is a plausibility check. Missing design capacity leaves the percentage unknown. These data cannot establish physical safety.
- PCI network and display functions are combined with physical network and DRM devices. Driver binding, link state and speed are separate observations. The kernel state `unknown` becomes `kernel_unknown`. An interface name alone cannot identify Ethernet. No connectivity test runs. The report omits interface names, MAC addresses and raw command output.

### Scope and validation

`complete` covers the sources examined. A USB device without a driver can be missed. `partial` indicates incomplete coverage and `unknown` means enumeration was unavailable. An empty list alone cannot prove physical absence. A readable set of power supplies with no battery reports absence within that scope. The collector status also accounts for missing attributes. Local IDs are generated for this report only.

The reader follows directory links within selected sysfs trees, with a depth limit and pinned descriptors. Attribute files and procfs inputs reject symlinks. If the primary OS file cannot be read directly, the reader tries `/usr/lib/os-release`. The internal validator checks IDs across records, collector consistency, core counts and retention arithmetic in addition to the structural schema. Use both layers when checking imported data.

**Active SMART queries are disabled until physical validation under AC-29.** No command-line option enables them. Eligible disks scanned as an ordinary user report `permission_denied`. Running as root does not enable the query. An unavailable result gives no indication of drive health. The dormant ATA executor limits each process to 10 seconds and 1 MiB of combined output within the shared scan deadline. NVMe parsing has synthetic tests only.

The collector checks a shared 25-second deadline around reads. A kernel read already in progress can delay that check. A partial report with evidence returns 0. Code 6 means no hardware facts were detected and the report was still produced. Other codes are 1 for internal failure, 2 for usage, 4 for unsupported platform or Python, 5 for output failure and 130 for interruption.

## Saving safely

Use `-o PATH` inside an existing local directory you own. Ancestors must be trusted and protected from group and other writes. Avoid symlinks, `..`, shared temporary directories and system trees. Root requires a private root-owned directory. New files use mode 0600 or stricter and atomic hard-link publication. On collision choose a fresh name. Use `--force` only to replace an existing valid machine report you own with a single link. It is validated again as input before replacement, with a 2 MiB limit. Concurrent changes by a malicious process with the same user ID are outside the guarantee.

If the filesystem lacks hard links, save locally and copy manually. With stdout, you control redirection and overwrite protection. Atomic publication does not guarantee durability after power loss. Abrupt termination can leave a temporary file.

## Development

```sh
python -m venv .venv
.venv/bin/python -m pip install '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check nmlb tests
```

Run tests from a trusted checkout because output tests create a private temporary directory there. See the [local verification record](../verification.md).
