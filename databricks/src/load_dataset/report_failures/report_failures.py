# Databricks notebook source
# the report_failures task of the job load_dataset (databricks/resources/load_dataset.job.yml): the notebook it runs
# - a notebook, as no other task type hands a value back: its exit value, read through jobs/runs/get-output
# - only the way in and out: the parameters read, the report handed back as json. the work is failures_report's
# - the modules next to it are imported by name: a notebook's own folder is on python's path
# - by hand from the dev container, without the notebook: failures_report.make_report, with a databricks connect session
import json

from databricks.connect import DatabricksSession
from databricks.sdk.runtime import dbutils

from failures_report import make_report

# in a job, the session it already has
spark = DatabricksSession.builder.getOrCreate()
report = make_report(spark, dbutils.widgets.get("schema_prefix"), dbutils.widgets.get("load_id"))
dbutils.notebook.exit(json.dumps(report))
