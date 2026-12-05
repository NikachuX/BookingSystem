"""Проверка границ модулей и отсутствия SQL в HTTP-контроллерах."""

import ast
from pathlib import Path

MODULES = Path(__file__).resolve().parents[1] / "app/modules"


def test_modules_use_public_interfaces_only():
    for file in MODULES.rglob("*.py"):
        owner = file.relative_to(MODULES).parts[0]
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app.modules."):
                parts = node.module.split(".")
                target = parts[2]
                assert target == owner or (len(parts) >= 4 and parts[3] == "public"), (
                    f"{file}: доступ к внутренностям модуля {target} вместо public.py"
                )


def test_controllers_do_not_execute_sql_or_commit():
    for file in MODULES.glob("*/controllers/*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {
                    "execute",
                    "scalar",
                    "scalars",
                    "commit",
                    "rollback",
                    "flush",
                }, file
