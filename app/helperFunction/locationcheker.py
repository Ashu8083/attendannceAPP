import math
from geopy.distance import geodesic


def _validate_coordinates(
    office_latitude: float,
    office_longitude: float,
    employee_latitude: float,
    employee_longitude: float,
) -> None:
    coords = {
        "office_latitude": (office_latitude, -90.0, 90.0),
        "office_longitude": (office_longitude, -180.0, 180.0),
        "employee_latitude": (employee_latitude, -90.0, 90.0),
        "employee_longitude": (employee_longitude, -180.0, 180.0),
    }
    for name, (val, min_val, max_val) in coords.items():
        if (
            isinstance(val, bool)
            or not isinstance(val, (int, float))
            or not math.isfinite(val)
            or not (min_val <= val <= max_val)
        ):
            raise ValueError(f"Invalid coordinate for {name}: {val}")


def get_distance(office_latitude, office_longitude, employee_latitude, employee_longitude):
    _validate_coordinates(
        office_latitude=office_latitude,
        office_longitude=office_longitude,
        employee_latitude=employee_latitude,
        employee_longitude=employee_longitude,
    )
    office = (office_latitude, office_longitude)
    employee = (employee_latitude, employee_longitude)
    return geodesic(office, employee)


def calculate_distance_meters(
    office_latitude: float,
    office_longitude: float,
    employee_latitude: float,
    employee_longitude: float,
) -> float:
    """Return geodesic distance between office and employee in meters, rounded to 2 decimals."""
    distance = get_distance(
        office_latitude=office_latitude,
        office_longitude=office_longitude,
        employee_latitude=employee_latitude,
        employee_longitude=employee_longitude,
    )
    meters = getattr(distance, "meters", distance)
    return round(float(meters), 2)
