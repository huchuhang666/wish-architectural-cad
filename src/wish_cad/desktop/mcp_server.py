"""Small MCP entrypoint for spec-based Wish jobs."""

from contextlib import redirect_stdout
from importlib import import_module
from logging import WARNING, getLogger
from threading import RLock
from pathlib import Path
import sys

from mcp.server.fastmcp import FastMCP

from .diagnostics import inspect
from .workflow import run
from .. import spec
from ..cli import build_plan, validate_release_spec

server = FastMCP("Wish SU/CAD/PS")
drawing_lock = RLock()


def load(path):
    model = spec.load(Path(path))
    validate_release_spec(model)
    return model


@server.tool()
def wish_doctor(output: str | None = None) -> dict:
    """Check SketchUp connectivity, the active model, the CAD font and a proposed new output path."""
    return inspect(Path(output) if output is not None else None)


@server.tool()
def wish_check(path: str) -> dict:
    """Validate a local JSON building specification without starting desktop applications."""
    return spec.summary(load(path))


@server.tool()
def wish_plan(path: str, output: str) -> dict:
    """Generate editable DXF, PDF and PNG in a new local output directory."""
    with drawing_lock:
        result, report = build_plan(load(path), Path(output))
    return {"ok": result["ok"], "report": str(report), "issues": result["issues"]}


@server.tool()
def wish_build(
    path: str, output: str, photoshop: bool = False, autocad: bool = False
) -> dict:
    """Build a new SKP, SketchUp views, CAD drawings and board PNG. Start with both optional flags off."""
    with drawing_lock:
        result, report = run(
            load(path),
            Path(output),
            ps=photoshop,
            autocad=autocad,
            log=lambda msg: print(msg, file=sys.stderr),
        )
    return {key: result[key] for key in ("ok", "core_ok", "issues", "files")} | {
        "report": str(report)
    }


@server.tool()
def arch_studio(
    action: str,
    config: str | None = None,
    output: str | None = None,
    source: str | None = None,
    style: str | None = None,
    quality: str | None = None,
    example: str | None = None,
) -> dict:
    """Run portable Wish Studio. Start with catalog or diagnose. Use visual with example=tea for the bundled demo. Use plan before revise. Other actions: sync, lookup, native, assets, deliver, verify, bench, batch. Pass absolute config JSON and a new output directory for writes. Never batch interactive desktop jobs."""
    try:
        from ..studio.entry import invoke
    except ImportError as exc:
        raise RuntimeError(
            "Install the [desktop,studio] extras in the same Python environment"
        ) from exc
    with drawing_lock, redirect_stdout(sys.stderr):
        return invoke(action, config, output, source, style, quality, example)


def main():
    # Initialize the native drawing dependency before the Windows stdio event loop.
    with redirect_stdout(sys.stderr):
        import_module("numpy")
    for name in ("ezdxf", "fontTools"):
        getLogger(name).setLevel(WARNING)
    server.run()


if __name__ == "__main__":
    main()
