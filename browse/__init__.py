from importlib import metadata as _metadata

__all__ = ["__version__"]

try:
    __version__ = _metadata.version("browse")
except _metadata.PackageNotFoundError:
    __version__ = "0.0.0"
