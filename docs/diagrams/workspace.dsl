workspace "Data Warehouse" "The growing rooms' measurements, from the grower to the reports." {

    !identifiers hierarchical

    # inspect's rules that do not fit: this is one model of two systems, and its docs and decisions are in docs/
    properties {
        "structurizr.inspection.workspace.scope" "ignore"
        "structurizr.inspection.model.softwaresystem.documentation" "ignore"
        "structurizr.inspection.model.softwaresystem.decisions" "ignore"
    }

    model {
        grower = person "Grower" "Enters the day's readings."
        engineer = person "Engineer" "Loads files, and looks after the loads."
        manager = person "Manager" "Reads the reports."

        sensors = softwareSystem "Sensors" "Measuring devices that stream live values; today, a Bluelab OnePen." "External"
        excel = softwareSystem "Excel" "Workbooks built on gold." "External"
        powerBi = softwareSystem "Power BI" "Reports built on gold, in Power BI Desktop." "External"

        webApps = softwareSystem "Web apps" "The forms the readings are entered and checked in." {
            server = container "Web apps server" "Hosts every web app: a Databricks App per environment, and a local server in dev." "Python, NiceGUI"
            database = container "Web apps' database" "Each web app's drafts." "Lakebase Postgres" "Store"
        }

        warehouse = softwareSystem "Data Warehouse" "Takes each delivery, refuses one that fails its data tests, and keeps the rest as reports read it." {
            loadDataset = container "load_dataset" "Loads one delivery of one dataset: ingest, audit, publish, record_outcome." "Lakeflow Job: Python, dbt, SQL"
            setupWarehouse = container "setup_warehouse" "Makes every table and view, and the web apps' checks and grants." "Lakeflow Job: Python, dbt, SQL"
            resetDatabase = container "reset_database" "Empties the warehouse and the web apps' tables, in dev only." "Lakeflow Job: Python, SQL"

            landing = container "Landing" "The files to load, one volume per dataset." "Unity Catalog volumes" "Store"
            bronze = container "Bronze" "Every delivery as it arrived, append only, and staging's views." "Unity Catalog schema" "Store"
            silver = container "Silver" "The rows that passed their data tests, and the reference data." "Unity Catalog schema" "Store"
            gold = container "Gold" "The data model, for the readers." "Unity Catalog schema" "Store"
            control = container "Control" "The loads' states, and the web apps' compiled checks of a draft." "Unity Catalog schema and volume" "Store"
        }

        # between systems, for the landscape: each sums up the containers' own, below
        webApps -> warehouse "Checks and submits drafts in" "Databricks APIs"
        warehouse -> webApps "Reads submitted drafts from" "Unity Catalog"
        engineer -> warehouse "Loads files into" "Databricks UI or CLI"

        # entering data
        grower -> webApps.server "Enters readings in" "HTTPS"
        sensors -> webApps.server "Sends live values to" "Bluetooth LE, through the browser"
        webApps.server -> webApps.database "Reads and saves drafts in" "Postgres protocol"
        webApps.server -> warehouse.silver "Reads rooms from, and compares drafts with" "SQL"
        webApps.server -> warehouse.control "Reads the checks of a draft from" "Files API"
        webApps.server -> warehouse.loadDataset "Starts a draft's load with" "Jobs API"
        engineer -> warehouse.landing "Puts files in" "Databricks UI or CLI"
        engineer -> warehouse.loadDataset "Starts a file's load with" "Databricks UI or CLI"

        # a load
        warehouse.loadDataset -> webApps.database "Reads submitted drafts from" "Unity Catalog"
        warehouse.loadDataset -> warehouse.landing "Reads files from" "Spark"
        warehouse.loadDataset -> warehouse.bronze "Copies the delivery to, and tests it in" "Spark, dbt"
        warehouse.loadDataset -> warehouse.silver "Publishes accepted rows to" "dbt"
        warehouse.loadDataset -> warehouse.gold "Rebuilds" "dbt"
        warehouse.loadDataset -> warehouse.control "Records the load's states in" "Spark, SQL"

        # setup
        warehouse.setupWarehouse -> warehouse.loadDataset "Refuses to run during a run of" "Jobs API"
        warehouse.setupWarehouse -> webApps.database "Makes the drafts' tables in" "Postgres protocol"
        warehouse.setupWarehouse -> warehouse.bronze "Makes the tables and views of" "SQL, dbt"
        warehouse.setupWarehouse -> warehouse.silver "Makes the tables and views of" "dbt"
        warehouse.setupWarehouse -> warehouse.gold "Makes the tables of" "dbt"
        warehouse.setupWarehouse -> warehouse.control "Makes the tables of, and compiles the checks into" "SQL, dbt"
        warehouse.resetDatabase -> warehouse.loadDataset "Refuses to run during a run of" "Jobs API"
        warehouse.resetDatabase -> warehouse.setupWarehouse "Runs, as its last task" "Run Job task"
        warehouse.resetDatabase -> webApps.database "Empties the drafts' tables in" "Postgres protocol"
        warehouse.resetDatabase -> warehouse.landing "Deletes the files of" "Python"
        warehouse.resetDatabase -> warehouse.bronze "Drops the tables and views of" "SQL"
        warehouse.resetDatabase -> warehouse.silver "Drops the tables and views of" "SQL"
        warehouse.resetDatabase -> warehouse.gold "Drops the tables of" "SQL"
        warehouse.resetDatabase -> warehouse.control "Drops the tables and views of" "SQL"

        # reading
        excel -> warehouse.gold "Reads" "ODBC"
        powerBi -> warehouse.gold "Reads" "Databricks connector"
        manager -> excel "Reads reports in" "Desktop app"
        manager -> powerBi "Reads reports in" "Desktop app"
    }

    views {
        systemLandscape "Landscape" "Every person and system." {
            include *
        }

        container webApps "WebApps" "The web apps, and what they use of the warehouse." {
            include grower sensors webApps.server webApps.database
            include warehouse.loadDataset warehouse.silver warehouse.control
            exclude "warehouse.loadDataset -> warehouse.silver"
            exclude "warehouse.loadDataset -> warehouse.control"
        }

        container warehouse "Loads" "How a delivery reaches the reports." {
            title "Data Warehouse: a load"
            include engineer webApps.server webApps.database
            include warehouse.loadDataset
            include warehouse.landing warehouse.bronze warehouse.silver warehouse.gold warehouse.control
            include excel powerBi
            # in the web apps' view
            exclude "webApps.server -> warehouse.silver"
            exclude "webApps.server -> warehouse.control"
        }

        container warehouse "Setup" "The jobs that make the warehouse and empty it." {
            title "Data Warehouse: setup and reset"
            include warehouse.setupWarehouse warehouse.resetDatabase warehouse.loadDataset
            include warehouse.landing warehouse.bronze warehouse.silver warehouse.gold warehouse.control
            include webApps.database
            exclude "warehouse.loadDataset -> *"
        }

        styles {
            element "Element" {
                color #ffffff
                background #1168bd
            }
            element "Person" {
                shape Person
                background #08427b
            }
            element "Container" {
                background #2e7ebf
            }
            element "Store" {
                shape Cylinder
            }
            element "External" {
                background #6b6b6b
            }
        }
    }
}
