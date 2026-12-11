# Record a computer by hand

[Português do Brasil](../pt-BR/manual.md) · [Assessment](assess.md) · [Saving safely](scan.md#saving-safely)

Use this when the computer cannot run NMLB or when you have its specifications on another device. Use Python 3.11 or newer. On Termux, from a trusted local checkout in the private home directory, run `python -B -m nmlb --lang en manual`. This uses the standard library offline. The Android and Termux tests are simulations. Physical validation on the A34 is pending.

## Walkthrough

1. Run `nmlb manual` or choose **2**. Answer for the target computer. Press Enter or type `?` when unsure. Use the numbers shown for choices. Type `/q` to cancel.
2. Check the manufacturer's product label and processor specifications. For example, select x86 and 64-bit support only when confirmed. Skip unknown fields. Never enter serial numbers, personal names or network identifiers.
3. Enter memory with units, for example `4 GiB` installed. You may skip usable memory. For disk capacity use the unit actually shown, such as `32 GB` or `29.1 GiB`. MB, GB and TB use powers of 1000. MiB, GiB and TiB use powers of 1024. A comma or point works. Fractions of a byte are discarded.
4. Count only physical disks you can describe. Enter 0 and confirm completeness only if you know there are none. A partition, zram or a virtual disk must not be entered as physical storage. Mark the inventory incomplete when unsure. A fixed disk with an unknown interface cannot establish eligibility.
5. Record boot mode and UEFI width separately. Skip unknown battery, Ethernet, Wi-Fi, video and OS facts. A reported network adapter has no assumed driver or speed.
6. Review the numbered answers. Enter a question number to edit it. Changing the disk count starts the disk questions again. **S** saves. **A** saves and immediately assesses. Enter an optional computer nickname or leave it blank. A descriptive label such as `Lab PC` helps distinguish reports.

The questionnaire uses stdin and stderr. EOF or cancellation before saving returns 2 and Ctrl+C returns 130. All answers may be unknown. A completed unknown report returns 0 with a warning. A manual MachineReport has no collectors or detected phone hardware. The Python version identifies the tool runtime. Manual declarations remain unverified.

## Find and import reports

On Linux, the default for both `scan` and `manual` is **Documents/NMLB/reports**. NMLB reads the quoted XDG_DOCUMENTS_DIR entry in user-dirs.dirs under XDG_CONFIG_HOME or ~/.config, accepting absolute paths and $HOME/ paths without running shell code. Without a configuration file it looks for an existing Documents or Documentos folder. An unavailable or unsafe documents directory falls back to **~/NMLB/reports**. Termux uses the latter directly.

Only saving creates the NMLB subdirectories, with mode 0700 or stricter. An unsafe existing library is rejected. Default filenames use UTC and a numeric suffix on collision. Nicknames stay inside JSON. Explicit `-o` destinations follow the usual safety checks. Only request `--force` when deliberately replacing a valid machine report at an explicit path.

Choose **4** and enter a number to assess a valid local hardware report. Press **I** to open an external file by path, or Enter to return. Import reads the file without copying it into the library. Transfer files yourself after checking their contents. In Termux, prefer the private home directory. Shared Android storage may lack hard links or suitable permissions. NMLB does not request permissions, transfer files or scan the phone. A hidden proot environment can obscure Android indicators.

```sh
nmlb manual --label "Lab PC" -o machine.json
nmlb assess machine.json --verbose
nmlb assess machine.json --format json
```

Use `manual -o -` to send only the machine JSON to stdout. An immediate text assessment then goes to stderr. Shell redirection bypasses file protection. Use `--verbose` for technical evidence. Disk capacity, link speed and estimated eMMC wear do not establish free space, Internet speed or remaining service life.
