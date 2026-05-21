"""Command line interface for constraintsmith."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from constraintsmith.client import ClientConfig, MiMoClient
from constraintsmith.orchestrator import Smith, SolveResult

console = Console()


def _build_smith(model: str | None, base_url: str | None, api_key: str | None) -> Smith:
    config = ClientConfig.from_env(model=model, base_url=base_url, api_key=api_key)
    return Smith(client=MiMoClient(config=config))


def _render(result: SolveResult) -> None:
    if result.error:
        console.print(Panel(result.error, title="error", border_style="red"))
        return
    if result.spec:
        console.print(Panel(result.spec.summary or "(no summary)", title="problem"))
        if result.spec.reasoning_trace:
            console.print(Panel(result.spec.reasoning_trace, title="reasoning", border_style="dim"))

        var_tbl = Table(title="variables", show_lines=False)
        var_tbl.add_column("name", style="cyan")
        var_tbl.add_column("type")
        var_tbl.add_column("domain")
        for v in result.spec.variables:
            domain = "-"
            if v.domain_min is not None or v.domain_max is not None:
                domain = f"[{v.domain_min if v.domain_min is not None else '-inf'}, "
                domain += f"{v.domain_max if v.domain_max is not None else '+inf'}]"
            var_tbl.add_row(v.name, v.type, domain)
        console.print(var_tbl)

    if result.solution:
        if result.solution.status == "sat":
            sol_tbl = Table(title="solution", show_lines=False)
            sol_tbl.add_column("variable", style="cyan")
            sol_tbl.add_column("value", style="green")
            for k, val in result.solution.assignments.items():
                sol_tbl.add_row(k, str(val))
            console.print(sol_tbl)
        elif result.solution.status == "unsat":
            console.print(Panel("UNSAT — no assignment satisfies all constraints.",
                                title="solution", border_style="yellow"))
        else:
            console.print(Panel("UNKNOWN — solver could not decide within the timeout.",
                                title="solution", border_style="yellow"))


@click.command()
@click.argument("problem", required=False)
@click.option("--file", "file_path", type=click.Path(exists=True, dir_okay=False, path_type=Path),
              default=None, help="Read problem text from a file.")
@click.option("--model", default=None, help="Override MIMO_MODEL.")
@click.option("--base-url", default=None, help="Override MIMO_BASE_URL.")
@click.option("--api-key", default=None, help="Override MIMO_API_KEY.")
@click.option("--timeout-ms", default=10_000, type=int, show_default=True)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON instead of a table.")
def cli(
    problem: str | None,
    file_path: Path | None,
    model: str | None,
    base_url: str | None,
    api_key: str | None,
    timeout_ms: int,
    as_json: bool,
) -> None:
    """Solve a natural-language constraint problem with MiMo + Z3.

    Provide PROBLEM as a positional arg, --file PATH, or pipe via stdin.
    """
    if file_path:
        text = file_path.read_text(encoding="utf-8")
    elif problem:
        text = problem
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        click.echo("error: no problem provided. Pass a string, --file, or pipe stdin.", err=True)
        sys.exit(2)

    smith = _build_smith(model, base_url, api_key)
    result = smith.solve(text, timeout_ms=timeout_ms)

    if as_json:
        click.echo(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        _render(result)

    if result.error or (result.solution and result.solution.status != "sat"):
        sys.exit(1)


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
