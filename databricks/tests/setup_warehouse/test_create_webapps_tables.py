from unittest.mock import MagicMock

from setup_warehouse.create_webapps_tables.create_webapps_tables import create_webapps_tables


def test_the_rights_go_to_the_web_apps_principal_its_name_quoted():
    connection = MagicMock()
    create_webapps_tables(connection, 'a"principal')
    (statements,) = connection.execute.call_args.args
    text = statements.as_string(None)
    assert 'grant usage on schema webapps to "a""principal";' in text
    assert "{webapps_principal}" not in text
