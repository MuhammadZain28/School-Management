from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.books import service
from app.modules.books.schemas import (
    BookCreate,
    BookPackageCreate,
    BookPackageItemsUpdate,
    BookPackageRead,
    BookPackageUpdate,
    BookRead,
    BookUpdate,
    ClassBookOptionsResponse,
    CopyPackagesRequest,
    CopyPackagesResult,
)

router = APIRouter(tags=["books"])


@router.get("/books", response_model=list[BookRead])
def list_books(
    class_id: int | None = Query(default=None),
    active_only: bool = Query(default=False),
) -> list[BookRead]:
    return [BookRead.model_validate(b) for b in service.list_books(class_id, active_only)]


@router.post("/books", response_model=BookRead, status_code=201)
def create_book(
    payload: BookCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> BookRead:
    return BookRead.model_validate(service.create_book(payload, ctx))


@router.patch("/books/{book_id}", response_model=BookRead)
def update_book(
    book_id: int,
    payload: BookUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> BookRead:
    return BookRead.model_validate(service.update_book(book_id, payload, ctx))


@router.get("/book-packages", response_model=list[BookPackageRead])
def list_packages(
    class_id: int | None = Query(default=None),
    academic_year_id: int | None = Query(default=None),
    active_only: bool = Query(default=False),
) -> list[BookPackageRead]:
    return service.list_packages(class_id, academic_year_id, active_only)


@router.post("/book-packages", response_model=BookPackageRead, status_code=201)
def create_package(
    payload: BookPackageCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> BookPackageRead:
    return service.create_package(payload, ctx)


@router.patch("/book-packages/{pkg_id}", response_model=BookPackageRead)
def update_package(
    pkg_id: int,
    payload: BookPackageUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> BookPackageRead:
    return service.update_package(pkg_id, payload, ctx)


@router.put("/book-packages/{pkg_id}/items", response_model=BookPackageRead)
def replace_package_items(
    pkg_id: int,
    payload: BookPackageItemsUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> BookPackageRead:
    return service.replace_package_items(pkg_id, payload.book_ids, ctx)


@router.post("/book-packages/copy", response_model=CopyPackagesResult)
def copy_packages(
    payload: CopyPackagesRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> CopyPackagesResult:
    return service.copy_packages(payload, ctx)


@router.get("/classes/{class_id}/book-options", response_model=ClassBookOptionsResponse)
def get_class_book_options(
    class_id: int,
    academic_year_id: int = Query(...),
) -> ClassBookOptionsResponse:
    return service.get_class_book_options(class_id, academic_year_id)
