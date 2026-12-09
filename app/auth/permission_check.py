from fastapi import Request

from app.exceptions.custom_exception import PermissionDenied, TokenInValid


class PermissionChecker:
    def __init__(self, permission: str, account_scope: str):
        self.permission = permission
        self.account_scope = account_scope

    async def __call__(self, request: Request):
        auth = getattr(request.state, "auth", None)
        if auth is None:
            raise TokenInValid()

        if getattr(auth, "system_role", None) != self.account_scope:
            raise PermissionDenied()

        permissions = getattr(auth, "permissions", set()) or set()
        if "*" not in permissions and self.permission not in permissions:
            raise PermissionDenied()
