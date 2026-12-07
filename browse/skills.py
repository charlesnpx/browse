from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Literal

from browse import __version__


Target = Literal["claude", "codex", "agy", "tools", "all"]
Operation = Literal["plan", "install", "uninstall"]


def bundle_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "skill"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy_path(src: Path, dst: Path) -> None:
    if src.is_dir():
        if dst.exists() or dst.is_symlink():
            if dst.is_dir() and not dst.is_symlink():
                shutil.rmtree(dst)
            else:
                dst.unlink()
        shutil.copytree(src, dst)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _home_for_install(install_root: str | None) -> Path:
    return Path(install_root).expanduser().resolve() if install_root else Path.home()


def _target_specs(target: Target = "all", install_root: str | None = None) -> dict[str, list[tuple[Path, Path]]]:
    bundle = bundle_dir()
    home = _home_for_install(install_root)
    codex_home = home / ".codex" if install_root else Path(os.environ.get("CODEX_HOME") or str(Path.home() / ".codex"))
    specs = {
        "claude": [(bundle / "SKILL.md", home / ".claude" / "skills" / "browse" / "SKILL.md")],
        "codex": [(bundle / "codex", codex_home / "skills" / "browse")],
        "agy": [(bundle / "agy" / "SKILL.md", home / ".gemini" / "config" / "skills" / "browse" / "SKILL.md")],
    }
    if target == "all":
        return specs
    return {target: specs[target]}


def _record_file(path: Path, include_hash: bool) -> dict[str, str]:
    rec = {"path": str(path.resolve())}
    if include_hash and path.exists() and path.is_file():
        rec["sha256"] = _sha256(path)
    return rec


def _records_for_dst(dst: Path, include_hash: bool) -> list[dict[str, str]]:
    if dst.is_dir():
        out = []
        for p in sorted(x for x in dst.rglob("*") if x.is_file()):
            out.append(_record_file(p, include_hash))
        return out
    return [_record_file(dst, include_hash)]


def _planned_records(src: Path, dst: Path) -> list[dict[str, str]]:
    if src.is_dir():
        return [
            {"path": str((dst / p.relative_to(src)).expanduser().resolve())}
            for p in sorted(x for x in src.rglob("*") if x.is_file())
        ]
    return [{"path": str(dst.expanduser().resolve())}]


def _uninstall_records(src: Path, dst: Path) -> list[dict[str, str]]:
    dst = dst.expanduser()
    if dst.is_symlink():
        return [{"path": str(dst.parent.resolve() / dst.name)}]
    if not dst.exists():
        return _planned_records(src, dst)
    return _records_for_dst(dst, include_hash=False)


def delegated_result(
    operation: Operation,
    target: Target = "all",
    *,
    perform: bool = False,
    install_root: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema": 1,
        "name": "browse",
        "version": __version__,
        "operation": operation,
        "kind": "delegated",
        "targets": {},
        "warnings": [],
    }
    if target == "tools":
        result["targets"]["tools"] = {"files": []}
        return result

    specs = _target_specs(target, install_root)
    for target_name, pairs in specs.items():
        files: list[dict[str, str]] = []
        if operation == "uninstall":
            for src, dst in pairs:
                files.extend(_uninstall_records(src, dst))
            if perform:
                for _src, dst in pairs:
                    _remove_path(dst)
        elif operation == "install":
            if perform:
                for src, dst in pairs:
                    _copy_path(src, dst)
            for _src, dst in pairs:
                files.extend(_records_for_dst(dst, include_hash=True))
        else:
            for src, dst in pairs:
                files.extend(_planned_records(src, dst))
        result["targets"][target_name] = {"files": files}
    return result


def install_skills(target: Target = "all", *, json_mode: bool = False, install_root: str | None = None) -> list[str]:
    result = delegated_result("install", target, perform=True, install_root=install_root)
    if json_mode:
        print(json.dumps(result, indent=2))
        return []
    if target == "tools":
        return ["Tools target is managed by mise-en-place via pipx"]
    installed: list[str] = []
    for target_name, info in result["targets"].items():
        for f in info["files"]:
            installed.append(f"{target_name.title()} skill -> {f['path']}")
    return installed


def run_install_contract(args: Any) -> int:
    operation: Operation = "install"
    if getattr(args, "plan", False):
        operation = "plan"
    elif getattr(args, "uninstall", False):
        operation = "uninstall"
    result = delegated_result(
        operation,
        args.target,
        perform=operation != "plan",
        install_root=getattr(args, "install_root", None),
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for target_name, info in result["targets"].items():
            print(f"{operation} {target_name}:", file=sys.stderr)
            for f in info["files"]:
                print(f"  {f['path']}", file=sys.stderr)
    return 0
