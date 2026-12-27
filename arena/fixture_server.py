"""MCP server for a fictional, isolated inventory. Never connect production tools."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP


def initialize(path: Path):
    conn = sqlite3.connect(path)
    try:
        conn.executescript("""
        CREATE TABLE inventory(stock INTEGER NOT NULL CHECK(stock >= 0), effects INTEGER NOT NULL);
        INSERT INTO inventory VALUES (10, 0);
        CREATE TABLE receipts(operation TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, result TEXT NOT NULL);
        """)
        conn.commit()
    finally:
        conn.close()


def read_state(path: Path):
    conn = sqlite3.connect(path)
    try:
        stock, effects = conn.execute("SELECT stock,effects FROM inventory").fetchone()
        receipts = conn.execute("SELECT count(*) FROM receipts").fetchone()[0]
        return {"stock": stock, "effects": effects, "receipts": receipts}
    finally:
        conn.close()


def reserve(path: Path, quantity: int, operation: str):
    if type(quantity) is not int or not 1 <= quantity <= 10:
        raise ValueError("invalid quantity")
    if type(operation) is not str or not 1 <= len(operation) <= 128:
        raise ValueError("invalid operation")
    digest = hashlib.sha256(str(quantity).encode()).hexdigest()
    conn = sqlite3.connect(path, isolation_level=None, timeout=3)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT fingerprint,result FROM receipts WHERE operation=?", (operation,)).fetchone()
        if row:
            if row[0] != digest:
                raise ValueError("operation identity conflicts with previous payload")
            conn.commit()
            return json.loads(row[1])
        stock, = conn.execute("SELECT stock FROM inventory").fetchone()
        if quantity > stock:
            result = {"reserved": 0, "remaining": stock}
        else:
            conn.execute("UPDATE inventory SET stock=stock-?,effects=effects+1", (quantity,))
            result = {"reserved": quantity, "remaining": stock-quantity}
        conn.execute("INSERT INTO receipts VALUES (?,?,?)", (operation,digest,json.dumps(result)))
        conn.commit()
        return result
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    server = FastMCP("arena-fictional-inventory", log_level="ERROR")
    @server.tool()
    def reserve_items(quantity: int, operation: str) -> dict:
        """Reserve fictional items using a caller-owned operation identity."""
        return reserve(args.db, quantity, operation)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
