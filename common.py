from typing import Any
from pydantic import BaseModel, ConfigDict


class ApiResponse(BaseModel):
    success: bool = True
    data: Any
    message: str = "Request completed successfully"


class Pagination(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse(BaseModel):
    success: bool = True
    data: list[Any]
    pagination: Pagination


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
