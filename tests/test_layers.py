"""Enforces docs/ARCHITECTURE.md §3: imports only point down the layer stack, and the core stays pure."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "okaeri"

LAYER = {  # higher number = higher layer
    # 0 · core: decisions in plain code, no network (rules A2, A3)
    "config": 0, "safety": 0, "director": 0, "memory": 0, "alerts": 0, "usage": 0, "guard_policy": 0, "homework": 0, "song": 0, "auth": 0, "moves": 0, "practice": 0,
    # 1 · adapters and content: one place per outside service (rule A1)
    "prompts": 1, "brain": 1, "voice": 1, "ears": 1, "perxona": 1, "guards": 1, "guard": 1, "seed": 1, "music": 1, "weather": 1,
    # 2 · the companion: orchestrates a turn, talks to the model only through `brain`
    "companion": 2, "rail": 2,
    # 3 · the web app wires everything together
    "app": 3, "__init__": 3,
}
NETWORK = {"httpx", "fastapi", "starlette", "google", "requests", "urllib"}
NO_NETWORK = {name for name, layer in LAYER.items() if layer == 0} | {"companion", "rail"}


def imports(path: Path) -> tuple[set[str], set[str]]:
    """(okaeri modules imported, third-party top-level packages imported)."""
    inner, outer = set(), set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            if node.level:  # relative: from .x import y / from . import x
                if node.module:
                    inner.add(node.module.split(".")[0])
                else:
                    inner.update(a.name for a in node.names)
            elif node.module:
                outer.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            outer.update(a.name.split(".")[0] for a in node.names)
    return inner, outer


def test_every_module_has_a_layer():
    modules = {p.stem for p in PACKAGE.glob("*.py")}
    assert modules <= set(LAYER), f"add new modules to LAYER: {sorted(modules - set(LAYER))}"


def test_imports_point_down():
    for path in PACKAGE.glob("*.py"):
        inner, _ = imports(path)
        for target in inner:
            assert LAYER[target] <= LAYER[path.stem], f"{path.stem} (layer {LAYER[path.stem]}) imports {target} (layer {LAYER[target]})"


def test_core_and_companion_never_touch_the_network():
    for name in NO_NETWORK:
        _, outer = imports(PACKAGE / f"{name}.py")
        assert not (outer & NETWORK), f"{name} imports {outer & NETWORK}; network calls belong in an adapter"
