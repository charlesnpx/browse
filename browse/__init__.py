import tomllib as _tomllib
from importlib import metadata as _metadata
from pathlib import Path as _Path

__all__ = ["__version__"]


def _resolve_version() -> str:
    try:
        return _metadata.version("browse")
    except _metadata.PackageNotFoundError:
        pyproject = _Path(__file__).resolve().parent.parent / "pyproject.toml"
        try:
            return _tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
        except Exception:
            return "0.0.0"


__version__ = _resolve_version()
