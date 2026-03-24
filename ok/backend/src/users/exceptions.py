from fastapi import HTTPException, status


class UserNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


class InvitationNotFoundError(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")


class LastOwnerError(HTTPException):
    def __init__(self, action: str = "remove") -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action} the last owner of the organization",
        )


class ClerkAPIError(HTTPException):
    def __init__(self, detail: str = "Clerk API request failed") -> None:
        super().__init__(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)


class DuplicateInvitationError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active invitation already exists for this email",
        )
