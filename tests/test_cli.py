import ast
import subprocess
import sys
from pathlib import Path
from string import Formatter

import pytest

from nmlb import cli
from nmlb.model import loads
from nmlb.scan import Context


def test_launcher():
    for name in ("__init__", "__main__"):
        ast.parse(Path(f"nmlb/{name}.py").read_text(), feature_version=(3, 8))


@pytest.mark.parametrize("lang", ["en", "pt-BR"])
@pytest.mark.parametrize("args", [[], ["--help"]])
def test_clone(lang, args):
    run = subprocess.run(
        [sys.executable, "-B", "-m", "nmlb", "--lang", lang, *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert not run.stderr
    assert run.stdout == Path(f"tests/golden/{lang}.txt").read_text()


def test_catalogs():
    def keys(lang):
        return {
            key: {field for _, field, _, _ in Formatter().parse(value)}
            for key, value in cli.messages(lang).items()
        }

    assert keys("en") == keys("pt-BR")


def test_language(monkeypatch, capsys):
    monkeypatch.setenv("LC_ALL", "pt_BR.UTF-8")
    monkeypatch.delenv("NMLB_LANG", raising=False)
    assert cli.main([]) == 0
    assert "Uso:" in capsys.readouterr().out
    monkeypatch.setenv("NMLB_LANG", "en")
    assert cli.main([]) == 0
    assert "Usage:" in capsys.readouterr().out
    assert cli.main(["--lang", "pt-BR", "scan", "--help"]) == 0
    assert "Uso:" in capsys.readouterr().out
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out == "nmlb 0.1.0\n"


def test_stdout(tree, context, capsys):
    assert (
        cli.main(
            [
                "--no-color",
                "--lang",
                "pt-BR",
                "scan",
                "-o",
                "-",
                "--label",
                "\x1b[31mLab\x07",
            ],
            root=tree,
            context=context,
        )
        == 0
    )
    out, err = capsys.readouterr()
    assert loads(out.encode())["label"] == "Lab"
    assert "Relatório parcial" in err
    assert "PRIVATE-CANARY" not in out + err


@pytest.mark.parametrize(
    "args",
    [
        ["scan", "--lang", "en"],
        ["assess"],
        ["manual", "--format", "json"],
        ["--lang", "fr"],
        ["scan", "--label", "a" * 81],
        ["scan", "-o"],
    ],
)
def test_usage(args, capsys):
    assert cli.main(args) == 2
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "env",
    [
        {"ANDROID_ROOT": "/system"},
        {"ANDROID_DATA": "/data"},
    ],
)
def test_unsupported_environment(tmp_path, env):
    assert cli.main(["scan"], context=Context.local(tmp_path, env)) == 4


@pytest.mark.parametrize("system", ["android", "darwin", "win32"])
@pytest.mark.parametrize(
    "args", [["scan"], ["check"], ["manual"], ["assess", "missing.json"]]
)
def test_platform(system, args):
    assert cli.main(args, context=Context(system, False, 1000, "3.13")) == 4


def test_empty(private, tmp_path, context, monkeypatch):
    monkeypatch.setenv("HOME", str(private))
    assert cli.main(["scan"], root=tmp_path, context=context) == 6
    (path,) = (private / "NMLB/reports").glob("nmlb-report-????????T??????Z.json")
    assert loads(path.read_bytes())["cpu"]["model_name"]["value"] is None
    assert cli.main(["scan", "-o", str(path)], root=tmp_path, context=context) == 5


@pytest.mark.parametrize("error,code", [(KeyboardInterrupt, 130), (RuntimeError, 1)])
def test_error(error, code, monkeypatch, capsys):
    def fail(*args):
        raise error("PRIVATE-CANARY")

    monkeypatch.setattr(cli, "scan", fail)
    assert cli.main(["scan"]) == code
    assert "PRIVATE-CANARY" not in capsys.readouterr().err


def test_localized_invalid_usage(capsys):
    assert cli.main(["--no-color", "--lang=pt-BR", "scan", "--invalid"]) == 2
    assert "Argumentos inválidos" in capsys.readouterr().err
