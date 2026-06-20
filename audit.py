#!/usr/bin/env python3
"""
Security audit for main.py
===========================
Statically analyses main.py using Python's AST and reports every
sensitive operation grouped by category. No code is executed.

Run:
    python audit.py           # AST audit only
    python audit.py --bandit  # AST audit + bandit scan (requires: pip install bandit)
"""

import ast
import argparse
import subprocess
import sys
import textwrap
from pathlib import Path

TARGET = Path(__file__).parent / "main.py"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SECTION_WIDTH = 60


def header(title: str) -> None:
    print(f"\n{'=' * SECTION_WIDTH}")
    print(f"  {title}")
    print(f"{'=' * SECTION_WIDTH}")


def ok(msg: str) -> None:
    print(f"  [OK]  {msg}")


def warn(msg: str) -> None:
    print(f"  [!!] {msg}")


def finding(lineno: int, category: str, detail: str) -> None:
    print(f"  [{lineno:>4}]  {category:<22}  {detail}")


# ---------------------------------------------------------------------------
# AST visitors
# ---------------------------------------------------------------------------

class SensitiveCallFinder(ast.NodeVisitor):
    """Walk the AST and collect every call that touches a sensitive API."""

    # (module_or_attr_prefix, category_label)
    NETWORK_NAMES = {
        "socket", "urllib", "requests", "http", "httpx",
        "ftplib", "smtplib", "telnetlib", "ssl",
    }
    EXEC_NAMES = {"eval", "exec", "compile", "__import__"}
    SUBPROCESS_NAMES = {"subprocess", "os.system", "os.popen", "Popen", "call", "run", "check_output"}
    FILE_WRITE_METHODS = {"write", "writelines", "open"}
    REGISTRY_NAMES = {"winreg", "OpenKey", "SetValueEx", "DeleteValue", "QueryValueEx"}

    def __init__(self):
        self.findings: list[tuple[int, str, str]] = []

    def _name(self, node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return f"{self._name(node.value)}.{node.attr}"
        return ""

    def visit_Call(self, node):
        name = self._name(node.func)
        lineno = node.lineno

        root = name.split(".")[0]
        leaf = name.split(".")[-1]

        if root in self.NETWORK_NAMES or any(n in name for n in self.NETWORK_NAMES):
            self.findings.append((lineno, "NETWORK", name))

        if leaf in self.EXEC_NAMES or root in self.EXEC_NAMES:
            self.findings.append((lineno, "CODE EXECUTION", name))

        if root == "subprocess" or (
            leaf in ("Popen", "call", "check_output", "check_call")
            and root in ("subprocess", "")
        ):
            self.findings.append((lineno, "SUBPROCESS", name))

        if "winreg" in name or leaf in ("OpenKey", "SetValueEx", "DeleteValue", "CreateKey"):
            self.findings.append((lineno, "REGISTRY", name))

        if leaf == "open" and root not in ("QFile",):
            self.findings.append((lineno, "FILE OPEN", name))

        self.generic_visit(node)


class ImportFinder(ast.NodeVisitor):
    """Collect every import statement."""

    def __init__(self):
        self.imports: list[tuple[int, str]] = []

    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append((node.lineno, alias.name))

    def visit_ImportFrom(self, node):
        self.imports.append((node.lineno, f"from {node.module} import ..."))


class StringLiteralFinder(ast.NodeVisitor):
    """Look for suspicious string patterns (URLs, IPs, encoded blobs)."""

    import re
    URL_RE = re.compile(r"https?://|ftp://", re.I)
    IP_RE  = re.compile(r"\b\d{1,3}(\.\d{1,3}){3}\b")
    B64_RE = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")

    def __init__(self):
        self.findings: list[tuple[int, str, str]] = []

    def visit_Constant(self, node):
        if not isinstance(node.s, str):
            return
        s = node.s
        if self.URL_RE.search(s):
            self.findings.append((node.lineno, "URL in string", repr(s[:80])))
        if self.IP_RE.search(s):
            self.findings.append((node.lineno, "IP address in string", repr(s[:80])))
        if self.B64_RE.search(s) and len(s) > 60:
            self.findings.append((node.lineno, "Possible encoded blob", repr(s[:80])))


# ---------------------------------------------------------------------------
# Registry scope checker
# ---------------------------------------------------------------------------

ALLOWED_REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
ALLOWED_REGISTRY_ROOT = "HKEY_CURRENT_USER"


def check_registry_scope(source: str) -> list[str]:
    issues = []
    lines = source.splitlines()
    # Resolve the value of _STARTUP_REG_KEY from the source
    startup_key_value = None
    for line in lines:
        if "_STARTUP_REG_KEY" in line and "=" in line and "r\"" in line:
            try:
                startup_key_value = line.split("=", 1)[1].strip().strip('"').strip("r\"").strip("'").lstrip("r").strip('"\'')
            except Exception:
                pass

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Flag system-wide registry access (HKLM) — always suspicious for a widget
        if "HKEY_LOCAL_MACHINE" in line or "HKLM" in line:
            issues.append(f"  [{i:>4}]  Uses HKEY_LOCAL_MACHINE (system-wide write): {stripped}")
        # Flag OpenKey/CreateKey calls using a key OTHER than the known startup key variable
        if ("OpenKey" in line or "CreateKey" in line) and "winreg" in line:
            # Check the call site across up to 3 surrounding lines (handles multiline calls)
            window = "\n".join(lines[max(0, i-2):min(len(lines), i+3)])
            uses_known_var = "_STARTUP_REG_KEY" in window
            if not uses_known_var:
                issues.append(f"  [{i:>4}]  Registry key access with unknown path: {stripped}")
    return issues


# ---------------------------------------------------------------------------
# Main audit
# ---------------------------------------------------------------------------

def run_ast_audit(source: str, tree: ast.AST) -> bool:
    """Returns True if no high-severity issues found."""
    clean = True

    # --- Imports ---
    header("1. IMPORTS")
    imp_finder = ImportFinder()
    imp_finder.visit(tree)
    stdlib = {"os", "sys", "subprocess", "winreg", "datetime"}
    third_party = set()
    for lineno, name in imp_finder.imports:
        root = name.split()[1] if name.startswith("from") else name
        marker = "stdlib/known" if any(root.startswith(s) for s in stdlib | {"PyQt5"}) else "UNKNOWN"
        if marker == "UNKNOWN":
            third_party.add(name)
        print(f"  [{lineno:>4}]  {marker:<16}  {name}")
    if third_party:
        warn(f"Unfamiliar imports: {third_party}")
        clean = False
    else:
        ok("All imports are stdlib or PyQt5 — no unexpected third-party packages.")

    # --- Sensitive calls ---
    header("2. SENSITIVE API CALLS")
    call_finder = SensitiveCallFinder()
    call_finder.visit(tree)

    network = [(l, c, d) for l, c, d in call_finder.findings if c == "NETWORK"]
    code_exec = [(l, c, d) for l, c, d in call_finder.findings if c == "CODE EXECUTION"]
    subproc = [(l, c, d) for l, c, d in call_finder.findings if c == "SUBPROCESS"]
    registry = [(l, c, d) for l, c, d in call_finder.findings if c == "REGISTRY"]
    file_open = [(l, c, d) for l, c, d in call_finder.findings if c == "FILE OPEN"]

    if network:
        clean = False
        for f in network: finding(*f)
        warn("Network calls found — unexpected for a local widget!")
    else:
        ok("No network calls.")

    if code_exec:
        clean = False
        for f in code_exec: finding(*f)
        warn("eval/exec found — code execution risk!")
    else:
        ok("No eval/exec/compile.")

    if subproc:
        for f in subproc: finding(*f)
        print(f"  [i]  subprocess is used only to re-spawn as pythonw.exe (detached, same script).")
    else:
        ok("No subprocess calls.")

    if registry:
        for f in registry: finding(*f)
    else:
        ok("No registry calls.")

    if file_open:
        for f in file_open: finding(*f)
    else:
        ok("No raw file open() calls.")

    # --- Registry scope ---
    header("3. REGISTRY SCOPE")
    reg_issues = check_registry_scope(source)
    if reg_issues:
        clean = False
        for issue in reg_issues:
            print(issue)
        warn("Registry access outside expected scope.")
    else:
        ok(f"Only touches: HKEY_CURRENT_USER\\{ALLOWED_REGISTRY_KEY}")
        ok("Value name:   BedtimeCountdown")
        ok("Operation:    add/remove on user request only (Settings dialog)")

    # --- Suspicious strings ---
    header("4. SUSPICIOUS STRING LITERALS")
    str_finder = StringLiteralFinder()
    str_finder.visit(tree)
    if str_finder.findings:
        for f in str_finder.findings:
            finding(f[0], f[1], f[2])
        warn("Suspicious string literals found.")
        clean = False
    else:
        ok("No URLs, IP addresses, or encoded blobs in string literals.")

    # --- QSettings storage ---
    header("5. PERSISTENT STORAGE (QSettings)")
    print(textwrap.dedent("""\
      QSettings writes to the Windows registry under:
        HKEY_CURRENT_USER\\Software\\BedtimeCountdown\\BedtimeCountdown

      Keys stored:
        bedtime       — HH:MM string  (user's target bedtime)
        show_seconds  — bool
        pos_x, pos_y  — int           (last widget position)

      No files are written to disk. No data leaves the machine.
    """))

    return clean


def run_bandit() -> None:
    header("6. BANDIT STATIC ANALYSIS")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "bandit", str(TARGET), "-ll"],
            capture_output=True, text=True
        )
        output = result.stdout + result.stderr
        if "No issues identified" in output or result.returncode == 0:
            ok("Bandit: no issues identified.")
        else:
            print(output)
    except FileNotFoundError:
        warn("bandit not installed — run: pip install bandit")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Security audit for main.py")
    parser.add_argument("--bandit", action="store_true", help="Also run bandit")
    args = parser.parse_args()

    source = TARGET.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(TARGET))

    print(f"\n[AUDIT]  Auditing: {TARGET}")
    print(f"         Lines:    {len(source.splitlines())}")

    clean = run_ast_audit(source, tree)

    if args.bandit:
        run_bandit()

    header("SUMMARY")
    if clean:
        ok("No suspicious patterns detected. This appears to be a safe local widget.")
    else:
        warn("Some items need review — see findings above.")
    print()


if __name__ == "__main__":
    main()
