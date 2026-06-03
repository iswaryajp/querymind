"""Classify a SELECT query into a category for logging + few-shot filtering.

Deterministic — inspects the sqlglot AST, no LLM call.

Categories (priority order, most specific wins):
  SELECT_TEMPORAL  — uses date()/strftime/datetime functions
  SELECT_AGGREGATE — uses SUM/COUNT/AVG/MIN/MAX/GROUP BY
  SELECT_JOIN      — has at least one JOIN
  SELECT_SIMPLE    — none of the above
  UNKNOWN          — could not parse
"""

import sqlglot
from sqlglot import expressions as exp

_TEMPORAL_FUNCS = {"date", "datetime", "strftime", "time", "julianday"}
_AGG_FUNCS = {"sum", "count", "avg", "min", "max", "total"}


def classify_sql(sql: str) -> str:
    try:
        tree = sqlglot.parse_one(sql, dialect="sqlite")
    except Exception:
        return "UNKNOWN"
    if tree is None:
        return "UNKNOWN"

    # Temporal — looks for date/strftime/datetime() function calls
    for fn in tree.find_all(exp.Anonymous):
        if (fn.this or "").lower() in _TEMPORAL_FUNCS:
            return "SELECT_TEMPORAL"
    # sqlglot also surfaces some date funcs as their own classes (e.g. exp.Date)
    for klass in (exp.Date, exp.StrToDate, exp.DateAdd, exp.DateSub,
                  exp.DateDiff, exp.CurrentDate, exp.CurrentTimestamp):
        if list(tree.find_all(klass)):
            return "SELECT_TEMPORAL"

    # Aggregate — explicit GROUP BY OR any of the aggregate functions
    if tree.args.get("group"):
        return "SELECT_AGGREGATE"
    for fn_class in (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max):
        if list(tree.find_all(fn_class)):
            return "SELECT_AGGREGATE"
    # And as a string-name backup
    for fn in tree.find_all(exp.Anonymous):
        if (fn.this or "").lower() in _AGG_FUNCS:
            return "SELECT_AGGREGATE"

    # Join
    if list(tree.find_all(exp.Join)):
        return "SELECT_JOIN"

    return "SELECT_SIMPLE"
