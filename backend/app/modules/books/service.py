from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.money import quantize_2dp
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.books.models import Book, BookPackage, BookPackageItem
from app.modules.books.schemas import (
    BookCreate,
    BookPackageCreate,
    BookPackageRead,
    BookPackageUpdate,
    BookRead,
    BookUpdate,
    ClassBookOptionsResponse,
    CopyPackagesRequest,
    CopyPackagesResult,
    PackageItemBookRead,
)


def list_books(
    class_id: int | None = None,
    active_only: bool = False,
    session: Session | None = None,
) -> list[Book]:
    with unit_of_work(session) as db:
        stmt = select(Book).order_by(Book.class_id, Book.book_name)
        if class_id is not None:
            stmt = stmt.where(Book.class_id == class_id)
        if active_only:
            stmt = stmt.where(Book.is_active.is_(True))
        return list(db.scalars(stmt).all())


def create_book(
    payload: BookCreate,
    ctx: ActionContext,
    session: Session | None = None,
) -> Book:
    with unit_of_work(session) as db:
        if db.get(SchoolClass, payload.class_id) is None:
            raise NotFoundError(f"Class {payload.class_id} not found.")
        book = Book(
            class_id=payload.class_id,
            book_name=payload.book_name.strip(),
            individual_price=quantize_2dp(payload.individual_price),
            is_active=payload.is_active,
        )
        db.add(book)
        db.flush()
        write_audit_log(
            db,
            ctx,
            action="book.create",
            entity_type="books",
            entity_id=book.id,
            details={"class_id": book.class_id, "price": str(book.individual_price)},
        )
        return book


def update_book(
    book_id: int,
    payload: BookUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> Book:
    with unit_of_work(session) as db:
        book = db.get(Book, book_id)
        if book is None:
            raise NotFoundError(f"Book {book_id} not found.")
        if payload.book_name is not None:
            book.book_name = payload.book_name.strip()
        if payload.individual_price is not None:
            book.individual_price = quantize_2dp(payload.individual_price)
        if payload.is_active is not None:
            book.is_active = payload.is_active
        write_audit_log(
            db,
            ctx,
            action="book.update",
            entity_type="books",
            entity_id=book.id,
            details={"price": str(book.individual_price), "is_active": book.is_active},
        )
        db.flush()
        return book


def _to_package_read(
    pkg: BookPackage,
    class_name: str,
    year_name: str,
) -> BookPackageRead:
    items = [
        PackageItemBookRead(
            book_id=item.book.id,
            book_name=item.book.book_name,
            individual_price=quantize_2dp(item.book.individual_price),
            is_active=item.book.is_active,
        )
        for item in sorted(pkg.items, key=lambda i: i.book.book_name)
    ]
    return BookPackageRead(
        id=pkg.id,
        class_id=pkg.class_id,
        class_name=class_name,
        academic_year_id=pkg.academic_year_id,
        year_name=year_name,
        package_name=pkg.package_name,
        package_price=quantize_2dp(pkg.package_price),
        is_active=pkg.is_active,
        created_at=pkg.created_at,
        items=items,
    )


def list_packages(
    class_id: int | None = None,
    academic_year_id: int | None = None,
    active_only: bool = False,
    session: Session | None = None,
) -> list[BookPackageRead]:
    with unit_of_work(session) as db:
        stmt = (
            select(BookPackage, SchoolClass.class_name, AcademicYear.year_name)
            .join(SchoolClass, SchoolClass.id == BookPackage.class_id)
            .join(AcademicYear, AcademicYear.id == BookPackage.academic_year_id)
            .options(selectinload(BookPackage.items).selectinload(BookPackageItem.book))
            .order_by(
                AcademicYear.start_date.desc(), SchoolClass.sort_order, BookPackage.package_name
            )
        )
        if class_id is not None:
            stmt = stmt.where(BookPackage.class_id == class_id)
        if academic_year_id is not None:
            stmt = stmt.where(BookPackage.academic_year_id == academic_year_id)
        if active_only:
            stmt = stmt.where(BookPackage.is_active.is_(True))
        rows = db.execute(stmt).all()
        return [_to_package_read(pkg, cname, yname) for pkg, cname, yname in rows]


def _set_package_items_in_tx(db: Session, pkg: BookPackage, book_ids: list[int]) -> None:
    deduped = list(dict.fromkeys(book_ids))
    if deduped:
        books = list(db.scalars(select(Book).where(Book.id.in_(deduped))).all())
        books_by_id = {b.id: b for b in books}
        for bid in deduped:
            book = books_by_id.get(bid)
            if book is None:
                raise NotFoundError(f"Book {bid} not found.")
            if book.class_id != pkg.class_id:
                raise DomainError(
                    code="BOOK_WRONG_CLASS",
                    message=f"Book '{book.book_name}' belongs to another class.",
                    details={
                        "book_id": bid,
                        "book_class_id": book.class_id,
                        "package_class_id": pkg.class_id,
                    },
                )
    db.execute(delete(BookPackageItem).where(BookPackageItem.package_id == pkg.id))
    db.flush()
    for bid in deduped:
        db.add(
            BookPackageItem(
                package_id=pkg.id,
                book_id=bid,
                class_id=pkg.class_id,
            )
        )
    db.flush()


def get_package_read(pkg_id: int, db: Session) -> BookPackageRead:
    row = db.execute(
        select(BookPackage, SchoolClass.class_name, AcademicYear.year_name)
        .join(SchoolClass, SchoolClass.id == BookPackage.class_id)
        .join(AcademicYear, AcademicYear.id == BookPackage.academic_year_id)
        .options(selectinload(BookPackage.items).selectinload(BookPackageItem.book))
        .where(BookPackage.id == pkg_id)
    ).first()
    if row is None:
        raise NotFoundError(f"Book package {pkg_id} not found.")
    pkg, cname, yname = row
    db.refresh(pkg, attribute_names=["items"])
    return _to_package_read(pkg, cname, yname)


def create_package(
    payload: BookPackageCreate,
    ctx: ActionContext,
    session: Session | None = None,
) -> BookPackageRead:
    with unit_of_work(session) as db:
        if db.get(SchoolClass, payload.class_id) is None:
            raise NotFoundError(f"Class {payload.class_id} not found.")
        if db.get(AcademicYear, payload.academic_year_id) is None:
            raise NotFoundError(f"Academic year {payload.academic_year_id} not found.")
        pkg = BookPackage(
            class_id=payload.class_id,
            academic_year_id=payload.academic_year_id,
            package_name=payload.package_name.strip(),
            package_price=quantize_2dp(payload.package_price),
            is_active=payload.is_active,
        )
        db.add(pkg)
        db.flush()
        if payload.book_ids:
            _set_package_items_in_tx(db, pkg, payload.book_ids)
        write_audit_log(
            db,
            ctx,
            action="book_package.create",
            entity_type="book_packages",
            entity_id=pkg.id,
        )
        db.expire(pkg, ["items"])
        return get_package_read(pkg.id, db)


def update_package(
    pkg_id: int,
    payload: BookPackageUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> BookPackageRead:
    with unit_of_work(session) as db:
        pkg = db.get(BookPackage, pkg_id)
        if pkg is None:
            raise NotFoundError(f"Book package {pkg_id} not found.")
        if payload.package_name is not None:
            pkg.package_name = payload.package_name.strip()
        if payload.package_price is not None:
            pkg.package_price = quantize_2dp(payload.package_price)
        if payload.is_active is not None:
            pkg.is_active = payload.is_active
        write_audit_log(
            db,
            ctx,
            action="book_package.update",
            entity_type="book_packages",
            entity_id=pkg.id,
        )
        db.flush()
        db.expire(pkg, ["items"])
        return get_package_read(pkg.id, db)


def replace_package_items(
    pkg_id: int,
    book_ids: list[int],
    ctx: ActionContext,
    session: Session | None = None,
) -> BookPackageRead:
    with unit_of_work(session) as db:
        pkg = db.get(BookPackage, pkg_id)
        if pkg is None:
            raise NotFoundError(f"Book package {pkg_id} not found.")
        _set_package_items_in_tx(db, pkg, book_ids)
        write_audit_log(
            db,
            ctx,
            action="book_package.items.update",
            entity_type="book_packages",
            entity_id=pkg.id,
            details={"book_count": len(dict.fromkeys(book_ids))},
        )
        db.expire(pkg, ["items"])
        return get_package_read(pkg.id, db)


def copy_packages(
    payload: CopyPackagesRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> CopyPackagesResult:
    with unit_of_work(session) as db:
        if payload.from_year_id == payload.to_year_id:
            raise ConflictError(
                code="CONFLICT",
                message="Source and target academic years must be different.",
            )
        if db.get(AcademicYear, payload.from_year_id) is None:
            raise NotFoundError(f"Academic year {payload.from_year_id} not found.")
        if db.get(AcademicYear, payload.to_year_id) is None:
            raise NotFoundError(f"Academic year {payload.to_year_id} not found.")

        src_packages = list(
            db.scalars(
                select(BookPackage)
                .options(selectinload(BookPackage.items))
                .where(BookPackage.academic_year_id == payload.from_year_id)
            ).all()
        )
        existing_keys = set(
            db.execute(
                select(BookPackage.class_id, BookPackage.package_name).where(
                    BookPackage.academic_year_id == payload.to_year_id
                )
            ).all()
        )

        copied = 0
        skipped = 0
        adj = quantize_2dp(payload.price_adjustment)

        for src in src_packages:
            if (src.class_id, src.package_name) in existing_keys:
                skipped += 1
                continue
            new_price = quantize_2dp(max(Decimal("0.00"), src.package_price + adj))
            new_pkg = BookPackage(
                class_id=src.class_id,
                academic_year_id=payload.to_year_id,
                package_name=src.package_name,
                package_price=new_price,
                is_active=src.is_active,
            )
            db.add(new_pkg)
            db.flush()
            for item in src.items:
                db.add(
                    BookPackageItem(
                        package_id=new_pkg.id,
                        book_id=item.book_id,
                        class_id=src.class_id,
                    )
                )
            copied += 1

        write_audit_log(
            db,
            ctx,
            action="book_package.copy",
            entity_type="book_packages",
            details={
                "from_year_id": payload.from_year_id,
                "to_year_id": payload.to_year_id,
                "copied": copied,
                "skipped": skipped,
            },
        )
        db.flush()
        return CopyPackagesResult(copied=copied, skipped=skipped)


def get_class_book_options(
    class_id: int,
    academic_year_id: int,
    session: Session | None = None,
) -> ClassBookOptionsResponse:
    with unit_of_work(session) as db:
        if db.get(SchoolClass, class_id) is None:
            raise NotFoundError(f"Class {class_id} not found.")
        if db.get(AcademicYear, academic_year_id) is None:
            raise NotFoundError(f"Academic year {academic_year_id} not found.")
        packages = list_packages(
            class_id=class_id,
            academic_year_id=academic_year_id,
            active_only=True,
            session=db,
        )
        books = list_books(class_id=class_id, active_only=True, session=db)
        return ClassBookOptionsResponse(
            class_id=class_id,
            academic_year_id=academic_year_id,
            packages=packages,
            books=[BookRead.model_validate(b) for b in books],
        )
