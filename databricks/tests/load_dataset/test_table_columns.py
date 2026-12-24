from typing import cast

from pyspark.sql import SparkSession

from load_dataset.ingest._shared import table_columns


def test_read_columns_quotes_each_part_so_a_name_reaches_no_other_table():
    asked = []

    class Catalog:
        def tableExists(self, name):
            asked.append(name)
            return False

    class Spark:
        catalog = Catalog()

    assert table_columns.read_columns(cast(SparkSession, Spark()), "webapps_dev", "a`b", "c.d") is None
    assert asked == ["`webapps_dev`.`a``b`.`c.d`"]
