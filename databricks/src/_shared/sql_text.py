from pathlib import Path


def read_query(module_file: str, name: str) -> str:
    # module_file: the caller's __file__, its queries in the folder sql/ next to it
    return (Path(module_file).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


def quote(name: str) -> str:
    return f"`{name.replace('`', '``')}`"


def quote_all(names: list[str]) -> str:
    return ", ".join(quote(name) for name in names)
