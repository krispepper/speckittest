"""MVC boundary checks (constitution Principles I and IV), done by inspecting source with ast."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"
BLUEPRINTS = ("auth", "dashboard", "people", "projects", "roles", "stories")
ALLOWED_MODEL_NAMES_IN_ROUTES = {"DEVELOPER", "PROJECT_LEAD", "ADMINISTRATOR"}
HTTP_NAMES = {"render_template", "redirect", "request"}


def _py_files(*parts):
    return sorted((APP.joinpath(*parts)).glob("*.py"))


def _imports(tree):
    """Yield (lineno, module, imported_names) for every import."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name, set()
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.lineno, node.module, {a.name for a in node.names}


def _parse(path):
    return ast.parse(path.read_text(), filename=str(path))


def _blueprint_of(module):
    parts = module.split(".")
    return parts[1] if len(parts) > 1 and parts[0] == "app" and parts[1] in BLUEPRINTS else None


ROUTE_FILES = [APP / bp / "routes.py" for bp in BLUEPRINTS]


@pytest.mark.parametrize("path", ROUTE_FILES, ids=lambda p: str(p.relative_to(APP)))
def test_routes_do_not_touch_the_database(path):
    tree = _parse(path)
    problems = []
    for lineno, module, names in _imports(tree):
        if module.split(".")[0] in {"sqlalchemy", "flask_sqlalchemy"}:
            problems.append(f"{lineno}: imports {module}")
        if module == "app.extensions" and "db" in names:
            problems.append(f"{lineno}: imports db")
        if module.startswith("app.models") and not names <= ALLOWED_MODEL_NAMES_IN_ROUTES:
            problems.append(f"{lineno}: imports {sorted(names - ALLOWED_MODEL_NAMES_IN_ROUTES)} from {module}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in {"session", "query"}:
            if isinstance(node.value, ast.Name) and node.value.id == "db" or node.attr == "query":
                problems.append(f"{node.lineno}: uses .{node.attr}")
    assert not problems, f"{path.relative_to(APP)} must call services instead: {problems}"


@pytest.mark.parametrize("blueprint", BLUEPRINTS)
def test_blueprints_do_not_import_each_other(blueprint):
    problems = []
    for path in _py_files(blueprint):
        for lineno, module, _ in _imports(_parse(path)):
            other = _blueprint_of(module)
            if other and other != blueprint:
                problems.append(f"{path.name}:{lineno} imports {module}")
    assert not problems, problems


def test_guards_do_not_import_blueprints():
    path = APP / "guards.py"
    problems = [f"{lineno}: {module}" for lineno, module, _ in _imports(_parse(path)) if _blueprint_of(module)]
    assert not problems, problems


@pytest.mark.parametrize("layer", ["services", "models"])
def test_services_and_models_have_no_http_handling(layer):
    problems = []
    for path in _py_files(layer):
        for lineno, module, names in _imports(_parse(path)):
            if _blueprint_of(module):
                problems.append(f"{path.name}:{lineno} imports Blueprint {module}")
            if module == "flask" and names & HTTP_NAMES:
                problems.append(f"{path.name}:{lineno} imports {sorted(names & HTTP_NAMES)} from flask")
    assert not problems, problems


def test_models_do_not_import_services():
    problems = []
    for path in _py_files("models"):
        for lineno, module, _ in _imports(_parse(path)):
            if module.startswith("app.services"):
                problems.append(f"{path.name}:{lineno} imports {module}")
    assert not problems, problems
