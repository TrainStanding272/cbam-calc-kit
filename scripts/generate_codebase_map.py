#!/usr/bin/env python3
"""Generate and verify a deterministic, compact docs/CODEBASE_MAP.md index.

Stdlib-only (Python 3.12+). Produces stable output with zero wall-clock
timestamps or absolute paths so CI can verify freshness via `--check`.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
from pathlib import Path
import re
import sys

SKIP_DIRS = frozenset({
    ".git",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "store-assets",
})

BINARY_EXTS = frozenset({
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".ico",
    ".zip",
    ".xlsx",
    ".xls",
    ".pdf",
    ".mp4",
    ".mp3",
    ".wav",
    ".pyc",
    ".pyo",
    ".so",
    ".whl",
})

SKIP_FILENAMES = frozenset({"HANDOFF.md"})

JS_FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_$]+)\s*\("
)
JS_IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
SH_FUNC_RE = re.compile(
    r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_-]*)\s*\(\)\s*\{"
)
SH_CASE_FLAG_RE = re.compile(
    r"^\s*(?:-[A-Za-z]\|)?(--[a-z][a-z0-9-]*)(?:=\*)?(?:\|-[A-Za-z])?\s*\)",
    re.MULTILINE,
)


def read_text_safe(path: Path) -> str | None:
    """Read UTF-8 text from path, returning None on unreadable files."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def escape_md(text: str) -> str:
    """Escape pipe characters for markdown table cells."""
    return text.replace("|", "\\|")


def collect_repo_files(root: Path, output_path: Path) -> list[Path]:
    """Walk root deterministically, skipping hidden, ignored, and binary files."""
    excluded_rel: set[str] = {"docs/CODEBASE_MAP.md"}
    try:
        excluded_rel.add(output_path.resolve().relative_to(root).as_posix())
    except ValueError:
        pass

    collected: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(root)

        kept_dirs: list[str] = []
        for dirname in sorted(dirnames):
            if dirname in SKIP_DIRS:
                continue
            candidate = current / dirname
            if candidate.is_symlink():
                continue
            if rel_dir == Path("."):
                if dirname.startswith(".") and dirname != ".github":
                    continue
            elif rel_dir == Path(".github"):
                if dirname != "workflows":
                    continue
            else:
                if dirname.startswith("."):
                    continue
            kept_dirs.append(dirname)
        dirnames[:] = kept_dirs

        for filename in sorted(filenames):
            if filename.startswith(".") or filename in SKIP_FILENAMES:
                continue
            full = current / filename
            if full.is_symlink() or not full.is_file():
                continue
            if full.suffix.lower() in BINARY_EXTS:
                continue
            rel_posix = full.relative_to(root).as_posix()
            if rel_posix in excluded_rel:
                continue
            collected.append(full)

    collected.sort(key=lambda p: p.relative_to(root).as_posix())
    return collected


def detect_repo_title(root: Path) -> str:
    """Return a readable repository heading using product_meta.json when present."""
    meta_path = root / "product_meta.json"
    if meta_path.is_file() and not meta_path.is_symlink():
        raw = read_text_safe(meta_path)
        if raw is not None:
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    brand = data.get("brand")
                    if isinstance(brand, str) and brand.strip():
                        return f"# Codebase Map — {brand.strip()} ({root.name})"
            except json.JSONDecodeError:
                pass
    return f"# Codebase Map — {root.name}"


def group_directories(root: Path, files: list[Path]) -> list[tuple[str, list[str]]]:
    """Group files by top-level directory with deterministic ordering."""
    groups: dict[str, list[str]] = {}
    for path in files:
        rel = path.relative_to(root)
        parts = rel.parts
        if len(parts) == 1:
            group = "."
            short = parts[0]
        elif len(parts) >= 2 and parts[0] == ".github" and parts[1] == "workflows":
            group = ".github/workflows"
            short = "/".join(parts[2:])
        else:
            group = parts[0]
            short = "/".join(parts[1:])
        groups.setdefault(group, []).append(short)

    ordered_keys = sorted(groups.keys(), key=lambda k: (0 if k == "." else 1, k))
    return [(k, sorted(groups[k])) for k in ordered_keys]


def analyze_python(path: Path) -> tuple[int, str, list[str]]:
    """Extract line count, key top-level symbols, and argparse CLI flags."""
    text = read_text_safe(path)
    if text is None:
        return 0, "unreadable", []

    lines = text.splitlines()
    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError:
        return len(lines), "parse error", []

    classes: list[str] = []
    public_funcs: list[str] = []
    private_funcs: list[str] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            test_methods = [
                child
                for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                and child.name.startswith("test_")
            ]
            if test_methods:
                classes.append(
                    f"`class {node.name}` (L{node.lineno}, {len(test_methods)} tests)"
                )
            else:
                classes.append(f"`class {node.name}` (L{node.lineno})")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            entry = f"`{node.name}` (L{node.lineno})"
            if node.name.startswith("_"):
                private_funcs.append(entry)
            else:
                public_funcs.append(entry)

    funcs = public_funcs if len(public_funcs) >= 4 else public_funcs + private_funcs
    symbols = classes + funcs
    if len(symbols) > 10:
        symbol_summary = ", ".join(symbols[:10]) + f", +{len(symbols) - 10} more"
    elif symbols:
        symbol_summary = ", ".join(symbols)
    else:
        symbol_summary = "—"

    flags: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
        ):
            for arg in node.args:
                if (
                    isinstance(arg, ast.Constant)
                    and isinstance(arg.value, str)
                    and arg.value.startswith("-")
                ):
                    flags.add(arg.value)

    return len(lines), symbol_summary, sorted(flags)


def _parse_js_object_keys(body: str) -> list[str]:
    """Parse exported identifier keys from a JS object literal body."""
    cleaned = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    cleaned = re.sub(r"//[^\n]*", "", cleaned)
    keys: set[str] = set()
    for chunk in cleaned.split(","):
        token = chunk.strip()
        if not token:
            continue
        key = token.split(":", 1)[0].strip()
        if JS_IDENT_RE.match(key):
            keys.add(key)
    return sorted(keys)


def analyze_javascript(path: Path) -> tuple[int, list[str], list[str]]:
    """Extract line count, exported symbols, and named function definitions."""
    text = read_text_safe(path)
    if text is None:
        return 0, [], []

    lines = text.splitlines()
    functions: list[str] = []
    for idx, line in enumerate(lines, start=1):
        match = JS_FUNC_RE.match(line)
        if match:
            functions.append(f"`{match.group(1)}` (L{idx})")

    exports: list[str] = []
    direct_match = re.search(r"module\.exports\s*=\s*\{([^}]+)\}", text, re.S)
    if direct_match:
        exports = _parse_js_object_keys(direct_match.group(1))
    elif "module.exports" in text:
        return_matches = list(re.finditer(r"return\s*\{([^}]+)\}\s*;", text, re.S))
        if return_matches:
            exports = _parse_js_object_keys(return_matches[-1].group(1))

    return len(lines), exports, functions


def analyze_shell(path: Path) -> tuple[int, list[str], list[str]]:
    """Extract line count, shell functions, and case-arm CLI flags."""
    text = read_text_safe(path)
    if text is None:
        return 0, [], []

    lines = text.splitlines()
    functions: list[str] = []
    for idx, line in enumerate(lines, start=1):
        match = SH_FUNC_RE.match(line)
        if match:
            functions.append(f"`{match.group(1)}` (L{idx})")

    flags = sorted(set(SH_CASE_FLAG_RE.findall(text)))
    return len(lines), functions, flags


def analyze_workflow(path: Path) -> tuple[str, list[str]]:
    """Extract GitHub Actions workflow name and trigger events."""
    text = read_text_safe(path)
    if text is None:
        return path.stem, []

    lines = text.splitlines()
    wf_name = path.stem
    for line in lines:
        m = re.match(r"^name:\s*(.+?)\s*$", line)
        if m:
            wf_name = m.group(1).strip().strip("'\"")
            break

    triggers: set[str] = set()
    for idx, line in enumerate(lines):
        m = re.match(r"^on:\s*(.*)$", line)
        if not m:
            continue
        inline = m.group(1).split("#", 1)[0].strip()
        if inline:
            if inline.startswith("[") and inline.endswith("]"):
                for item in inline[1:-1].split(","):
                    cleaned = item.strip().strip("'\"")
                    if cleaned:
                        triggers.add(cleaned)
            else:
                triggers.add(inline.strip("'\""))
        else:
            block_indent: int | None = None
            for sub in lines[idx + 1 :]:
                stripped = sub.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                indent = len(sub) - len(sub.lstrip(" "))
                if indent == 0:
                    break
                if block_indent is None:
                    block_indent = indent
                if indent == block_indent:
                    km = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:", stripped)
                    if km:
                        triggers.add(km.group(1))
        break

    return wf_name, sorted(triggers)


def build_verification_commands(
    root: Path,
    files: list[Path],
    python_flags: dict[str, list[str]],
) -> list[str]:
    """Assemble deterministic verification commands based on detected repo files."""
    rel_set = {p.relative_to(root).as_posix() for p in files}
    commands: list[str] = ["python3 scripts/generate_codebase_map.py --check"]

    if "scripts/check_quiet.sh" in rel_set:
        commands.append("bash scripts/check_quiet.sh")

    has_tests = any(
        rel.startswith("tests/") and Path(rel).name.startswith("test_") and rel.endswith(".py")
        for rel in rel_set
    )
    if has_tests:
        commands.append("python3 -m unittest discover -s tests -q")

    for rel in sorted(rel_set):
        if rel.startswith("site/") and rel.endswith(".js"):
            commands.append(f"node --check {rel}")

    if "install.sh" in rel_set:
        commands.append("bash -n install.sh")

    if "scripts/build_pack.py" in rel_set:
        if "--out" in python_flags.get("scripts/build_pack.py", []):
            commands.append("python3 scripts/build_pack.py --out /tmp/dist_check")
        else:
            commands.append("python3 scripts/build_pack.py")

    return commands


def render_codebase_map(root: Path, output_path: Path) -> str:
    """Render the complete deterministic markdown codebase map."""
    files = collect_repo_files(root, output_path)
    out: list[str] = [
        detect_repo_title(root),
        "",
        "> Auto-generated deterministic index. Regenerate with `python3 scripts/generate_codebase_map.py`.",
        "",
        "## Directory Overview",
        "",
        "| Directory | Files | Key Files |",
        "| --- | ---: | --- |",
    ]

    for group, short_names in group_directories(root, files):
        if len(short_names) > 6:
            preview = ", ".join(f"`{name}`" for name in short_names[:6])
            preview += f", +{len(short_names) - 6} more"
        else:
            preview = ", ".join(f"`{name}`" for name in short_names)
        out.append(f"| `{escape_md(group)}` | {len(short_names)} | {escape_md(preview)} |")

    py_files = [p for p in files if p.suffix == ".py"]
    python_flags: dict[str, list[str]] = {}
    if py_files:
        out.extend([
            "",
            "## Python Modules & Scripts",
            "",
            "| File | Lines | Key Symbols | CLI Flags |",
            "| --- | ---: | --- | --- |",
        ])
        for path in py_files:
            rel = path.relative_to(root).as_posix()
            line_count, sym_summary, flags = analyze_python(path)
            python_flags[rel] = flags
            flags_str = ", ".join(f"`{f}`" for f in flags) if flags else "—"
            out.append(
                f"| `{escape_md(rel)}` | {line_count} | {escape_md(sym_summary)} | {escape_md(flags_str)} |"
            )

    js_files = [p for p in files if p.suffix == ".js"]
    if js_files:
        out.extend([
            "",
            "## JavaScript Modules",
            "",
            "| File | Lines | Exports | Functions |",
            "| --- | ---: | --- | --- |",
        ])
        for path in js_files:
            rel = path.relative_to(root).as_posix()
            line_count, exports, functions = analyze_javascript(path)
            exports_str = ", ".join(f"`{e}`" for e in exports) if exports else "—"
            if len(functions) > 10:
                funcs_str = ", ".join(functions[:10]) + f", +{len(functions) - 10} more"
            elif functions:
                funcs_str = ", ".join(functions)
            else:
                funcs_str = "—"
            out.append(
                f"| `{escape_md(rel)}` | {line_count} | {escape_md(exports_str)} | {escape_md(funcs_str)} |"
            )

    sh_files = [p for p in files if p.suffix == ".sh"]
    if sh_files:
        out.extend([
            "",
            "## Shell Scripts",
            "",
            "| File | Lines | Functions | CLI Flags |",
            "| --- | ---: | --- | --- |",
        ])
        for path in sh_files:
            rel = path.relative_to(root).as_posix()
            line_count, functions, flags = analyze_shell(path)
            funcs_str = ", ".join(functions) if functions else "—"
            flags_str = ", ".join(f"`{f}`" for f in flags) if flags else "—"
            out.append(
                f"| `{escape_md(rel)}` | {line_count} | {escape_md(funcs_str)} | {escape_md(flags_str)} |"
            )

    wf_files = [
        p
        for p in files
        if p.relative_to(root).parts[:2] == (".github", "workflows")
        and p.suffix in (".yml", ".yaml")
    ]
    if wf_files:
        out.extend([
            "",
            "## CI Workflows",
            "",
            "| Workflow | Name | Triggers |",
            "| --- | --- | --- |",
        ])
        for path in wf_files:
            rel = path.relative_to(root).as_posix()
            wf_name, triggers = analyze_workflow(path)
            triggers_str = ", ".join(f"`{t}`" for t in triggers) if triggers else "—"
            out.append(
                f"| `{escape_md(rel)}` | {escape_md(wf_name)} | {escape_md(triggers_str)} |"
            )

    commands = build_verification_commands(root, files, python_flags)
    out.extend([
        "",
        "## Verification Commands",
        "",
        "```bash",
        *commands,
        "```",
        "",
    ])

    return "\n".join(out)


def display_path(path: Path, root: Path) -> str:
    """Format path relative to root when possible."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Generate or verify a deterministic docs/CODEBASE_MAP.md index."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_root,
        help="Repository root directory to scan (default: repo root).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Target markdown file path (default: <root>/docs/CODEBASE_MAP.md).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether output is up to date without modifying files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"ERROR: root directory does not exist: {root}", file=sys.stderr)
        return 1

    output_path = (
        args.output.resolve()
        if args.output is not None
        else (root / "docs" / "CODEBASE_MAP.md").resolve()
    )
    rendered = render_codebase_map(root, output_path)
    label = display_path(output_path, root)

    if args.check:
        if not output_path.is_file():
            print(
                f"STALE: {label} does not exist. Run python3 scripts/generate_codebase_map.py"
            )
            return 1
        existing = read_text_safe(output_path)
        if existing == rendered:
            print(f"OK: {label} is up to date.")
            return 0
        diff_lines = list(
            difflib.unified_diff(
                (existing or "").splitlines(),
                rendered.splitlines(),
                fromfile=f"a/{label}",
                tofile=f"b/{label}",
                lineterm="",
            )
        )
        print(f"STALE: {label} differs from freshly generated map.")
        max_lines = 40
        for line in diff_lines[:max_lines]:
            print(line)
        if len(diff_lines) > max_lines:
            print(f"... ({len(diff_lines) - max_lines} more diff lines truncated)")
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8", newline="\n")
    line_count = len(rendered.splitlines())
    print(f"WROTE: {label} ({line_count} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
