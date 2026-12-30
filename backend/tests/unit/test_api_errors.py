from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import register_exception_handlers


def create_test_app() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    @application.get("/items/{item_id}")
    async def get_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @application.get("/failure")
    async def fail() -> None:
        raise RuntimeError("sensitive internal detail")

    return application


def test_http_errors_use_a_consistent_response() -> None:
    response = TestClient(create_test_app()).get("/missing")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "http_error",
            "message": "Not Found",
        }
    }


def test_request_validation_errors_are_structured() -> None:
    response = TestClient(create_test_app()).get("/items/not-an-integer")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_error"
    assert response.json()["error"]["details"][0]["location"] == [
        "path",
        "item_id",
    ]


def test_unexpected_errors_are_logged_and_do_not_leak_details(caplog) -> None:
    client = TestClient(create_test_app(), raise_server_exceptions=False)
    response = client.get("/failure")

    assert response.status_code == 500
    assert "sensitive internal detail" not in response.text
    assert "Unhandled API exception" in caplog.text
