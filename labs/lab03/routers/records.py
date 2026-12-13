"""Маршрути для записів (знахідок контейнерного аудиту)."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Body,
    HTTPException,
    Path,
    Query,
    Response,
    status,
)

from labs.lab03 import repository
from labs.lab03.config import (
    BULK_MAX_ITEMS,
    BULK_MIN_ITEMS,
    LIST_DEFAULT_LIMIT,
    LIST_MAX_LIMIT,
    VALUE_MAX,
    VALUE_MIN,
)
from labs.lab03.schemas import (
    ErrorResponse,
    RecordCreate,
    RecordRead,
    RecordReplace,
    Status,
)

router = APIRouter(prefix="/records", tags=["Записи"])

RecordId = Annotated[
    int, Path(gt=0, description="Ідентифікатор запису (додатне ціле)")
]
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Не знайдено"}}
CONFLICT = {409: {"model": ErrorResponse, "description": "Дублікат code"}}


def _raise_http(error: repository.RepositoryError) -> None:
    """Перетворити виняток шару даних на HTTP-помилку."""
    if isinstance(error, repository.NotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Список записів із фільтрами",
    description=(
        "Фільтри об'єднуються через AND, результат відсортовано за id. "
        "Пошук q — буквальний підрядок у title з урахуванням регістру."
    ),
)
def list_records(
    category_id: Annotated[
        int | None, Query(gt=0, description="Лише записи категорії")
    ] = None,
    status_filter: Annotated[
        Status | None,
        Query(alias="status", description="Лише записи з цим статусом"),
    ] = None,
    min_value: Annotated[
        float | None,
        Query(
            ge=VALUE_MIN,
            le=VALUE_MAX,
            allow_inf_nan=False,
            description="value >= min_value (0–10)",
        ),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=120, description="Підрядок у title"),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=LIST_MAX_LIMIT, description="Кількість записів")
    ] = LIST_DEFAULT_LIMIT,
    offset: Annotated[
        int, Query(ge=0, description="Кількість пропущених записів")
    ] = 0,
) -> list[dict]:
    """Список записів."""
    return repository.list_records(
        category_id, status_filter, min_value, q, limit, offset
    )


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
    summary="Пакетне створення записів (атомарно)",
    description=(
        "Усі записи пакета зберігаються в одній транзакції. Якщо хоча б "
        "один має дублікат code або неіснуючу категорію, не зберігається "
        "жоден."
    ),
    responses={**NOT_FOUND, **CONFLICT},
)
def create_records_bulk(
    items: Annotated[
        list[RecordCreate],
        Body(min_length=BULK_MIN_ITEMS, max_length=BULK_MAX_ITEMS),
    ],
) -> list[dict]:
    """Пакетне створення записів."""
    try:
        return repository.create_records_bulk(
            item.model_dump() for item in items
        )
    except repository.RepositoryError as error:
        _raise_http(error)


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    summary="Отримати запис",
    responses=NOT_FOUND,
)
def get_record(record_id: RecordId) -> dict:
    """Один запис за id."""
    record = repository.get_record(record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Запис не знайдено")
    return record


@router.post(
    "",
    response_model=RecordRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити запис",
    responses={**NOT_FOUND, **CONFLICT},
)
def create_record(record: RecordCreate) -> dict:
    """Створити знахідку."""
    try:
        return repository.create_record(record.model_dump())
    except repository.RepositoryError as error:
        _raise_http(error)


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Повністю замінити запис",
    description="Потрібні всі п'ять змінюваних полів; id не змінюється.",
    responses={**NOT_FOUND, **CONFLICT},
)
def replace_record(record_id: RecordId, record: RecordReplace) -> dict:
    """Замінити змінювані поля запису."""
    try:
        return repository.replace_record(record_id, record.model_dump())
    except repository.RepositoryError as error:
        _raise_http(error)


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити запис",
    responses=NOT_FOUND,
)
def delete_record(record_id: RecordId) -> Response:
    """Видалити запис."""
    try:
        repository.delete_record(record_id)
    except repository.RepositoryError as error:
        _raise_http(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
