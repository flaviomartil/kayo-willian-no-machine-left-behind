# Assess a saved machine report

[Português do Brasil](../pt-BR/assess.md) · [Collect a report](scan.md)

Use Python 3.11 or later. From the checkout, run one of the following commands. With an installed package, replace `python -B -m nmlb` with `nmlb`.

```sh
python -B -m nmlb assess machine.json
python -B -m nmlb --lang pt-BR assess machine.json --format text -o assessment.txt
python -B -m nmlb assess machine.json --format json -o assessment.json
python -B -m nmlb assess - < machine.json
```

The command evaluates the supplied machine, even on a different computer. It does not scan, run SMART queries or contact a service. Text goes to stdout by default. Use `-` for stdin or stdout. Language selection follows [scan](scan.md). JSON uses stable English identifiers, message keys and parameters. The text renderer translates those keys.

## Quick check or saved report

`nmlb check` scans once and evaluates the result in memory. It writes no report unless given `-o PATH`. Like a scan, it returns 6 if no hardware facts were detected. `nmlb assess machine.json` reads only the saved inventory. Both use the same rules.

The default summary shows up to three drive capacities and counts additional drives. Rounded binary units describe capacity, never free space. Active candidates include examples of possible uses. Modes with insufficient resources are labeled limited. Research entries stay in the technical view. Use `--verbose` for thresholds, evidence, checksums, sources and research entries. In an interactive terminal, the compact summary offers `V` to show those technical details without restarting, Enter to go back and `/q` to quit. Use `--format json` for the full AssessmentReport with exact evidence values. To keep the complete inventory, save it separately with `nmlb scan -o machine.json`.

## How to read a decision

Read critical findings first. Then check the target disk, evidence, installation thresholds and pending items. Both profiles screen the Debian 13 amd64 installer. A candidate still needs checks for free space, swap, boot media, hardware support, network service and actual workload. The tool cannot guarantee performance, reliability, physical safety or compatibility.

| Profile | Mode | Minimum RAM | Recommended RAM | Raw capacity of one disk |
| --- | --- | ---: | ---: | ---: |
| `light_desktop` | Desktop | 1 GB | 2 GB | 10 GB |
| `light_server` | No desktop | 512 MB | 1 GB | 4 GB |

The [Debian installer requirements](https://www.debian.org/releases/trixie/amd64/ch03s04.en.html) assume swap and non-Live installation media. The no-desktop mode assumes the text installer. NMLB compares bytes without rounding and uses a local convention of 2^20 bytes per MB and 2^30 per GB. These conversions are local choices. There is no extra performance margin.

1. `not_recommended` applies to this image on an incompatible CPU or to the selected drive with an explicit SMART failure. Back up important data and evaluate any other disk separately. This finding takes priority over missing measurements.
2. `not_evaluable` means a blocking fact or current reference is missing. A 32-bit UEFI needs specific bootloader verification. Unknown firmware leaves a boot check. A 32-bit Python process alone does not exclude a 64-bit CPU.
3. `limited` means a known shortfall in disk capacity or RAM, including RAM between minimum and recommended.
4. `candidate` means initial capacity meets the documented comparison. A Wi-Fi-only server remains eligible. Verify driver binding, connectivity and load separately.

Usable RAM takes precedence. Below minimum, a missing or sufficient installed amount leaves the comparison inconclusive. If both are below minimum, capacity is limited. Installed RAM alone allows a nominal comparison. Usable RAM above installed RAM requires rechecking both.

The target is the largest eligible non-removable physical device of known size, with ascending local ID as the tie-breaker. Sizes are never summed. For scans and [manual reports](manual.md), the comparison requires evidence of a native ATA, NVMe, MMC or SD interface. Suspected virtual disks and uncertain origins cannot establish capacity. An incomplete inventory or unknown size or removability blocks a negative conclusion when it could change the result. A confirmed adequate disk can still qualify. Local IDs refer only to this input.

## Practical reuse recommendations

### Useful workloads

- **Basic desktop tasks.** `light_desktop` can screen a machine for editing text, reading PDFs, browsing, media, photos or other lightweight desktop use. Check drivers, memory headroom, storage, boot, peripherals and the real workload before relying on it.
- **File sharing.** `light_server` can screen a machine for sharing files on a local network. Check disk capacity and health, free space, network link and drivers, permissions, sharing service, memory and any real transfer test; candidate capacity alone does not make sharing work.
- **Small home labs.** `light_server`, sometimes `light_desktop`, can be tried for small lab experiments, test services, backups, printing, monitoring or network sharing. Check what each service requires; a verdict for this Debian profile is not a guarantee for another distribution, container, virtualization stack or workload.

These are possible uses, not performance or reliability promises. Match workloads to verified requirements rather than promised speed.

### Consider storage, network, memory and driver limitations

- **Storage.** Raw capacity of one eligible disk is compared; it is not free space, usable space after backups, or a storage requirement for the workload itself. Check free space, disk health, removability, interface, target selection, inventory, backup needs and any minimum imposed by the actual workload.
- **Network.** A driver being bound or Wi-Fi/Ethernet being present does not prove link quality, speed, addressing, permissions, firewall rules or a required service. Check `network_driver`, `unbound`, pending checks, actual connectivity and any workload-specific test.
- **Memory.** Check installed versus usable RAM, `minimum`, `recommended`, `limited`, `usable_ram`, `ram_*` results, other reservations and suitable swap. A `limited` result can mean known RAM or disk shortfall; `not_evaluable` can mean memory facts are missing or inconsistent.
- **Drivers.** Check storage, network, graphics, firmware, peripherals and other kernel drivers on the intended kernel. A driver missing on one kernel may exist on another, and bound drivers do not prove full compatibility.

### Reading candidate, limited and inconclusive outcomes

1. `candidate` means the documented nominal-capacity comparison passed. It is not proof of performance, reliability, physical safety, full hardware support or successful real-world use. Check `checks`, `missing_facts`, findings, documented conditions and physical tests.
2. `limited` means a known shortfall in RAM or disk capacity, including RAM between minimum and recommended. Read `params.ram`, `params.disk`, `requirements`, `missing_facts` and `checks`; consider workloads that fit, or verify whether other hardware can be added. It does not mean all use is impossible.
3. `not_evaluable` renders as Inconclusive. Required facts, consistent measurements or current references are missing, or blocking evidence prevents a conclusion. Check `missing_facts`, `checks`, findings, `inconclusive`, evidence and catalog status; inconclusive does not mean incompatible, unsafe or definitely unusable.
4. `not_recommended` marks a known blocker for this image, such as incompatible CPU or explicit target-disk SMART failure. Back up data and evaluate other options separately.

### Documented requirements, heuristics and physical tests

1. **Documented requirements.** Requirements marked `documented` come from the linked source, such as the Debian 13 amd64 installer's stated RAM, disk, swap, non-Live and text-installer conditions for `no_desktop`, supported image and architecture. The table above reproduces the currently bundled comparison. Check current upstream documentation because thresholds can change. `tool_semantics` explains tool output meaning, not extra hardware evidence.
2. **Heuristics.** `heuristic` items and NMLB's local rules are conservative screening. Disk choice, capacity checks, verdicts, workload suggestions and generated examples are local heuristics, not vendor certification, benchmarks or measurements. A `candidate` still depends on documented requirements being sufficient for the actual reuse.
3. **Physical tests.** Remaining `checks` are operational checks to run on the machine; NMLB does not perform them all. Test boot, installation, drivers, storage, network, memory stability, peripherals, backups/recovery and real workloads. Check output on the intended kernel, distribution and workload. Physical tests are separate from documented thresholds and heuristic verdicts.

**No performance promise.** Candidate and limited outcomes concern nominal capacity only. Performance, reliability, physical safety, compatibility, security, energy use and useful speed for a workload remain unverified unless separately tested; no performance result is implied.

## Health and uncertainty

- eMMC lifetime A and B are independent. Codes 0x01 through 0x0A indicate estimated consumption from (code − 1) × 10% to code × 10%. Code 0x0B exceeds maximum estimated life. Pre-EOL 0x01 means normal, 0x02 warning and 0x03 urgent. Other values, including zero, have no interpretation. Warnings call for backup. No code predicts failure time.
- A reported SMART failure with smartctl provenance is critical. ATA reallocated or pending sector counts require vendor context. A missing health reading cannot confirm a healthy disk. Active SMART remains disabled pending physical validation.
- Battery retention requires matching units and valid full and design capacities. Missing design capacity leaves the percentage unknown. Retention cannot establish electrical safety. A driver missing on the observed kernel may be available on another.

## Catalog and traceability

The bundled [catalog](../../nmlb/rules/distributions.json) and [references](../../nmlb/rules/references.json) use the 2026-12-11 verification date recorded in technical specification draft 3. Debian 13 amd64 and Debian 12 i386 are active. The [Bookworm i386 hardware requirements](https://www.debian.org/releases/bookworm/i386/ch02s01.en.html) state that Debian 12 will not run on 586 (Pentium) or earlier processors, so the minimum supported CPU generation is i686 (Pentium Pro or newer). The [Bookworm installer requirements](https://www.debian.org/releases/bookworm/i386/ch03s04.en.html) recommend a Pentium 4 at 1 GHz for a desktop and give 1 GB minimum, 2 GB recommended and 10 GB disk for a desktop, and 256 MB minimum, 512 MB recommended and 4 GB disk without a desktop. Both modes assume swap and non-Live installation media; the no-desktop mode assumes the text installer. A 64-bit x86 CPU exceeds the i686 minimum. A 32-bit x86 CPU is a candidate only when the collected facts show explicit i686 capability or verified x86-64 support; a CPU family or generation alone remains informative but inconclusive. Debian 12 [LTS coverage](https://www.debian.org/News/2026/20260712) includes i386 through 2028-06-30, limited to some architectures and packages. A non-x86 CPU is not recommended for either image. A 32-bit UEFI remains inconclusive for both images until the specific boot medium is verified.

antiX 26.1, Void Linux i686 and MX Linux 25 remain research entries and stay inconclusive. The [antiX FAQ](https://robin-antix.codeberg.page/antiX-FAQ/antiX26/) gives figures from 256 MB plus swap for antiX-core and a 512 MB recommended minimum, but no support end date was found. The [Void Handbook](https://docs.voidlinux.org/installation/index.html) requires a Pentium 4 with SSE2 for i686, which the collected facts cannot verify, and gives no recommended desktop figures. The [MX 25 manual](https://raw.githubusercontent.com/MX-Linux/mx-docs/master/mxum_en.pdf) is 64-bit only and states free-space figures rather than raw disk capacity, with no MX support end date found.

The evaluator uses its own UTC date. Exactly 180 days after verification is still within the window. An older reference or a reached support end is stale. A clock earlier than the rule update or entry verification date is untrusted. Check UTC independently and review official sources. A far-future clock can look like an old catalog. There are no automatic updates.

The [AssessmentReport 0.1 schema](../../schemas/assessment-0.1.schema.json) records the SHA-256 of the exact input bytes. This correlates reports without authenticating them. Each evidence path uses the input's local item ID inside brackets. `missing_facts` lists blockers and `checks` lists operational checks. Review reports before sharing.

## Files and exit codes

Use a regular UTF-8 MachineReport 0.1 file up to 2 MiB. Invalid or unsupported input returns 3. A valid but inconclusive assessment returns 0. Usage errors return 2, unsafe output 5 and interruption 130. The [safe output rules](scan.md#saving-safely) apply. With `--force`, only a previous assessment of the same format can be replaced. Verbose text includes a checksum to detect edits. Compact files store it in a user extended attribute. If the filesystem lacks this feature or a copy loses the attribute, use a new filename because replacement is refused. Keep the input and output separate. Redirection by the shell is outside these safeguards.
