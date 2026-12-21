import ast
from pathlib import Path


def test_no_direct_database_imports():
    forbidden = {"psycopg", "psycopg2", "asyncpg", "sqlalchemy"}
    member1 = Path(__file__).resolve().parent.parent
    for path in member1.rglob("*.py"):
        if "tests" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = {node.module.split(".")[0]}
            else:
                continue
            assert not (names & forbidden), f"{path}: forbidden database import"
