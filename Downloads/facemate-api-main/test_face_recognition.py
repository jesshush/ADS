import json
from urllib.parse import urlencode
import pytest
from fastapi.testclient import TestClient
from app.main import app  # Import your FastAPI app here

client = TestClient(app)


# Test case: Health check
def test_health_check():
    response = client.get("/")
    assert response.status_code == 200
    assert "server is running" in response.json().get("status", "").lower()


# Test case: Image registration
def test_register_face():
    image_path = "test_data/test_user.jpg"
    with open(image_path, "rb") as image_file:
        response = client.post(
            "/register",
            files={"image": image_file},
            data={"name": "Test User"},
        )

    assert response.status_code == 200
    json_response = response.json()
    assert "userId" in json_response
    assert "name" in json_response
    assert "image" in json_response


# Test case: Face recognition for a valid registered face
def test_recognize_faces():
    image_path = "test_data/test_image.jpg"
    with open(image_path, "rb") as image_file:
        response = client.post("/recognize", files={"groupPhoto": image_file})

    assert response.status_code == 200
    json_response = response.json()

    assert "uploadedImage" in json_response
    assert "annotatedImage" in json_response
    assert "identifiedUsers" in json_response
    assert "unidentifiedUsers" in json_response

    identified_users = json_response["identifiedUsers"]
    assert isinstance(identified_users, list)
    for user in identified_users:
        assert "userId" in user
        assert "name" in user
        assert "image" in user
        assert "originalImage" in user
        assert "score" in user

    assert isinstance(json_response["unidentifiedUsers"], list)


# Test case: Face recognition for an unregistered face
def test_recognize_unregistered_face():
    image_path = "test_data/test_image_unregistered.jpeg"
    with open(image_path, "rb") as image_file:
        response = client.post("/recognize", files={"groupPhoto": image_file})

    assert response.status_code == 200
    json_response = response.json()
    assert len(json_response["identifiedUsers"]) == 0
    assert len(json_response["unidentifiedUsers"]) > 0


# Test case: Concurrency for multiple recognition requests
@pytest.mark.parametrize(
    "image_path",
    [
        "test_data/parallel_testing/img_1.jpeg",
        "test_data/parallel_testing/img_2.jpeg",
        "test_data/parallel_testing/img_3.jpeg",
    ],
)
def test_concurrent_recognition(image_path):
    with open(image_path, "rb") as image_file:
        response = client.post("/recognize", files={"groupPhoto": image_file})

    assert response.status_code == 200
    json_response = response.json()
    assert "identifiedUsers" in json_response
    assert "unidentifiedUsers" in json_response


# Test case: Retrieve an image
def test_get_image():
    image_path = "user_photos/5_4.jpg"
    response = client.get(f"/images/{image_path}")
    assert response.status_code == 200
    assert "image/jpeg" in response.headers["Content-Type"]


# Test case: Retrieve a non-existent image
def test_get_image_not_found():
    image_path = "user_photos/999_999.jpg"
    response = client.get(f"/images/{image_path}")
    assert response.status_code == 404
    assert "image not found" in response.json().get("detail", "").lower()


# Test case: Retrieve user photos
def test_get_user_photos_success():
    user_id = 4
    response = client.get(f"/user-photos/{user_id}?page=1&size=5")
    assert response.status_code == 200
    json_response = response.json()

    assert "user" in json_response
    assert "userId" in json_response["user"]
    assert "name" in json_response["user"]

    assert "userPhotos" in json_response
    assert isinstance(json_response["userPhotos"], list)

    assert "pagination" in json_response
    pagination = json_response["pagination"]
    assert "page" in pagination
    assert "size" in pagination
    assert "total" in pagination


# Test case: Retireve user photos for non-existent user
def test_get_user_photos_user_not_found():
    user_id = 999  # Non-existent user ID
    response = client.get(f"/user-photos/{user_id}?page=1&size=5")
    assert response.status_code == 404
    assert "User ID not found" in response.json().get("detail", "")


# Test case: Invalid page number in query param
def test_get_user_photos_invalid_page():
    user_id = 4
    response = client.get(f"/user-photos/{user_id}?page=-1&size=5")
    assert response.status_code == 422

    error_details = response.json().get("detail", [])
    assert any(
        "page" in error["loc"] for error in error_details
    ), "Expected 'page' in error details"


# Test case: Invalid size in query param
def test_get_user_photos_invalid_size():
    user_id = 4
    response = client.get(f"/user-photos/{user_id}?page=1&size=101")
    assert response.status_code == 422
    error_details = response.json().get("detail", [])
    assert any(
        "size" in error.get("loc", []) for error in error_details
    ), "Expected 'size' in error details"


# Test case: Delete a user photo
def test_delete_user_photo():
    payload = {"userId": 1, "userPhotoId": "1_1"}
    response = client.request(
        "DELETE",
        "/user-photo",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json", "accept": "application/json"},
    )
    assert response.status_code == 200
    json_response = response.json()
    assert "message" in json_response
    assert "deletedUser" in json_response
    assert "deletedPhotos" in json_response


# Test case: Delete a non-existent user photo
def test_delete_user_photo_not_found():
    payload = {"userId": 1, "userPhotoId": "999_1"}
    response = client.request(
        "DELETE",
        "/user-photo",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json", "accept": "application/json"},
    )
    assert response.status_code == 404
    assert "User Photo ID not found" in response.json().get("detail", "")


# Test case: Delete a user
def test_delete_user():
    payload = {"userId": 1}
    response = client.request(
        "DELETE",
        "/user",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json", "accept": "application/json"},
    )
    assert response.status_code == 200
    json_response = response.json()
    assert "message" in json_response
    assert "deletedUser" in json_response
    assert "deletedPhotos" in json_response


# Test case: Delete a user not found
def test_delete_user_not_found():
    payload = {"userId": 999}
    response = client.request(
        "DELETE",
        "/user",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json", "accept": "application/json"},
    )
    assert response.status_code == 404
    assert "User ID not found" in response.json().get("detail", "")
