"""Guards that keep the CLI self-documenting.

Typer builds `--help` from command docstrings and per-option `help=` text, so the
only way help stays current is to require it for every command and flag. These
tests fail CI if a new command or option ships without explanation — that's the
"always up to date" guarantee.
"""

import click
import typer

from tgoyemek.cli import app


def _commands(group, prefix=""):
    """Yield (qualified_name, click.Command) for every leaf command, recursing
    into sub-groups (e.g. `config`)."""
    for name, cmd in group.commands.items():
        qual = f"{prefix}{name}"
        if isinstance(cmd, click.Group):
            yield from _commands(cmd, prefix=f"{qual} ")
        else:
            yield qual, cmd


def test_every_command_has_help():
    root = typer.main.get_command(app)
    missing = [name for name, cmd in _commands(root) if not (cmd.help or "").strip()]
    assert not missing, "Commands missing a docstring/help: " + ", ".join(missing)


def test_every_option_and_argument_has_help():
    root = typer.main.get_command(app)
    missing = []
    for name, cmd in _commands(root):
        for p in cmd.params:
            if p.name == "help":  # the auto-generated --help flag
                continue
            if not (getattr(p, "help", None) or "").strip():
                missing.append(f"{name} → {p.name}")
    assert not missing, "Params missing help text:\n  " + "\n  ".join(missing)


def test_app_has_description_and_examples():
    root = typer.main.get_command(app)
    assert (root.help or "").strip(), "top-level app help is empty"
    assert (root.epilog or "").strip(), "top-level app epilog (examples) is empty"
