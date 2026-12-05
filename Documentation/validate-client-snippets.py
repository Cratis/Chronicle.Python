#!/usr/bin/env python3
# Copyright (c) Cratis. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

"""Validate the Python snippets the shared Chronicle documentation shows in its language tabs.

Every snippet file holds fenced code. A ``python`` fence must compile (top-level ``await`` is allowed, because snippets
are excerpts of async code), every name it imports from ``cratis_chronicle`` must exist in the installed client, and
mypy must accept its calls into the client. Each block is type-checked inside an async function with ``store``,
``event_store``, ``event_log`` and ``client`` typed as the client's objects; other names a page defines elsewhere are
left unchecked.
``shell`` and ``toml`` fences are allowed for installation steps. A ``text`` fence is allowed only as an explicit
unsupported or not-applicable note.

Exit codes: 0 every snippet passed, 1 a snippet failed, 2 the check could not run.
"""

from __future__ import annotations

import ast
import importlib
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SNIPPET_ROOT = REPO_ROOT / "Documentation" / "client-snippets"
FENCE_RE = re.compile(r"^```([^\s`]*)[^\n]*\n(.*?)^```\s*$", re.DOTALL | re.MULTILINE)
NOTE_MARKERS = ("does not support this workflow yet", "does not apply to the Python client")
CODE_LANGUAGES = {"python"}
SETUP_LANGUAGES = {"shell", "toml"}
PACKAGE = "cratis_chronicle"
TYPE_CHECK_PRELUDE = """\
from __future__ import annotations

from typing import Any

from cratis_chronicle import ChronicleClient as _Client, EventSequence as _Sequence, EventStore as _Store

store: _Store
event_store: _Store
event_log: _Sequence
client: _Client


async def _snippet() -> None:
"""
# Excerpts reference names their page defines elsewhere, and may redefine the prelude's names.
MYPY_DISABLED = ("name-defined", "no-untyped-def", "var-annotated", "no-redef")


def snippet_files() -> list[Path]:
    return sorted(path for path in SNIPPET_ROOT.rglob("*") if path.suffix in {".md", ".mdx"})


def resolve_module(name: str) -> object:
    try:
        return importlib.import_module(name)
    except ImportError as error:
        raise ValueError(f"imports module '{name}', which does not exist ({error})") from None


def check_imports(tree: ast.AST) -> list[str]:
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == PACKAGE:
            try:
                module = resolve_module(node.module)
            except ValueError as error:
                problems.append(str(error))
                continue
            problems.extend(
                f"imports '{alias.name}' from '{node.module}', which does not exist"
                for alias in node.names
                if alias.name != "*" and not hasattr(module, alias.name)
            )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == PACKAGE:
                    try:
                        resolve_module(alias.name)
                    except ValueError as error:
                        problems.append(str(error))
    return problems


def type_check(blocks: dict[str, str]) -> list[str]:
    """Type-check the Python blocks with mypy. The keys name each block in the problems returned."""
    if not blocks:
        return []
    with tempfile.TemporaryDirectory() as directory:
        names: dict[str, str] = {}
        for index, (where, code) in enumerate(blocks.items()):
            name = f"snippet_{index}.py"
            names[name] = where
            Path(directory, name).write_text(
                TYPE_CHECK_PRELUDE + textwrap.indent(code, "    ") + "\n", encoding="utf-8"
            )
        disabled = [argument for code in MYPY_DISABLED for argument in ("--disable-error-code", code)]
        command = [sys.executable, "-m", "mypy", "--no-incremental", "--follow-imports=silent", *disabled, "."]
        result = subprocess.run(command, cwd=directory, capture_output=True, text=True, check=False)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr or result.stdout)
    offset = TYPE_CHECK_PRELUDE.count("\n")
    problems = []
    for line in result.stdout.splitlines():
        match = re.match(r"^(snippet_\d+\.py):(\d+): error: (.*)$", line)
        if match:
            problems.append(f"{names[match.group(1)]}: line {int(match.group(2)) - offset}: {match.group(3)}")
    if result.returncode == 1 and not problems:
        raise RuntimeError(result.stdout)
    return problems


def check_file(path: Path, typed: dict[str, str]) -> list[str]:
    text = path.read_text(encoding="utf-8")
    fences = FENCE_RE.findall(text)
    if not fences:
        return ["contains no fenced code block"]
    problems: list[str] = []
    for index, (language, code) in enumerate(fences, start=1):
        where = f"block {index}"
        if language == "text":
            if not any(marker in code for marker in NOTE_MARKERS):
                problems.append(f"{where}: a text block must say the workflow is unsupported or does not apply")
            continue
        if language in SETUP_LANGUAGES:
            continue
        if language not in CODE_LANGUAGES:
            problems.append(f"{where}: uses '{language or 'no'}' fences; use python")
            continue
        try:
            tree = compile(code, str(path), "exec", flags=ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        except SyntaxError as error:
            problems.append(f"{where}: line {error.lineno}: {error.msg}")
            continue
        problems.extend(f"{where}: {problem}" for problem in check_imports(tree))
        typed[f"{path.relative_to(REPO_ROOT)}: {where}"] = code
    return problems


def main() -> int:
    try:
        importlib.import_module(PACKAGE)
        importlib.import_module("mypy")
    except ImportError as error:
        print(
            f"could not run: the client is not installed ({error}). Run: python -m pip install -e '.[dev]'",
            file=sys.stderr,
        )
        return 2
    files = snippet_files()
    if not files:
        print(f"could not run: no snippet files under {SNIPPET_ROOT.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 2
    failures = 0
    typed: dict[str, str] = {}
    for path in files:
        for problem in check_file(path, typed):
            failures += 1
            print(f"{path.relative_to(REPO_ROOT)}: {problem}", file=sys.stderr)
    try:
        type_problems = type_check(typed)
    except RuntimeError as error:
        print(f"could not run: mypy failed ({error})", file=sys.stderr)
        return 2
    for problem in type_problems:
        failures += 1
        print(problem, file=sys.stderr)
    print(f"Checked {len(files)} snippet files ({len(typed)} Python blocks type-checked), {failures} problem(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
