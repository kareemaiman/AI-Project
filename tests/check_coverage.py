"""
Checks that every function, method and class is exercised by the tests.

Runs the test suite under coverage, then checks that each function body in the
project executed at least one line; declarations with nothing to run (field-only
classes, abstract methods) must be named in a test. Exits with status 1 and lists any that did not.

Usage: python tests/check_coverage.py
"""

import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ["algorithms", "analysis", "core", "generators", "importers", "tools", "ui"]


def source_files():
    """Every project source file."""
    files = list(ROOT.glob("*.py"))
    for package in PACKAGES:
        files += (ROOT / package).glob("*.py")
    return sorted(files)


def has_no_runnable_body(node) -> bool:
    """True for abstract methods and classes that only declare fields."""
    if isinstance(node, ast.ClassDef):
        return all(isinstance(s, (ast.AnnAssign, ast.Expr)) for s in node.body)
    return any(getattr(d, "id", "") == "abstractmethod" for d in node.decorator_list)


def definitions(path: Path):
    """(name, first body line, last line, declaration only) of each function, method and class."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if len(body) > 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                body = body[1:]  # Skip the docstring
            yield node.name, body[0].lineno, node.end_lineno, has_no_runnable_body(node)


def main() -> int:
    """Runs the tests with coverage and reports unexercised definitions."""
    with tempfile.TemporaryDirectory() as folder:
        data, report = f"{folder}/data", f"{folder}/report.json"
        base = [sys.executable, "-m", "coverage"]
        tests = subprocess.run(
            base + ["run", f"--data-file={data}", "--branch", "-m", "pytest", "tests", "-q",
                    "-p", "no:cacheprovider"], cwd=ROOT
        )
        if tests.returncode:
            return tests.returncode
        # PySide6 reports code from files that do not exist on disk
        subprocess.run(base + ["json", "-i", f"--data-file={data}", "-o", report, "-q",
                               "--omit=*shibokensupport*,*signature_bootstrap*"], cwd=ROOT, check=True)
        results = json.loads(Path(report).read_text())

    measured = {(ROOT / name).resolve(): info for name, info in results["files"].items()}
    missing, total, statements, covered = [], 0, 0, 0
    tests_text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
    for path in source_files():
        info = measured.get(path.resolve())
        ran = set(info["executed_lines"]) if info else set()
        if info:
            statements += info["summary"]["num_statements"]
            covered += info["summary"]["covered_lines"]
        for name, first, last, declaration in definitions(path):
            total += 1
            # A declaration has nothing to run, so a test must at least name it
            done = name in tests_text if declaration else ran & set(range(first, last + 1))
            if not done:
                missing.append(f"{path.relative_to(ROOT)}:{first} {name}")

    print(f"Definitions exercised: {total - len(missing)}/{total}")
    print(f"Statements executed: {covered}/{statements} ({covered / max(1, statements):.1%})")
    for item in missing:
        print("  NOT EXERCISED", item)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
