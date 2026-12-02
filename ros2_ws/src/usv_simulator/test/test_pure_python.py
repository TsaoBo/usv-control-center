"""守門測試：純邏輯模組不可以依賴 rclpy（architecture.md 第 2 節）。"""

import ast
from pathlib import Path

PURE_MODULES = ["state_machine.py", "kinematics.py", "battery.py", "simulation.py"]
PKG_DIR = Path(__file__).resolve().parent.parent / "usv_simulator"


def imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_pure_modules_do_not_import_rclpy() -> None:
    for name in PURE_MODULES:
        assert "rclpy" not in imported_roots(PKG_DIR / name), name
