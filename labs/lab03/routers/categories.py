"""Маршрути для категорій (напрямів перевірки)."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response, status

from labs.lab03 import repository
from labs.lab03.schemas import CategoryCreate, CategoryRead, ErrorResponse

router = APIRouter(prefix="/categories", tags=["Категорії"])

CategoryId = Annotated[
    int, Path(gt=0, description="Ідентифікатор категорії (додатне ціле)")
]


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Список категорій",
    description="Повертає всі категорії за зростанням id.",
)
def list_categories() -> list[dict]:
    """Список категорій."""
    return repository.list_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити категорію",
    responses={409: {"model": ErrorResponse, "description": "Дублікат назви"}},
)
def create_category(category: CategoryCreate) -> dict:
    """Створити нову категорію."""
    try:
        return repository.create_category(category.name)
    except repository.ConflictError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити порожню категорію",
    responses={
        404: {"model": ErrorResponse, "description": "Категорії не існує"},
        409: {
            "model": ErrorResponse,
            "description": "Категорія містить записи",
        },
    },
)
def delete_category(category_id: CategoryId) -> Response:
    """Видалити категорію без записів."""
    try:
        repository.delete_category(category_id)
    except repository.NotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except repository.ConflictError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
