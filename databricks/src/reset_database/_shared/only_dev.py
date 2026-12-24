def refuse_unless_dev(name: str, value: str, dev_value: str) -> None:
    if value != dev_value:
        raise ValueError(f"{name} {value}: only dev is reset")
