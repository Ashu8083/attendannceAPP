from enum import Enum


class EmployeeDocumentType(str, Enum):
    PHOTO = "photo"
    AADHAAR = "aadhaar"
    PAN = "pan"
    RESUME = "resume"
