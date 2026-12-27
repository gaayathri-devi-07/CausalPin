
from dataclasses import dataclass

import sqlglot
from sqlglot import exp


@dataclass
class SQLValidationResult:
    allowed: bool
    reason: str
    normalized_sql: str | None = None


# Functions explicitly approved for investigation queries.
ALLOWED_FUNCTIONS = {
    "COUNT",
    "SUM",
    "AVG",
    "MIN",
    "MAX",
    "LOWER",
    "UPPER",
    "LENGTH",
    "COALESCE",
    "NULLIF",
    "GREATEST",
    "LEAST",
    "ABS",
    "ROUND",
    "DATE_TRUNC",
    "EXTRACT",
}


# SQL operations that must never be allowed.
BLOCKED_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Merge,
    exp.TruncateTable,
    exp.Command,
)


def validate_sql(query: str) -> SQLValidationResult:
    """
    Validate an investigation SQL query before execution.

    Only read-only SELECT queries are accepted.
    """

    if not query or not query.strip():
        return SQLValidationResult(
            allowed=False,
            reason="SQL query cannot be empty.",
        )

    try:
        statements = sqlglot.parse(query, read="postgres")

    except sqlglot.errors.ParseError:
        return SQLValidationResult(
            allowed=False,
            reason="Invalid SQL syntax.",
        )

    # Reject multiple statements.
    if len(statements) != 1 or statements[0] is None:
        return SQLValidationResult(
            allowed=False,
            reason="Only one SQL statement is allowed.",
        )

    statement = statements[0]

    # Allow SELECT queries only.
    if not isinstance(statement, exp.Select):
        return SQLValidationResult(
            allowed=False,
            reason="Only SELECT queries are allowed.",
        )

    # Reject dangerous expressions anywhere in the query tree.
    for expression in BLOCKED_EXPRESSIONS:
        if statement.find(expression):
            return SQLValidationResult(
                allowed=False,
                reason=f"Blocked SQL operation: {expression.__name__}.",
            )

    # Reject unapproved SQL functions.
    for function in statement.find_all(exp.Func):

        # SQL type casting is allowed.
        if isinstance(function, (exp.Cast, exp.And, exp.Or, exp.Not)):
            continue

        function_name = function.sql_name().upper()

        if function_name not in ALLOWED_FUNCTIONS:
            return SQLValidationResult(
                allowed=False,
                reason=f"SQL function not allowed: {function_name}.",
            )

    # Reject SELECT INTO.
    if statement.args.get("into") is not None:
        return SQLValidationResult(
            allowed=False,
            reason="SELECT INTO is not allowed.",
        )

    # Reject row-locking clauses.
    if statement.args.get("locks"):
        return SQLValidationResult(
            allowed=False,
            reason="Row-locking clauses are not allowed.",
        )

    return SQLValidationResult(
        allowed=True,
        reason="Read-only SELECT query accepted.",
        normalized_sql=statement.sql(dialect="postgres"),
    )
