"""The code level of the C4 model, generated from the web apps' Python: each module of a component a box, its public
functions and classes its rows, and an arrow to each module or component it imports from.

The rest of architecture.squinch is written by hand: this rewrites only the text between a component's two markers,
`// generated: <component> modules` and `// end generated: <component> modules` (its modules), and between
`// generated: code arrows` and `// end generated: code arrows` (their arrows, at the top level, with full paths).

Run it from anywhere, after a change to a component's modules, then check and render the model:
    python docs/diagrams/generate_code.py
"""

import ast
import re
import textwrap
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SOURCE = _REPO / "python" / "src"
_MODEL = Path(__file__).resolve().parent / "architecture.squinch"

# each component of the web apps server and its modules, under python/src. a module in none is left out of the
# drawing, and so is an arrow to it
_COMPONENTS = {
    "webapps.server.shared.submit": [
        "_shared/ui/submit_flow.py",
        "_shared/ui/submit_dialog.py",
        "_shared/ui/load_report_box.py",
        "_shared/core/warehouse/submission.py",
    ],
    "webapps.server.shared.check": [
        "_shared/core/warehouse/draft_check.py",
        "_shared/core/warehouse/draft_checks.py",
        "_shared/core/warehouse/failures_feedback_load.py",
        "_shared/core/warehouse/failures_feedback_row.py",
        "_shared/core/warehouse/failures_feedback_lineage.py",
        "_shared/core/warehouse/failures_feedback_cell.py",
    ],
    "webapps.server.shared.load": ["_shared/core/warehouse/load_dataset.py"],
    "webapps.server.shared.drafts": [
        "_shared/core/draft.py",
        "_shared/core/database/walk_rows.py",
        "_shared/core/database/saved_settings.py",
        "_shared/core/database/lakebase.py",
    ],
    "webapps.server.shared.dims": ["_shared/core/warehouse/rooms.py"],
}

# the components drawn down to their modules: each needs its markers in the model
_EXPANDED = ["webapps.server.shared.submit"]

# a description longer than this is cut at a word
_DESCRIPTION_LENGTH = 160
_SUBTITLE_LENGTH = 40


def _get_module_name(path: str) -> str:
    return path.removesuffix(".py").replace("/", ".")


def _get_node_id(path: str) -> str:
    return Path(path).stem


def _get_description(tree: ast.Module) -> str:
    # the docstring's first paragraph, on one line
    docstring = ast.get_docstring(tree) or ""
    first_paragraph = " ".join(docstring.split("\n\n")[0].split())
    return textwrap.shorten(first_paragraph, _DESCRIPTION_LENGTH, placeholder=" …").replace('"', "'")


def _get_fields(tree: ast.Module) -> list[tuple[str, str]]:
    # the module's public functions and classes, each class followed by its public methods, as name and kind
    fields = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            fields.append((node.name, "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            fields.append((node.name, "class"))
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("_"):
                    fields.append((f"{node.name}.{item.name}", "method"))
    return fields


def _get_imports(tree: ast.Module, module_names: set[str]) -> dict[str, list[str]]:
    # the modules this one imports from, among module_names, each with the names it takes. both spellings:
    # `from package.module import name` and `from package import module`
    imports: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.module is None:
            continue
        for alias in node.names:
            if node.module in module_names:
                imports.setdefault(node.module, []).append(alias.name)
            elif f"{node.module}.{alias.name}" in module_names:
                imports.setdefault(f"{node.module}.{alias.name}", []).append(alias.name)
    return imports


def _shorten_names(names: list[str]) -> str:
    # an arrow's subtitle is one line, cut at about this length
    return textwrap.shorten(", ".join(names), _SUBTITLE_LENGTH, placeholder=" …")


def _replace_region(text: str, marker: str, body: str) -> str:
    start = rf"^[ \t]*// generated: {re.escape(marker)}\n"
    end = rf"^[ \t]*// end generated: {re.escape(marker)}$"
    pattern = re.compile(rf"({start})(.*?)({end})", re.M | re.S)
    if not pattern.search(text):
        raise SystemExit(f"architecture.squinch has no region `// generated: {marker}`")
    indent = re.search(rf"^([ \t]*)// generated: {re.escape(marker)}$", text, re.M).group(1)
    lines = "".join(f"{indent}{line}\n" if line else "\n" for line in body.splitlines())
    return pattern.sub(lambda match: match.group(1) + lines + match.group(3), text, count=1)


def _draw_module(path: str, tree: ast.Module) -> str:
    rows = [f"{name}  {kind}" for name, kind in _get_fields(tree)]
    fields = "\n".join(f"    {row}" for row in rows)
    return (
        f'{_get_node_id(path)} = sys/file-code "{Path(path).name}" {{\n'
        f'  subtitle: "[Code: Python module]"\n'
        f'  description: "{_get_description(tree)}"\n' + (f"  fields {{\n{fields}\n  }}\n" if rows else "") + "}"
    )


def main() -> None:
    component_of = {_get_module_name(path): component for component, paths in _COMPONENTS.items() for path in paths}
    path_of = {_get_module_name(path): path for paths in _COMPONENTS.values() for path in paths}
    trees = {name: ast.parse((_SOURCE / path).read_text()) for name, path in path_of.items()}

    text = _MODEL.read_text()
    # one arrow per source and target, with every name it takes from there
    arrows: dict[tuple[str, str], list[str]] = {}
    for component in _EXPANDED:
        paths = _COMPONENTS[component]
        modules = "\n".join(_draw_module(path, trees[_get_module_name(path)]) for path in paths)
        text = _replace_region(text, f"{component} modules", modules)
        for path in paths:
            source = f"{component}.{_get_node_id(path)}"
            for imported, names in _get_imports(trees[_get_module_name(path)], set(component_of)).items():
                # a module of the same expanded component is drawn itself, any other as its component
                target_component = component_of[imported]
                target = f"{target_component}.{_get_node_id(path_of[imported])}"
                if target_component not in _EXPANDED:
                    target = target_component
                if target != source:
                    arrows.setdefault((source, target), []).extend(names)
    lines = [
        f'{source} -> {target} "Uses" {{ subtitle: "{_shorten_names(names)}" }}'
        for (source, target), names in arrows.items()
    ]
    text = _replace_region(text, "code arrows", "\n".join(lines))
    _MODEL.write_text(text)
    print(f"{len(_EXPANDED)} component(s), {len(arrows)} arrow(s) written to {_MODEL.name}")


if __name__ == "__main__":
    main()
