# Record a computer by hand

[Português do Brasil](../pt-BR/manual.md) · [Assessment](assess.md) · [Saving safely](scan.md#saving-safely)

Use this when the target computer cannot run NMLB. On a GNU/Linux computer with Python 3.11 or newer, run `nmlb manual` or `python3 -B -m nmlb --lang en manual` from a trusted local checkout. The questionnaire runs offline.

## Walkthrough

1. Run `nmlb manual` or choose **2**. Answer for the target computer. Press Enter or type `?` when unsure. Use the numbers shown for choices. Type `/q` to cancel.
2. Check the manufacturer's product label and processor specifications. For example, select x86 and 64-bit support only when confirmed. Skip unknown fields. Never enter serial numbers, personal names or network identifiers.
3. Enter memory with units, for example `4 GiB` installed, or enter a bare number such as `4096` and choose the unit from the list that follows (`/q` cancels there too). You may skip usable memory. For disk capacity use the unit actually shown, such as `32 GB` or `29.1 GiB`. MB, GB and TB use powers of 1000. MiB, GiB and TiB use powers of 1024. A comma or point works. Fractions of a byte are discarded.
4. Count only physical disks you can describe. Enter 0 and confirm completeness only if you know there are none. A partition, zram or a virtual disk must not be entered as physical storage. Mark the inventory incomplete when unsure. A fixed disk with an unknown interface cannot establish eligibility.
5. Record boot mode and UEFI width separately. Skip unknown battery, Ethernet, Wi-Fi, video and OS facts. A reported network adapter has no assumed driver or speed.
6. Review the numbered answers. Enter a question number to edit it. Changing the disk count starts the disk questions again. **S** saves. **A** saves and immediately assesses. Enter an optional computer nickname or leave it blank. A descriptive label such as `Lab PC` helps distinguish reports.

The questionnaire uses stdin and stderr. EOF or cancellation before saving returns 2 and Ctrl+C returns 130. If saving fails, the answers are kept: enter an alternate destination to retry the same report, type `R` to return to the numbered review and correct an answer, or stop to keep exit code 5 without an assessment. The assessment runs only after a successful save; `--verbose` shows its technical details. All answers may be unknown. A completed unknown report returns 0 with a warning. A manual MachineReport has no collectors or automatically detected hardware. The Python version identifies the tool runtime. Manual declarations remain unverified.

## Find and import reports

On Linux, the default for both `scan` and `manual` is **Documents/NMLB/reports**. NMLB reads the quoted XDG_DOCUMENTS_DIR entry in user-dirs.dirs under XDG_CONFIG_HOME or ~/.config, accepting absolute paths and $HOME/ paths without running shell code. Without a configuration file it looks for an existing Documents or Documentos folder. An unavailable or unsafe documents directory falls back to **~/NMLB/reports**. Saving without `-o` prints the exact library folder (shown relative to `~` where possible) and the file name, so the destination is the same one reopened by **4**.

Only saving creates the NMLB subdirectories, with mode 0700 or stricter. An unsafe existing library is rejected. Default filenames use UTC and a numeric suffix on collision. Nicknames stay inside JSON. Explicit `-o` destinations follow the usual safety checks. Only request `--force` when deliberately replacing a valid machine report at an explicit path.

Choose **4** to see the library folder and the valid reports in it. Each entry shows the nickname separately from the manufacturer and model (for example `Lab PC - Lenovo ThinkPad T480`), a readable UTC date (`YYYY-MM-DD HH:MM UTC`) and the origin. Files that cannot be read or validated are skipped and counted, and only the valid entries are numbered. When the library is empty, the browser says so, shows the folder and explains that you can save a report first or import a file. Enter or `/q` returns to the menu. Press **I** to open an external file by path; import reads and validates the file without copying it, an invalid or missing path warns and asks again in the browser instead of leaving it, Enter at the path prompt goes back to the report prompt, and `/q` there leaves the browser. A report that changes after listing is reported as invalid and the list is rebuilt with fresh numbering. Transfer files yourself after checking their contents. NMLB does not request permissions or transfer files automatically.

```sh
nmlb manual --label "Lab PC" -o machine.json
nmlb assess machine.json --verbose
nmlb assess machine.json --format json
```

Use `manual -o -` to send only the machine JSON to stdout. An immediate text assessment then goes to stderr. Shell redirection bypasses file protection. Use `--verbose` for technical evidence. Disk capacity, link speed and estimated eMMC wear do not establish free space, Internet speed or remaining service life.
