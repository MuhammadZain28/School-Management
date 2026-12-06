"""Restore a PostgreSQL custom-format backup created by pg_dump -Fc."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse


def find_pg_restore() -> str:
    found = shutil.which("pg_restore")
    if found:
        return found
    for ver in ("17", "16", "15"):
        candidate = Path(f"C:/Program Files/PostgreSQL/{ver}/bin/pg_restore.exe")
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError("pg_restore executable not found on PATH.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore School Management System backup")
    parser.add_argument("dump_file", type=Path, help="Path to .dump file created by pg_dump -Fc")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="Target PostgreSQL DATABASE_URL (default: env DATABASE_URL)",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean (drop) database objects before recreating them",
    )
    args = parser.parse_args()

    if not args.dump_file.exists():
        print(f"Error: dump file not found: {args.dump_file}", file=sys.stderr)
        return 1
    if not args.database_url:
        print("Error: --database-url or DATABASE_URL is required.", file=sys.stderr)
        return 1

    parsed = urlparse(args.database_url.replace("postgresql+psycopg://", "postgresql://"))
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password

    cmd = [
        find_pg_restore(),
        "--no-owner",
        "--no-privileges",
        "-h",
        parsed.hostname or "localhost",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "postgres",
        "-d",
        parsed.path.lstrip("/"),
    ]
    if args.clean:
        cmd.extend(["--clean", "--if-exists"])
    cmd.append(str(args.dump_file))

    result = subprocess.run(cmd, env=env, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
