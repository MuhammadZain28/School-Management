from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.academic import service
from app.modules.academic.schemas import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
    PromotionCommitRequest,
    PromotionCommitResult,
    PromotionPreviewResponse,
    SchoolClassCreate,
    SchoolClassRead,
    SchoolClassUpdate,
)

router = APIRouter(tags=["academic"])


@router.get("/classes", response_model=list[SchoolClassRead])
def list_classes() -> list[SchoolClassRead]:
    return [SchoolClassRead.model_validate(c) for c in service.list_classes()]


@router.post("/classes", response_model=SchoolClassRead, status_code=201)
def create_class(
    payload: SchoolClassCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> SchoolClassRead:
    return SchoolClassRead.model_validate(service.create_class(payload, ctx))


@router.patch("/classes/{class_id}", response_model=SchoolClassRead)
def update_class(
    class_id: int,
    payload: SchoolClassUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> SchoolClassRead:
    return SchoolClassRead.model_validate(service.update_class(class_id, payload, ctx))


@router.get("/academic-years", response_model=list[AcademicYearRead])
def list_academic_years() -> list[AcademicYearRead]:
    return [AcademicYearRead.model_validate(y) for y in service.list_academic_years()]


@router.post("/academic-years", response_model=AcademicYearRead, status_code=201)
def create_academic_year(
    payload: AcademicYearCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> AcademicYearRead:
    return AcademicYearRead.model_validate(service.create_academic_year(payload, ctx))


@router.patch("/academic-years/{year_id}", response_model=AcademicYearRead)
def update_academic_year(
    year_id: int,
    payload: AcademicYearUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> AcademicYearRead:
    return AcademicYearRead.model_validate(service.update_academic_year(year_id, payload, ctx))


@router.post("/academic-years/{year_id}/set-current", response_model=AcademicYearRead)
def set_current_academic_year(
    year_id: int,
    ctx: ActionContext = Depends(get_action_context),
) -> AcademicYearRead:
    return AcademicYearRead.model_validate(service.set_current_academic_year(year_id, ctx))


@router.get(
    "/academic-years/{target_year_id}/promotion/preview",
    response_model=PromotionPreviewResponse,
)
def preview_promotion(
    target_year_id: int,
    from_year_id: int | None = Query(default=None),
) -> PromotionPreviewResponse:
    return service.preview_promotion(target_year_id, from_year_id=from_year_id)


@router.post(
    "/academic-years/{target_year_id}/promotion/commit",
    response_model=PromotionCommitResult,
)
def commit_promotion(
    target_year_id: int,
    payload: PromotionCommitRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> PromotionCommitResult:
    return service.commit_promotion(target_year_id, payload, ctx)
