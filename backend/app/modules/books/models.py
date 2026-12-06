from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("individual_price >= 0", name="chk_book_price"),
        UniqueConstraint("class_id", "book_name", name="uq_book_class_name"),
        UniqueConstraint("id", "class_id", name="uq_book_class"),
        Index("idx_books_class", "class_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    class_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("classes.id", name="fk_book_class"), nullable=False
    )
    book_name: Mapped[str] = mapped_column(String(150), nullable=False)
    individual_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class BookPackage(Base):
    __tablename__ = "book_packages"
    __table_args__ = (
        CheckConstraint("package_price >= 0", name="chk_package_price"),
        UniqueConstraint(
            "class_id", "academic_year_id", "package_name", name="uq_package_class_year"
        ),
        UniqueConstraint("id", "class_id", name="uq_package_class"),
        Index("idx_packages_class_year", "class_id", "academic_year_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    class_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("classes.id", name="fk_package_class"), nullable=False
    )
    academic_year_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("academic_years.id", name="fk_package_academic_year"),
        nullable=False,
    )
    package_name: Mapped[str] = mapped_column(String(150), nullable=False)
    package_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    items: Mapped[list["BookPackageItem"]] = relationship(
        back_populates="package", cascade="all, delete-orphan"
    )


class BookPackageItem(Base):
    __tablename__ = "book_package_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["package_id", "class_id"],
            ["book_packages.id", "book_packages.class_id"],
            name="fk_package_item_package",
        ),
        ForeignKeyConstraint(
            ["book_id", "class_id"],
            ["books.id", "books.class_id"],
            name="fk_package_item_book",
        ),
        UniqueConstraint("package_id", "book_id", name="uq_package_book"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    package_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    book_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    class_id: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    package: Mapped[BookPackage] = relationship(back_populates="items")
    book: Mapped[Book] = relationship(overlaps="items,package")
