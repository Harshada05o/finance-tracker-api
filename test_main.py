import os
from dotenv import load_dotenv

load_dotenv()

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL is not set in .env")
if not TEST_DATABASE_URL.endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point to a database whose name ends with _test")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest
from fastapi.testclient import TestClient
from database import Base, engine
import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def setup_and_teardown():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_signup():
    response = client.post("/signup", json={
        "username": "testuser1",
        "email": "test1@example.com",
        "password": "testpass123"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testuser1"
    assert "password" not in data


def test_signup_duplicate_username():
    client.post("/signup", json={
        "username": "testuser2",
        "email": "test2@example.com",
        "password": "testpass123"
    })
    response = client.post("/signup", json={
        "username": "testuser2",
        "email": "different@example.com",
        "password": "testpass123"
    })
    assert response.status_code == 400


def test_login_success():
    client.post("/signup", json={
        "username": "testuser3",
        "email": "test3@example.com",
        "password": "testpass123"
    })
    response = client.post("/login", data={
        "username": "testuser3",
        "password": "testpass123"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_wrong_password():
    client.post("/signup", json={
        "username": "testuser4",
        "email": "test4@example.com",
        "password": "testpass123"
    })
    response = client.post("/login", data={
        "username": "testuser4",
        "password": "wrongpassword"
    })
    assert response.status_code == 401


def test_create_transaction_requires_auth():
    response = client.post("/transactions", json={
        "amount": 100,
        "note": "test",
        "date": "2026-01-01",
        "category_id": 1
    })
    assert response.status_code == 401


def test_full_transaction_flow():
    client.post("/signup", json={
        "username": "testuser5",
        "email": "test5@example.com",
        "password": "testpass123"
    })
    login_res = client.post("/login", data={
        "username": "testuser5",
        "password": "testpass123"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    cat_res = client.post("/categories", json={
        "name": "Test Category",
        "type": "expense"
    }, headers=headers)
    assert cat_res.status_code == 200
    category_id = cat_res.json()["id"]

    tx_res = client.post("/transactions", json={
        "amount": 500,
        "note": "test purchase",
        "date": "2026-01-01",
        "category_id": category_id
    }, headers=headers)
    assert tx_res.status_code == 200
    assert tx_res.json()["amount"] == "500.00"

    summary_res = client.get("/summary", headers=headers)
    assert summary_res.status_code == 200
    assert summary_res.json()["total_expense"] == 500

def get_auth_headers(username):
    client.post("/signup", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": "testpass123"
    })
    res = client.post("/login", data={
        "username": username,
        "password": "testpass123"
    })
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_cannot_create_transaction_with_another_users_category():
    headers_a = get_auth_headers("owner_a")
    headers_b = get_auth_headers("intruder_b")

    cat = client.post("/categories", json={
        "name": "Private", "type": "expense"
    }, headers=headers_a)
    category_id = cat.json()["id"]

    res = client.post("/transactions", json={
        "amount": 100,
        "note": "sneaky",
        "date": "2026-01-01",
        "category_id": category_id
    }, headers=headers_b)
    assert res.status_code == 400


def test_cannot_update_transaction_to_another_users_category():
    headers_a = get_auth_headers("owner_c")
    headers_b = get_auth_headers("intruder_d")

    cat_a = client.post("/categories", json={
        "name": "A category", "type": "expense"
    }, headers=headers_a).json()["id"]
    cat_b = client.post("/categories", json={
        "name": "B category", "type": "expense"
    }, headers=headers_b).json()["id"]

    tx = client.post("/transactions", json={
        "amount": 50,
        "note": "mine",
        "date": "2026-01-01",
        "category_id": cat_b
    }, headers=headers_b).json()["id"]

    res = client.put(f"/transactions/{tx}", json={
        "amount": 50,
        "note": "mine",
        "date": "2026-01-01",
        "category_id": cat_a
    }, headers=headers_b)
    assert res.status_code == 400

def test_invalid_category_type_rejected():
    headers = get_auth_headers("val_user1")
    res = client.post("/categories", json={
        "name": "Bad", "type": "gift"
    }, headers=headers)
    assert res.status_code == 422


def test_non_positive_amount_rejected():
    headers = get_auth_headers("val_user2")
    cat_id = client.post("/categories", json={
        "name": "Food", "type": "expense"
    }, headers=headers).json()["id"]

    for bad_amount in (0, -50):
        res = client.post("/transactions", json={
            "amount": bad_amount,
            "note": "x",
            "date": "2026-01-01",
            "category_id": cat_id
        }, headers=headers)
        assert res.status_code == 422   
def test_insights_flags_unusual_expense():
    headers = get_auth_headers("insight_user")
    cat_id = client.post("/categories", json={
        "name": "Food", "type": "expense"
    }, headers=headers).json()["id"]

    for amount in [100] * 9 + [10000]:
        client.post("/transactions", json={
            "amount": amount,
            "note": "test",
            "date": "2026-01-01",
            "category_id": cat_id
        }, headers=headers)

    res = client.get("/analytics/insights", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["expense_count"] == 10
    assert data["largest_expense"]["amount"] == 10000
    assert len(data["unusual_expenses"]) == 1


def test_insights_requires_expenses():
    headers = get_auth_headers("insight_empty")
    res = client.get("/analytics/insights", headers=headers)
    assert res.status_code == 404