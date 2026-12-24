from _shared import sql_text


def test_quote_writes_a_backtick_in_a_name_twice():
    assert sql_text.quote("a`b") == "`a``b`"
    assert sql_text.quote_all(["ph", "a`b"]) == "`ph`, `a``b`"
