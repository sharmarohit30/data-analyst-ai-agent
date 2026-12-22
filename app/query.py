import math
import threading
from typing import Any, Dict, List

import duckdb
import sqlglot
from fastapi import HTTPException
from sqlglot import exp

from app.datasets import get_database_path
from app.settings import MAX_QUERY_SECONDS


MAX_RESULT_ROWS = 200
MAX_SQL_LENGTH = 12_000
ALLOWED_FUNCTIONS = {
    "ABS", "AVG", "CAST", "CEIL", "CEILING", "COALESCE", "COUNT", "DATE_DIFF",
    "DATE_PART", "DATE_TRUNC", "DAY", "EXTRACT", "FLOOR", "GREATEST", "LCASE",
    "LEAST", "LENGTH", "LOWER", "MAX", "MEDIAN", "MIN", "MONTH", "NULLIF",
    "ROUND", "RTRIM", "STRFTIME", "SUBSTR", "SUBSTRING", "SUM", "TIMESTAMP_TRUNC", "TRIM", "TRY_CAST",
    "UCASE", "UPPER", "YEAR",
}


def _quote_json_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except (ValueError, TypeError):
            pass
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def validate_readonly_sql(sql: str) -> str:
    sql = (sql or "").strip()
    if not sql:
        raise ValueError("The analysis query was empty.")
    if len(sql) > MAX_SQL_LENGTH:
        raise ValueError("The query is too long.")

    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except Exception as error:
        raise ValueError("SQL could not be parsed: {}".format(str(error)[:180]))
    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Only one SQL statement is allowed.")

    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise ValueError("Only read-only SELECT queries are allowed.")

    cte_names = set()
    for cte in tree.find_all(exp.CTE):
        alias = cte.alias_or_name
        if alias:
            cte_names.add(alias.casefold())

    table_references = list(tree.find_all(exp.Table))
    if not table_references:
        raise ValueError("The query must read from the uploaded data table.")
    for table in table_references:
        name = (table.name or "").casefold()
        if table.db or table.catalog or name not in (set(["data"]) | cte_names):
            raise ValueError("Queries may only read the uploaded data table and their own CTEs.")
        if not isinstance(table.this, exp.Identifier):
            raise ValueError("Table functions are not allowed in queries.")

    for function in tree.find_all(exp.Func):
        name = function.sql_name().upper()
        if name == "ANONYMOUS":
            name = getattr(function, "name", "").upper()
        if name not in ALLOWED_FUNCTIONS:
            raise ValueError("The query uses a function that is not enabled: {}".format(name or "unknown"))

    return tree.sql(dialect="duckdb")


def _result_columns(names: List[str]) -> List[str]:
    """Keep repeated SQL aliases from overwriting values in JSON rows."""
    reserved = set(names)
    seen = set()
    next_suffix: Dict[str, int] = {}
    columns = []
    for name in names:
        label = name
        if name in seen:
            suffix = next_suffix.get(name, 2)
            while f"{name}_{suffix}" in reserved:
                suffix += 1
            label = f"{name}_{suffix}"
            next_suffix[name] = suffix + 1
        columns.append(label)
        seen.add(name)
    return columns


def run_query(dataset_id: str, sql: str) -> Dict[str, Any]:
    safe_sql = validate_readonly_sql(sql)
    database_path = get_database_path(dataset_id)
    connection = duckdb.connect(str(database_path), read_only=True)
    timer = None
    try:
        connection.execute("SET enable_external_access = false")
        connection.execute("SET threads = 2")
        connection.execute("SET memory_limit = '512MB'")
        timer = threading.Timer(MAX_QUERY_SECONDS, connection.interrupt)
        timer.daemon = True
        timer.start()
        cursor = connection.execute(safe_sql)
        columns = _result_columns([description[0] for description in (cursor.description or [])])
        values = cursor.fetchmany(MAX_RESULT_ROWS + 1)
        truncated = len(values) > MAX_RESULT_ROWS
        values = values[:MAX_RESULT_ROWS]
        rows: List[Dict[str, Any]] = []
        for value_row in values:
            rows.append({column: _quote_json_value(value) for column, value in zip(columns, value_row)})
        return {
            "sql": safe_sql,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
        }
    except Exception as error:
        message = str(error)
        if "interrupt" in message.lower():
            raise HTTPException(status_code=408, detail="The analysis query exceeded its time limit.")
        raise HTTPException(status_code=400, detail="Query failed: {}".format(message[:260]))
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()
