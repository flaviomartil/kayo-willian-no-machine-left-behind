# First Scan · Stage 1

[Português do Brasil](../pt-BR/scan.md)

Use Python 3.11 or later on the Linux computer you want to examine. From the clone, run as a regular user. The scan works offline with the standard library. The `-B` flag prevents Python bytecode writes.

```sh
python -B -m nmlb
python -B -m nmlb --version
python -B -m nmlb scan --help
python -B -m nmlb --lang en scan -o -
python -B -m nmlb scan --label "Lab PC"
```

For an optional installation, run `python -m venv .venv` and `.venv/bin/python -m pip install .`, then use `.venv/bin/nmlb --help`. Installation may need access to build dependencies.

Global options precede `scan`. Language selection uses `--lang en|pt-BR`, then `NMLB_LANG`, then the message locale, defaulting to English. All output is plain text or JSON, including with `NO_COLOR` or `--no-color`. Android and Termux indicators block scanning. A hidden proot environment may escape detection. Record details manually in that case. There is no questionnaire or assessment command in this stage.

## Reading the result

The summary goes to stderr. Use `-o -` for JSON on stdout. With no path, the file is `nmlb-report-YYYYMMDDTHHMMSSZ.json` in the current directory, using the observed UTC clock. A label is optional, up to 80 characters. Keep personal information out of it and review the file before sharing. Hardware descriptions can be identifying. No report is uploaded.

The [MachineReport 0.1 schema](../../schemas/machine-0.1.schema.json) defines typed facts. A detected value includes its source in `via`. An unknown value is null with a reason. The schema reserves manual declarations and estimates with a calculation basis. This scan emits only detected and unknown facts.

- CPU model, family, logical processors and positive flag evidence come from `/proc/cpuinfo` (up to 4 MiB for repeated processor records). Missing flags leave capability unknown. Virtualization flags alone cannot establish availability. Physical core count requires a package/core pair in sysfs for every listed processor.
- Usable RAM and swap come from `MemTotal` and `SwapTotal` in `/proc/meminfo`, in units of 1024 bytes. Zero swap is valid. Installed RAM remains unknown. Other reads are limited to 64 KiB each.
- Other collectors are skipped. Empty lists with unknown enumeration give no evidence of absence. The report describes the current environment, which may be virtualized. It cannot establish hardware health, performance or compatibility.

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
