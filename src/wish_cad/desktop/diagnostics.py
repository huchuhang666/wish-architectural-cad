"""Read-only readiness checks for a first desktop build."""

from importlib.metadata import PackageNotFoundError, version
import os
import sys

from .bridge import RPC, state_path
from ..cad.fonts import selected_font


def inspect(output=None):
    result = {
        "python": sys.executable,
        "platform": sys.platform,
        "dependencies": {},
        "bridge_state": str(state_path()),
        "issues": [],
    }
    from ..assets import DIRECTORY, FURNITURE, FLOOR
    from importlib.util import find_spec

    names = [v[0] for v in FURNITURE.values()] + [FLOOR[0]]
    result["packaged_assets"] = {name: (DIRECTORY / name).is_file() for name in names}
    result["studio_dependencies"] = {
        k: find_spec(k) is not None for k in ("manifold3d", "shapely", "cv2", "pypdf")
    }
    result["studio_check"] = (
        "wish-cad studio diagnose"
        if all(result["studio_dependencies"].values())
        else 'python -m pip install ".[desktop,studio]"'
    )
    issues = result["issues"]
    if not all(result["packaged_assets"].values()):
        issues.append(
            "Missing bundled furniture or floor map. Reinstall the complete release."
        )
    if sys.platform != "win32":
        issues.append(
            "SketchUp desktop build requires Windows. Use wish-cad plan for 2D drawings."
        )
    for name in (
        "wish-architectural-cad",
        "ezdxf",
        "matplotlib",
        "Pillow",
        "numpy",
        "contourpy",
    ):
        try:
            result["dependencies"][name] = version(name)
        except PackageNotFoundError:
            issues.append(
                f"Missing Python package: {name}. Install Wish in this environment."
            )
    try:
        result["cad_font"] = str(selected_font())
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        issues.append(f"CAD font: {exc}")
    try:
        with RPC() as bridge:
            result["sketchup"] = bridge.hello
            model = bridge.call("lifecycle.model_info")["result"]
            result["active_model"] = {
                key: model.get(key) for key in ("title", "modified")
            }
            if model.get("modified"):
                issues.append(
                    "Save or close the current SketchUp model before building."
                )
    except (OSError, RuntimeError, KeyError, ValueError) as exc:
        issues.append(f"SketchUp bridge: {exc}")
    if output is not None:
        output = output.resolve()
        result["output"] = str(output)
        if output.exists():
            issues.append("Choose a new output directory. This path already exists.")
        else:
            parent = next((path for path in output.parents if path.exists()), None)
            if parent is None or not parent.is_dir() or not os.access(parent, os.W_OK):
                issues.append(
                    "Choose an output location under an accessible writable directory."
                )
    result["ok"] = not issues
    return result
