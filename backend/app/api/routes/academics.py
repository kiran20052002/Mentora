from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.academic import (
    StudentPerformance,
    TestCreateRequest,
    TestPublic,
    TestResultCreateRequest,
    TestResultPublic,
    TestResultUpdateRequest,
    TestUpdateRequest,
)
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord

router = APIRouter(tags=["academics"])
tests_router = APIRouter(prefix="/tests", tags=["tests"])


@tests_router.get("", response_model=list[TestPublic])
async def list_tests(
    batch_id: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[TestPublic]:
    return store.list_tests(org_id=current_org.id, batch_id=batch_id, student_id=student_id)


@tests_router.post("", response_model=TestPublic, status_code=status.HTTP_201_CREATED)
async def create_test(
    payload: TestCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TestPublic:
    return store.create_test(org_id=current_org.id, user=current_user, payload=payload)


@tests_router.get("/{test_id}", response_model=TestPublic)
async def get_test(
    test_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TestPublic:
    return store.get_test_public_for_org(test_id=test_id, org_id=current_org.id)


@tests_router.patch("/{test_id}", response_model=TestPublic)
async def update_test(
    test_id: str,
    payload: TestUpdateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TestPublic:
    return store.update_test(test_id=test_id, org_id=current_org.id, payload=payload)


@tests_router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test(
    test_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> Response:
    store.delete_test(test_id=test_id, org_id=current_org.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@tests_router.get("/{test_id}/results", response_model=list[TestResultPublic])
async def list_test_results(
    test_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[TestResultPublic]:
    return store.list_test_results(test_id=test_id, org_id=current_org.id)


@tests_router.post(
    "/{test_id}/results",
    response_model=TestResultPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_test_result(
    test_id: str,
    payload: TestResultCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TestResultPublic:
    return store.create_test_result(
        test_id=test_id, org_id=current_org.id, user=current_user, payload=payload
    )


@tests_router.patch("/{test_id}/results/{student_id}", response_model=TestResultPublic)
async def update_test_result(
    test_id: str,
    student_id: str,
    payload: TestResultUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> TestResultPublic:
    return store.update_test_result(
        test_id=test_id, student_id=student_id, org_id=current_org.id,
        user=current_user, payload=payload,
    )


@router.get("/students/{student_id}/performance", response_model=StudentPerformance)
async def student_performance(
    student_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> StudentPerformance:
    return store.get_student_performance(student_id=student_id, org_id=current_org.id)


router.include_router(tests_router)