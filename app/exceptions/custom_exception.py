from app.exceptions.exception import AppException
from app.models import Employee
from app.core.logging_config import logger
from app.schemas import organisation_schema


class OraganisationNotFound(AppException):
    def __init__(self,organisation_code : str | None):
        message =( f"Oraganisation Not Found with {organisation_code}"
                   if  organisation_code
                   else "Oraganisation Not Found"
                   )

        super().__init__(
            message= message,
            status_code= 404,
            error_code= "ORGANISATION_NOT_FOUND"
        )


class OrganisationAlreadyExists(AppException):
    def __init__(self,organisation_code : str | None):
        messsage =( f"Organisation Already Exists with {organisation_code}"
                    if organisation_code
                    else "Organisation Already Exists"
                    )
        super().__init__(
            message= messsage,
            status_code= 409,
            error_code= "ORGANISATION_ALREADY_EXIST"
        )


class BranchNotFound(AppException):
    def __init__(self, branch_identifier: str | None = None):
        message = (
            f"Branch not found with {branch_identifier}"
            if branch_identifier
            else "Branch not found"
        )
        super().__init__(
            message=message,
            status_code=404,
            error_code="BRANCH_NOT_FOUND",
        )


class BranchAlreadyExists(AppException):
    def __init__(self, branch_name: str | None = None):
        message = (
            f"Branch already exists with name '{branch_name}'"
            if branch_name
            else "Branch already exists"
        )
        super().__init__(
            message=message,
            status_code=409,
            error_code="BRANCH_ALREADY_EXISTS",
        )

class UserNotFound(AppException):
    def __init__(self, user_identi : str | None = None):
        message = (
            f"User with email_service '{user_identi}' not found"
            if user_identi
            else "User not found"
        )

        super().__init__(
            message=message,
            status_code=404,
            error_code="USER_NOT_FOUND"
        )
class EmailAlreadyExists(AppException):
    def __init__(self):
        super().__init__(
            message= "User with this Email Already Exist",
            status_code=409,
            error_code="EMAIL_ALREADY_EXISTS"
        )



# Employee Related Exception

class EmployeeNotFound(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Not Found with employeeCode",
            status_code=404,
            error_code="EMPLOYEE_NOT_FOUND"
        )

class EmployeeAlreadyExists(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Already Exists",
            status_code= 409,
            error_code = "EMPLOYEE_ALREADY_EXISTS"
        )

class EmployeeIsInactive(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Inactivate",
            status_code= 409,
            error_code = "EMPLOYEE_IS_INACTIVE"
        )




#Attendance Related Exception

class AttendanceNotFound(AppException):
    def __init__(self):
        super().__init__(
            message="Attendance record not found",
            status_code=404,
            error_code="ATTENDANCE_NOT_FOUND",
        )

class TodayAttendanceAlreadyTaken(AppException):
    def __init__(self):
        super().__init__(
            message= "Your Attendance Already Taken",
            status_code=409,
            error_code= "ATTENDANCE_ALREDY_TAKEN"
        )
class AttendanceRecordNotFound(AppException):
    def __init__(self):
        super().__init__(
            message= "Attendance Record not Found",
            status_code= 404,
            error_code= "NOT_ATTENDANCE_RECORD_NOT_FOUND"
        )

class AlreadyPunchIN(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Already PunchIn",
            status_code= 409,
            error_code= "ALREADY_PUNCH_IN"
        )
class AlreadyPunchOut(AppException):
    def __init__(self):
        super().__init__(
            message= " Employee Already PunchOut",
            status_code= 409,
            error_code= "ALREADY_PUNCH_OUT"
        )
class NotPunchIn(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Punch IN Not Found",
            status_code= 404,
            error_code= "NOT_PUNCH_IN"
        )


#Location Error

class EmployeeNotInOfficePremises(AppException):
    def __init__(
        self,
        distance_meters: float | None = None,
        allowed_radius: int | float | None = None,
    ):
        if distance_meters is not None and allowed_radius is not None:
            message = (
                f"Not in office premises: {round(distance_meters, 2)}m away from office "
                f"(allowed radius: {allowed_radius}m)"
            )
        elif distance_meters is not None:
            message = f"Not in office premises: {round(distance_meters, 2)}m away from office"
        else:
            message = "Not in Office Premises"

        super().__init__(
            message=message,
            status_code=403,
            error_code="OUT_OF_OFFICE_PREMISES",
        )


class OfficeLocationNotConfigured(AppException):
    def __init__(self):
        super().__init__(
            message="Office location coordinates are not configured for this branch or organisation",
            status_code=400,
            error_code="OFFICE_LOCATION_NOT_CONFIGURED",
        )


class InvalidLocationCoordinates(AppException):
    def __init__(self, detail: str = "Invalid location coordinates provided"):
        super().__init__(
            message=detail,
            status_code=400,
            error_code="INVALID_LOCATION_COORDINATES",
        )



class OtpInValid(AppException):
    def __init__(self):
        super().__init__(
            message= "Invalid OTP or expired",
            status_code= 401,
            error_code= "OTP_INVALID"
        )

class TokenInValid(AppException):
    def __init__(self):
        super().__init__(
            message="Invalid Token",
            status_code=401,
            error_code="TOKEN_INVALID",
        )


class AccessTokenExpired(AppException):
    def __init__(self):
        super().__init__(
            message="Token expired or not found",
            status_code=401,
            error_code="ACCESS_TOKEN_EXPIRED",
        )
class MissingToken(AppException):
    def __init__(self):
        super().__init__(
            message= "Token missing  ",
            status_code= 401,
            error_code= "MISSING_BARRER_TOKEN"
        )
class MissingAuthorizationHeader(AppException):
    def __init__(self):
        super().__init__(
            message= "Missing Authorization header",
            status_code= 401,
            error_code="MISSING_AUTHORIZATION_HEADER"
        )


class PermissionDenied(AppException):
    def __init__(self):
        super().__init__(
            message="Permission denied",
            status_code=403,
            error_code="FORBIDDEN",
        )


class PermissionAlreadyExist(AppException):
    def __init__(self):
        super().__init__(
            message="Permission already exists",
            status_code=409,
            error_code="PERMISSION_ALREADY_EXISTS",
        )


class RoleAlreadyExist(AppException):
    def __init__(self):
        super().__init__(
            message="Role already exists",
            status_code=409,
            error_code="ROLE_ALREADY_EXISTS",
        )


class RoleNotFound(AppException):
    def __init__(self, role_name: str | None = None):
        message = f"Role not found with {role_name}" if role_name else "Role not found"
        super().__init__(
            message=message,
            status_code=404,
            error_code="ROLE_NOT_FOUND",
        )


class PermissionNotFound(AppException):
    def __init__(self, permission_name: str):
        super().__init__(
            message=f"Permission not found with {permission_name}",
            status_code=404,
            error_code="PERMISSION_NOT_FOUND",
        )


class RolePermissionNotFound(AppException):
    def __init__(self):
        super().__init__(
            message="Role permission not found",
            status_code=404,
            error_code="ROLE_PERMISSION_NOT_FOUND",
        )


class FaceDetectionNotFound(AppException):
    def __init__(self):
        super().__init__(
            message= "FaceNotDetect",
            status_code= 404,
            error_code= "FACE_NOT_DETECT"
        )


class FaceNotFound(AppException):
    def __init__(self):
        super().__init__(
            message= "Employee Face not Found",
            status_code= 404,
            error_code= "NOT_FOUND"
        )
class FaceDoseNotMatch(AppException):
    def __init__(self):
        super().__init__(
            message="Face does not match",
            status_code=401,
            error_code="FACE_MISMATCH",
        )


class EmployeeDocumentNotFound(AppException):
    def __init__(self, detail: str = "Employee document not found"):
        super().__init__(
            message=detail,
            status_code=404,
            error_code="EMPLOYEE_DOCUMENT_NOT_FOUND",
        )


class UnsupportedDocumentFormat(AppException):
    def __init__(self, detail: str = "Unsupported document format"):
        super().__init__(
            message=detail,
            status_code=400,
            error_code="UNSUPPORTED_DOCUMENT_FORMAT",
        )


class DocumentSizeExceeded(AppException):
    def __init__(self, detail: str = "Document exceeds allowed size limit"):
        super().__init__(
            message=detail,
            status_code=413,
            error_code="DOCUMENT_SIZE_EXCEEDED",
        )
