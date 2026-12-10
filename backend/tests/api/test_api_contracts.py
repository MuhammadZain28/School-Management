from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings


def test_health_and_openapi_endpoints(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["schema_revision"] == "0008_module_voice_commands"

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/v1/students/admissions" in openapi.json()["paths"]


def test_api_secret_enforcement(client: TestClient) -> None:
    prev = settings.API_SECRET
    settings.API_SECRET = "test-secret-123"
    try:
        unauth = client.get("/api/v1/classes")
        assert unauth.status_code == 401
        assert unauth.json()["code"] == "UNAUTHORIZED"

        auth = client.get("/api/v1/classes", headers={"X-App-Secret": "test-secret-123"})
        assert auth.status_code == 200
        assert len(auth.json()) == 13
    finally:
        settings.API_SECRET = prev


def test_class_management_creates_and_updates_defaults(
    client: TestClient, db_session: Session
) -> None:
    class_id: int | None = None
    try:
        created = client.post(
            "/api/v1/classes",
            json={
                "class_name": "Flexible Grade",
                "sort_order": 14,
                "monthly_fee": "2500.00",
                "admission_fee": "800.00",
            },
        )
        assert created.status_code == 201
        class_id = created.json()["id"]
        assert created.json()["monthly_fee"] == "2500.00"
        assert created.json()["admission_fee"] == "800.00"

        updated = client.patch(
            f"/api/v1/classes/{class_id}",
            json={
                "class_name": "Bridge",
                "sort_order": 15,
                "monthly_fee": "2600.00",
                "admission_fee": "900.00",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["sort_order"] == 15
        assert updated.json()["class_name"] == "Bridge"

        duplicate_order = client.post(
            "/api/v1/classes",
            json={"class_name": "Duplicate Order", "sort_order": 15},
        )
        assert duplicate_order.status_code == 409
        assert duplicate_order.json()["code"] == "CONFLICT"
    finally:
        if class_id is not None:
            db_session.execute(
                text("DELETE FROM classes WHERE id = :class_id"), {"class_id": class_id}
            )
            db_session.flush()


def test_login_is_required_and_invalid_credentials_are_rejected(client: TestClient) -> None:
    authorization = client.headers.pop("Authorization")
    try:
        unauthenticated = client.get("/api/v1/classes")
        assert unauthenticated.status_code == 401
        assert unauthenticated.json()["code"] == "UNAUTHORIZED"

        invalid_login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "incorrect-password"},
        )
        assert invalid_login.status_code == 401
        assert invalid_login.json()["code"] == "UNAUTHORIZED"

        valid_login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "test-admin-password"},
        )
        assert valid_login.status_code == 200
        session_headers = {"Authorization": f"Bearer {valid_login.json()['access_token']}"}
        assert client.get("/api/v1/classes", headers=session_headers).status_code == 200
        assert client.post("/api/v1/auth/logout", headers=session_headers).status_code == 204
        assert client.get("/api/v1/classes", headers=session_headers).status_code == 401

        setup_again = client.post(
            "/api/v1/auth/setup",
            json={"password": "another-test-password"},
        )
        assert setup_again.status_code == 409
        assert setup_again.json()["code"] == "ADMIN_ALREADY_CONFIGURED"
    finally:
        client.headers.update({"Authorization": authorization})


def test_end_to_end_http_journey_and_csv_reports(client: TestClient) -> None:
    # 1. Academic year & settings
    yr_res = client.post(
        "/api/v1/academic-years",
        json={
            "year_name": "2026-2027",
            "start_date": "2026-04-01",
            "end_date": "2027-03-31",
            "is_current": True,
        },
    )
    assert yr_res.status_code == 201
    yr_id = yr_res.json()["id"]

    # 2. Create teacher & validation error format
    bad_teacher = client.post("/api/v1/teachers", json={"full_name": ""})
    assert bad_teacher.status_code == 422
    assert bad_teacher.json()["code"] == "VALIDATION_ERROR"
    assert bad_teacher.json()["details"]["fields"]

    t_res = client.post(
        "/api/v1/teachers",
        json={"full_name": "Usman Tariq", "phone": "03001112233", "salary": "40000.00"},
    )
    assert t_res.status_code == 201
    assert t_res.json()["teacher_no"].startswith("TCH-")

    # 3. Books & package
    classes = client.get("/api/v1/classes").json()
    cls5_id = next(c["id"] for c in classes if c["class_name"] == "Class 5")
    b1 = client.post(
        "/api/v1/books",
        json={"class_id": cls5_id, "book_name": "Math", "individual_price": "400.00"},
    ).json()
    b2 = client.post(
        "/api/v1/books",
        json={"class_id": cls5_id, "book_name": "English", "individual_price": "350.00"},
    ).json()
    pkg = client.post(
        "/api/v1/book-packages",
        json={
            "class_id": cls5_id,
            "academic_year_id": yr_id,
            "package_name": "Class 5 Bundle",
            "package_price": "700.00",
            "book_ids": [b1["id"], b2["id"]],
        },
    ).json()
    assert len(pkg["items"]) == 2

    # 4. Admit student with admission invoice
    adm = client.post(
        "/api/v1/students/admissions",
        json={
            "full_name": "Sara Ali",
            "father_name": "Ali Hassan",
            "contact_number": "03005556677",
            "admission_date": date(2026, 4, 5).isoformat(),
            "class_id": cls5_id,
            "monthly_fee": "2000.00",
            "admission_fee": "5000.00",
            "generate_admission_invoice": True,
        },
    )
    assert adm.status_code == 201
    adm_body = adm.json()
    inv_id = adm_body["invoice"]["id"]

    # 5. Pay admission invoice
    pay = client.post(
        f"/api/v1/invoices/{inv_id}/payments",
        json={"payment_method": "cash", "amount_paid": "5000.00"},
    )
    assert pay.status_code == 201
    assert pay.json()["payment"]["receipt_no"].startswith("RCT-")

    # 6. Dashboard & CSV reports
    dash = client.get("/api/v1/dashboard")
    assert dash.status_code == 200
    assert dash.json()["total_active_students"] == 1
    assert dash.json()["total_active_teachers"] == 1

    csv_rep = client.get("/api/v1/reports/fee-collection?format=csv")
    assert csv_rep.status_code == 200
    assert "text/csv" in csv_rep.headers["content-type"]
