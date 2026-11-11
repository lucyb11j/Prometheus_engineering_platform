from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Sobre estándar definido en 12_API_Design_Specification.md."""

    success: bool = True
    data: T | None = None
    message: str = "Operation successful"

