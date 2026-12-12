"""
GabayAral Database Inspector

Read-only PostgreSQL database inspection.
Does not create, modify, or delete tables.
"""

import os
import sys
from pathlib import Path

# Add the backend directory to Python's module search path.
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Configure Django.
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

import django

django.setup()

from django.db import connection


def inspect_database():
    print("\n=== GABAYARAL DATABASE INSPECTION ===")

    connection.ensure_connection()

    print("Database:", connection.settings_dict["NAME"])

    tables = connection.introspection.table_names()

    print("Total tables:", len(tables))

    if not tables:
        print("Database is currently empty.")
        return

    with connection.cursor() as cursor:
        for table in tables:
            print(f"\nTABLE: {table}")

            columns = connection.introspection.get_table_description(
                cursor,
                table
            )

            for column in columns:
                print(
                    f"  {column.name}: {column.type_code}"
                )


if __name__ == "__main__":
    inspect_database()