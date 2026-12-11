# No Machine Left Behind

[Português do Brasil](README.pt-BR.md)

Check an older Linux computer for possible reuse as a light desktop or server. NMLB runs offline as a regular user. It reads hardware information and compares it with documented installation requirements. It never installs a distribution.

## Install for your user

Use Linux, Python 3.11 or newer and your distribution's `pipx`. In a trusted copy of this repository, from the directory containing `pyproject.toml`, run without sudo.

```sh
pipx install .
```

This creates an isolated environment. If pipx reports that its commands are outside your PATH, run `pipx ensurepath` and reopen the terminal. Installation may download build tools. NMLB itself only needs Python's standard library. To try it without installing, run `python3 -B -m nmlb` from the checkout.

### Alternative with Python's venv

If pipx is unavailable or refuses the installation directory, use a new private environment from the project directory. The command is available anywhere in the active shell. Repeat the last line from the project directory in a new terminal.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
. .venv/bin/activate
```

## First check

Run `nmlb` and press **1**, then **Enter**. The summary shows the processor, memory, storage, potential uses, Linux candidates and checks still needed. A candidate is an initial estimate. Verify disk health, free space and hardware support before installing.

- **2** opens a [manual questionnaire](docs/en/manual.md). Press Enter when unsure. Review your answers, then save or save and assess.
- **3** saves a hardware report with an optional computer nickname.
- **4** opens a report by number. Press **I** to import an external file.
- **5** changes language for this session.
- **6** exits. Ctrl+D at an empty menu prompt exits and Ctrl+C interrupts.

By default, hardware reports go to the configured Documents folder under `NMLB/reports`, falling back to `~/NMLB/reports`. Review them before sharing.

**On Termux** use `python -B -m nmlb` from the checkout with Python 3.11+. Options 2, 4, 5 and 6 remain available. Reports use the private home directory. Android has been simulated in tests. Physical validation is pending.

With redirected input or output, `nmlb` alone prints help. For a single check without saving a report, use `nmlb check`.

```sh
nmlb --lang en check
nmlb check --verbose
nmlb --no-color check
nmlb scan -o machine.json
nmlb assess machine.json
nmlb check --format json
```

Use `--lang pt-BR` before a command for Brazilian Portuguese. Every warning has a text label. Set `NO_COLOR` or pass `--no-color` to disable terminal colors. Files, pipes and JSON are always uncolored.

[Hardware collection and safe saving](docs/en/scan.md) · [Assessment, limits and technical details](docs/en/assess.md)
