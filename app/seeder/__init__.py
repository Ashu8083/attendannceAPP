"""
Seeder package for generating initial system data, permissions, default roles, and model seeders.
"""

from app.seeder.main_seeder import seed_database
from app.seeder.employee_face_seeder import seed_attendance

__all__ = ["seed_database", "seed_attendance", "seed_demo_test_data"]


def __getattr__(name: str):
    if name == "seed_demo_test_data":
        from app.seeder.test_data_seeder import seed_demo_test_data

        return seed_demo_test_data
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
