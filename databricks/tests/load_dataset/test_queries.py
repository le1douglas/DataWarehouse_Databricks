from typing import cast

from pyspark.sql import SparkSession

import queries


def test_read_columns_quotes_each_part_so_a_name_reaches_no_other_table():
    asked = []

    class Catalog:
        def tableExists(self, name):
            asked.append(name)
            return False

    class Spark:
        catalog = Catalog()

    assert queries.read_columns(cast(SparkSession, Spark()), "webapps_dev", "a`b", "c.d") is None
    assert asked == ["`webapps_dev`.`a``b`.`c.d`"]


def test_quote_writes_a_backtick_in_a_name_twice():
    assert queries.quote("a`b") == "`a``b`"
    assert queries.quote_all(["ph", "a`b"]) == "`ph`, `a``b`"
