from dataclasses import dataclass


@dataclass(frozen=True)
class SchemaPrefix:
    """The catalog and the start of its schemas' names, such as dev.dev: str() gives it as the parameter
    :schema_prefix."""

    catalog: str
    schema_start: str

    @classmethod
    def parse(cls, text: str) -> "SchemaPrefix":
        catalog, schema_start = text.split(".")
        return cls(catalog, schema_start)

    def __str__(self) -> str:
        return f"{self.catalog}.{self.schema_start}"
