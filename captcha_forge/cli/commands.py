"""
CaptchaForge CLI — Click command group.

Entry points::

    captcha-forge --help
    captcha-forge generate --type text --difficulty hard --save captcha.png
    captcha-forge batch --count 10 --output-dir ./out
    captcha-forge verify --session <id> --answer ABC123
    captcha-forge server --port 5050
    captcha-forge info

All commands print rich, coloured output via the ``rich`` library.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
from rich import print as rprint

from captcha_forge.core.base import Difficulty
from captcha_forge.core.config import CaptchaConfig
from captcha_forge.core.math_captcha import MathCaptcha
from captcha_forge.core.pattern_captcha import PatternCaptcha
from captcha_forge.core.session import SessionManager
from captcha_forge.core.text_captcha import TextCaptcha
from captcha_forge.effects.colors import ALL_PALETTE_NAMES

console = Console()

# Shared session manager (CLI scope, in-memory)
_session_manager = SessionManager(default_ttl=600, max_attempts=5)

_GENERATORS = {
    "text": TextCaptcha,
    "math": MathCaptcha,
    "pattern": PatternCaptcha,
}

_DIFFICULTIES = [d.value for d in Difficulty]


# ---------------------------------------------------------------------------
# Root group
# ---------------------------------------------------------------------------


@click.group(
    context_settings={"help_option_names": ["-h", "--help"]},
    invoke_without_command=True,
)
@click.version_option("1.0.0", prog_name="captcha-forge")
@click.pass_context
def cli(ctx: click.Context) -> None:
    """
    \b
     ██████╗ ███████╗████████╗ ██████╗██╗  ██╗██████╗
    ██╔════╝ ██╔════╝╚══██╔══╝██╔════╝██║  ██║╚════██╗
    ██║      ███████╗   ██║   ██║     ███████║  ▄███╔╝
    ██║      ╚════██║   ██║   ██║     ██╔══██║ ▀▀══╝
    ╚██████╗ ███████║   ██║   ╚██████╗██║  ██║ ██╗
     ╚═════╝ ╚══════╝   ╚═╝    ╚═════╝╚═╝  ╚═╝ ╚═╝  FORGE

    A professional captcha generator with GUI, REST API, and CLI.
    """
    if ctx.invoked_subcommand is None:
        console.print(
            Panel.fit(
                "[bold cyan]CaptchaForge[/] — run [bold]captcha-forge --help[/] for commands.",
                border_style="cyan",
            )
        )


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------


@cli.command("generate")
@click.option(
    "--type",
    "-t",
    "captcha_type",
    type=click.Choice(list(_GENERATORS.keys())),
    default="text",
    show_default=True,
    help="Captcha type to generate.",
)
@click.option(
    "--difficulty",
    "-d",
    type=click.Choice(_DIFFICULTIES),
    default="medium",
    show_default=True,
    help="Difficulty level.",
)
@click.option(
    "--palette",
    "-p",
    default="random",
    show_default=True,
    help=f"Colour palette name or 'random'. Options: {', '.join(ALL_PALETTE_NAMES)}",
)
@click.option(
    "--length", "-l", type=int, default=None, help="Character count for text captchas."
)
@click.option(
    "--save",
    "-s",
    "save_path",
    type=click.Path(),
    default=None,
    help="Save the captcha image to this path (e.g. captcha.png).",
)
@click.option(
    "--save-dir",
    type=click.Path(),
    default=None,
    help="Save to this directory with an auto-generated filename.",
)
@click.option(
    "--session/--no-session",
    default=True,
    show_default=True,
    help="Create a verification session and print the session ID.",
)
@click.option(
    "--show-answer",
    is_flag=True,
    default=False,
    help="Print the correct answer (testing mode).",
)
@click.option(
    "--json-out", is_flag=True, default=False, help="Print the full result as JSON."
)
@click.option(
    "--seed", type=int, default=None, help="RNG seed for reproducible output."
)
def generate_cmd(
    captcha_type: str,
    difficulty: str,
    palette: str,
    length: Optional[int],
    save_path: Optional[str],
    save_dir: Optional[str],
    session: bool,
    show_answer: bool,
    json_out: bool,
    seed: Optional[int],
) -> None:
    """Generate a single captcha image."""
    diff = Difficulty.from_str(difficulty)
    config = CaptchaConfig()

    with console.status(f"[bold cyan]Generating {captcha_type} captcha…"):
        gen_cls = _GENERATORS[captcha_type]
        kwargs: dict = {}
        if seed is not None:
            kwargs["seed"] = seed
        gen = gen_cls(config=config, palette_name=palette, **kwargs)

        gen_kwargs: dict = {}
        if captcha_type == "text" and length:
            gen_kwargs["length"] = length

        result = gen.generate(difficulty=diff, **gen_kwargs)

    # --- Output -----------------------------------------------------------
    if json_out:
        click.echo(json.dumps(result.to_dict(include_image=False), indent=2))
        return

    # Pretty table
    table = Table(title="CaptchaForge — Generated Captcha", border_style="cyan")
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("Captcha ID", result.captcha_id)
    table.add_row("Type", result.captcha_type)
    table.add_row("Difficulty", f"[yellow]{result.difficulty.value}[/]")
    if show_answer:
        table.add_row("Answer", f"[bold green]{result.answer}[/]")
    else:
        table.add_row("Answer", "[dim]hidden (use --show-answer)[/]")

    for k, v in (result.metadata or {}).items():
        if k not in ("text",):  # don't double-print the answer
            table.add_row(k, str(v))

    console.print(table)

    # --- Session ----------------------------------------------------------
    if session:
        sid = _session_manager.create(result)
        console.print(f"\n[bold]Session ID:[/] [cyan]{sid}[/]")
        console.print(
            f"[dim]Use [/][bold]captcha-forge verify --session {sid} --answer <ANSWER>[/][dim] to test.[/]"
        )

    # --- Save image -------------------------------------------------------
    dest: Optional[str] = save_path
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        dest = os.path.join(save_dir, f"{result.captcha_id}.png")
    if dest:
        result.save(dest)
        console.print(f"\n[bold green]✓[/] Image saved → [underline]{dest}[/]")


# ---------------------------------------------------------------------------
# batch
# ---------------------------------------------------------------------------


@cli.command("batch")
@click.option(
    "--count",
    "-n",
    type=int,
    default=5,
    show_default=True,
    help="Number of captchas to generate.",
)
@click.option(
    "--type",
    "-t",
    "captcha_type",
    type=click.Choice(list(_GENERATORS.keys())),
    default="text",
    show_default=True,
)
@click.option(
    "--difficulty",
    "-d",
    type=click.Choice(_DIFFICULTIES),
    default="medium",
    show_default=True,
)
@click.option("--palette", "-p", default="random", show_default=True)
@click.option(
    "--output-dir",
    "-o",
    type=click.Path(),
    default="./captcha_output",
    show_default=True,
    help="Directory to save generated images.",
)
@click.option(
    "--format",
    "img_format",
    type=click.Choice(["PNG", "JPEG", "BMP"]),
    default="PNG",
    show_default=True,
)
@click.option("--session/--no-session", default=True)
@click.option("--show-answers", is_flag=True, default=False)
@click.option("--json-out", is_flag=True, default=False)
def batch_cmd(
    count: int,
    captcha_type: str,
    difficulty: str,
    palette: str,
    output_dir: str,
    img_format: str,
    session: bool,
    show_answers: bool,
    json_out: bool,
) -> None:
    """Generate a batch of captcha images."""
    os.makedirs(output_dir, exist_ok=True)
    diff = Difficulty.from_str(difficulty)
    config = CaptchaConfig()
    gen = _GENERATORS[captcha_type](config=config, palette_name=palette)

    records = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:
        task = progress.add_task(
            f"[cyan]Generating {count} {captcha_type} captchas…", total=count
        )

        for _ in range(count):
            result = gen.generate(difficulty=diff)
            ext = img_format.lower()
            path = os.path.join(output_dir, f"{result.captcha_id}.{ext}")
            result.save(path, fmt=img_format)

            record: dict = {
                "captcha_id": result.captcha_id,
                "path": path,
                "answer": result.answer if show_answers else "***",
            }
            if session:
                record["session_id"] = _session_manager.create(result)
            records.append(record)
            progress.advance(task)

    if json_out:
        click.echo(json.dumps(records, indent=2))
        return

    table = Table(title=f"Batch Complete — {count} captchas", border_style="green")
    table.add_column("#", justify="right")
    table.add_column("File")
    if show_answers:
        table.add_column("Answer", style="bold green")
    if session:
        table.add_column("Session ID", style="dim")

    for i, rec in enumerate(records, 1):
        row = [str(i), rec["path"]]
        if show_answers:
            row.append(rec["answer"])
        if session:
            row.append(rec.get("session_id", "—"))
        table.add_row(*row)

    console.print(table)
    console.print(
        f"\n[bold green]✓[/] {count} captchas saved to [underline]{output_dir}[/]"
    )


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------


@cli.command("verify")
@click.option(
    "--session",
    "-s",
    "session_id",
    required=True,
    help="Session ID returned by 'generate'.",
)
@click.option("--answer", "-a", required=True, help="User-supplied answer to verify.")
@click.option("--json-out", is_flag=True, default=False)
def verify_cmd(session_id: str, answer: str, json_out: bool) -> None:
    """Verify an answer against an existing session."""
    result = _session_manager.verify(session_id, answer)

    if json_out:
        click.echo(json.dumps(result.to_dict(), indent=2))
        return

    colour = "green" if result.success else "red"
    icon = "✓" if result.success else "✗"
    console.print(
        Panel.fit(
            f"[bold {colour}]{icon} {result.message}[/]\n"
            f"[dim]Session:[/] {session_id}\n"
            f"[dim]Attempts left:[/] {result.attempts_left}\n"
            f"[dim]Code:[/] {result.code}",
            title=f"[bold {colour}]Verification {'Passed' if result.success else 'Failed'}[/]",
            border_style=colour,
        )
    )
    sys.exit(0 if result.success else 1)


# ---------------------------------------------------------------------------
# server
# ---------------------------------------------------------------------------


@cli.command("server")
@click.option("--host", default="0.0.0.0", show_default=True)
@click.option(
    "--port",
    "-p",
    type=int,
    default=None,
    help="Port to bind (default: $PORT or 5050).",
)
@click.option("--debug", is_flag=True, default=False, help="Enable Flask debug mode.")
def server_cmd(host: str, port: Optional[int], debug: bool) -> None:
    """Start the CaptchaForge web GUI and REST API server."""
    from captcha_forge.web.app import run_server

    _port = port or int(os.environ.get("PORT", 5050))
    console.print(
        Panel.fit(
            f"[bold cyan]CaptchaForge Web Server[/]\n"
            f"[dim]Listening on[/] [underline]http://{host}:{_port}[/]\n"
            f"[dim]API base:[/] [underline]http://{host}:{_port}/api[/]",
            border_style="cyan",
        )
    )
    run_server(host=host, port=_port, debug=debug)


# ---------------------------------------------------------------------------
# info
# ---------------------------------------------------------------------------


@cli.command("info")
def info_cmd() -> None:
    """Print library information and configuration defaults."""
    from captcha_forge import __version__

    config = CaptchaConfig()

    console.print(
        Panel.fit(
            f"[bold cyan]CaptchaForge[/] v{__version__}\n"
            f"[dim]Professional captcha generation library[/]",
            border_style="cyan",
        )
    )

    table = Table(title="Default Configuration", border_style="dim")
    table.add_column("Setting", style="bold")
    table.add_column("Value")
    table.add_row("Canvas size", f"{config.width} × {config.height} px")
    table.add_row("Charset", config.charset)
    table.add_row("Text length", f"{config.min_length} – {config.max_length}")
    table.add_row("Background modes", "gradient, solid, noise, pattern")
    table.add_row("Wave amplitude", str(config.wave_amplitude))
    table.add_row("Noise density", str(config.noise_density))
    table.add_row("Session TTL", f"{config.session_ttl}s")
    table.add_row("Max attempts", str(config.max_attempts))
    console.print(table)

    pal_table = Table(title="Available Colour Palettes", border_style="dim")
    pal_table.add_column("Name", style="bold cyan")
    for name in ALL_PALETTE_NAMES:
        pal_table.add_row(name)
    console.print(pal_table)

    diff_table = Table(title="Difficulty Levels", border_style="dim")
    diff_table.add_column("Level")
    diff_table.add_column("Multiplier")
    for d in Difficulty:
        diff_table.add_row(d.value, str(d.multiplier))
    console.print(diff_table)


# ---------------------------------------------------------------------------
# stats
# ---------------------------------------------------------------------------


@cli.command("stats")
def stats_cmd() -> None:
    """Print session statistics for the current CLI session."""
    data = _session_manager.stats()

    table = Table(title="Session Statistics", border_style="blue")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")
    for k, v in data.items():
        table.add_row(k.replace("_", " ").title(), str(v))
    console.print(table)


# ---------------------------------------------------------------------------
# palettes
# ---------------------------------------------------------------------------


@cli.command("palettes")
def palettes_cmd() -> None:
    """List available colour palettes."""
    from captcha_forge.effects.colors import PALETTES

    table = Table(title="Colour Palettes", border_style="magenta")
    table.add_column("Name", style="bold cyan")
    table.add_column("Background sample")
    table.add_column("Text sample")
    table.add_column("Accent sample")

    for name, data in PALETTES.items():
        bg = str(data["backgrounds"][0])
        txt = str(data["texts"][0])
        acc = str(data["accents"][0])
        table.add_row(name, bg, txt, acc)

    console.print(table)


# ---------------------------------------------------------------------------
# quick — generate + immediately prompt for answer (interactive test)
# ---------------------------------------------------------------------------


@cli.command("quick")
@click.option(
    "--type",
    "-t",
    "captcha_type",
    type=click.Choice(list(_GENERATORS.keys())),
    default="text",
    show_default=True,
)
@click.option(
    "--difficulty",
    "-d",
    type=click.Choice(_DIFFICULTIES),
    default="easy",
    show_default=True,
)
@click.option(
    "--save", "-s", "save_path", type=click.Path(), default="quick_captcha.png"
)
def quick_cmd(captcha_type: str, difficulty: str, save_path: str) -> None:
    """Interactive: generate, save, then prompt for the answer (testing shortcut)."""
    diff = Difficulty.from_str(difficulty)
    config = CaptchaConfig()
    gen = _GENERATORS[captcha_type](config=config)

    result = gen.generate(difficulty=diff)
    result.save(save_path)
    sid = _session_manager.create(result)

    console.print(f"\n[bold]Captcha saved →[/] [underline]{save_path}[/]")
    console.print(f"[bold]Session ID:[/] [cyan]{sid}[/]")

    if captcha_type == "pattern":
        console.print(
            f"[dim]Pattern grid: {result.metadata.get('rows')} rows × "
            f"{result.metadata.get('cols')} cols. "
            f"Answer format: R{{row}}C{{col}} (e.g. R2C3)[/]"
        )

    answer = click.prompt("\nEnter your answer")
    vr = _session_manager.verify(sid, answer)

    colour = "green" if vr.success else "red"
    icon = "✓" if vr.success else "✗"
    console.print(f"\n[bold {colour}]{icon} {vr.message}[/]")

    if not vr.success:
        console.print(f"[dim]Correct answer was:[/] [bold]{result.answer}[/]")
