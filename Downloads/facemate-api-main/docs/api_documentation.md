# API Documentation

## Overview
This document provides details about the available API endpoints, their methods, request formats, and authentication requirements.

## Authentication Flow
1. **Register an Application**: First, an application needs to be registered using the `POST /applications` endpoint.
2. **Generate a Server API Key**: After registering the application, generate an API key using the `POST /server-api-keys/generate` endpoint.
3. **Use the API Key**: The generated `x-api-key` should be included in the request headers for authentication in most endpoints.

---

### Health Check
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/`  
**Description:** Checks if the server is running.

#### Headers:
_None_

#### Response:
```json
{
  "status": "Server is running"
}
```

---

### Create System User
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/system-users`  
**Description:** Create a system user for the given roleId.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `Content-Type: application/json`
- `Accept: application/json`

#### Request Body:
```json
{
  "name": "John Doe",
  "email": "john@example.com",
  "password": "1234",
  "roleId": "1"
}
```

#### Response:
```json
{
	"id": 1,
	"name": "John Doe",
	"email": "john@example.com",
	"role": "admin",
	"message": "Admin created successfully"
}
```

---

### Login
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/login`  
**Description:** Login API.

#### Headers:
- `Content-Type: application/json`
- `Accept: application/json`

#### Request Body:
```json
{
  "email": "john@example.com",
  "password": "1234"
}
```

#### Response:
```json
{
	"name": "John Doe",
	"email": "john@example.com",
	"role": "admin",
	"token": "<jwt-token>"
}
```

---

### Logout
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/logout`  
**Description:** Logout API.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `Content-Type: application/json`
- `Accept: application/json`

#### Response:
```json
{
	"message": "Logged out successfully"
}
```

---

### Register Application
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications`  
**Description:** Registers a new application.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `Content-Type: application/json`
- `Accept: application/json`

#### Request Body:
```json
{
  "name": "Test Application"
}
```

#### Response:
```json
{
  "id": 1,
  "name": "Test Application"
}
```

---

### Get All Applications
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications?page=1&size=10`  
**Description:** Fetches all applications.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`

#### Response:
```json
{
	"applications": [
		{
			"id": 1,
			"name": "Osmosys",
			"createdOn": "2025-05-14T08:35:24.160907Z"
		},
		{
			"id": 2,
			"name": "Test Application",
			"createdOn": "2025-06-21T04:06:11.351268Z"
		}
	],
	"pagination": {
		"page": 1,
		"size": 10,
		"total": 2
	}
}
```

---

### Get Application by ID
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}`  
**Description:** Fetches application details by ID.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`

#### Response:
```json
{
  "id": 1,
  "name": "Test Application"
}
```

---

### Generate Server API Key
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/server-api-keys/generate`  
**Description:** Generates an API key for a registered application.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `Content-Type: application/json`
- `Accept: application/json`

#### Request Body:
```json
{
  "application_id": 1
}
```

#### Response:
```json
{
  "apiKey": "generated_api_key"
}
```

---

### Register User
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/register`  
**Description:** Registers a user face by uploading an image.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: multipart/form-data`

#### Request Body (`form-data`):

| Key    | Type | Required | Description             |
| ------ | ---- | -------- | ----------------------- |
| image  | File | Yes      | Face image to register. |
| name   | Text | Yes      | Name of the user.       |
| userId | Text | No       | Optional user ID.       |

#### Response:
```json
{
  "userId": 1,
  "name": "John Doe",
  "image": "path/to/image.jpg"
}
```

---

### Get All Users in an Application
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/users?page=1&size=10`  
**Description:** Fetches list of users in an application.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`

#### Response:
```json
{
	"users": [
		{
			"userId": 1,
			"name": "John Doe",
			"createdOn": "2025-05-14T08:39:37.881933+00:00",
			"applicationId": 1,
			"userPhotos": [
				"user_photos/1_1_1.jpg",
				"user_photos/1_2_1.jpg",
				"user_photos/1_3_1.jpg",
				"user_photos/1_4_1.jpg"
			]
		},
		{
			"userId": 2,
			"name": "Alex Henry",
			"createdOn": "2025-05-14T08:39:39.537729+00:00",
			"applicationId": 1,
			"userPhotos": [
				"user_photos/1_5_2.jpg",
				"user_photos/1_6_2.jpg"
			]
		}
  ],
  "pagination": {
		"page": 1,
		"size": 10,
		"total": 2
	}
}
```

---

### Recognize Faces
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/recognize`  
**Description:** Identifies users in an uploaded image.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: multipart/form-data`

#### Request Body (`form-data`):

| Key        | Type | Required | Description                              |
| ---------- | ---- | -------- | ---------------------------------------- |
| groupPhoto | File | Yes      | Image file containing multiple faces.    |
| groupIds   | Text | No       | JSON array of group IDs, e.g., `[1, 2]`. |

#### Response:
```json
{
  "uploadedImage": "path/to/uploadedImage.jpg",
  "annotatedImage": "path/to/annotatedImage.jpg",
  "identifiedUsers": [
    {
      "userId": 1,
      "name": "John Doe",
      "image": "path/to/identifiedFace.jpg",
      "originalImage": "path/to/originalImage.jpg",
      "score": 89.9212345
    }
  ],
  "unidentifiedUsers": ["path/to/unidentified.jpg"]
}
```

---

### Get Image
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/images/{image_path}`  
**Description:** Retrieves a stored image.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`

---

### Get User Photos
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/user-photos/{user_id}?page=1&size=10`  
**Description:** Fetches paginated user photos.

#### Headers:
- `x-api-key: {{SERVER_API_KEY}}`

#### Response:
```json
{
  "user": {
    "userId": 1,
    "name": "John Doe"
  },
  "userPhotos": [
    "path/to/userPhotos"
  ],
  "pagination": {
    "page": 1,
    "size": 10,
    "total": 3
  }
}
```

---

### Delete User Photo
**Method:** `DELETE`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/user-photo`  
**Description:** Deletes a specific user photo.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "userId": 1,
  "userPhotoId": "1_1_1"
}
```

#### Response:
```json
{
  "message": "User Photo 1_1_1 has been deleted successfully.",
  "deletedUser": {
    "userId": 1,
    "name": "John Doe"
  },
  "deletedPhotos": 1
}
```

---

### Delete User
**Method:** `DELETE`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/user`  
**Description:** Deletes a user and their data.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "userId": 1
}
```

#### Response:
```json
{
  "message": "User has been deleted successfully",
  "deletedUser": {
    "userId": 1,
    "name": "John Doe"
  },
  "deletedPhotos": 3
}
```

### Create Application Group
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups`  
**Description:** Registers an application group.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "name": "Group Name"
}
```

#### Response:
```json
{
	"id": 3,
	"name": "Group Name",
	"applicationId": 1,
	"createdOn": "2025-05-20T05:57:28.093534Z"
}
```

---

### Get Application Groups
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups`
**Description:** Retrieves all application groups.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Response:
```json
{
  "groups": [
    {
      "id": 1,
      "name": "Riders",
      "applicationId": 1,
      "createdOn": "2025-05-18T05:57:28.093534Z"
    },
    {
      "id": 2,
      "name": "Oqsha Team",
      "applicationId": 1,
      "createdOn": "2025-05-19T05:57:28.093534Z"
    },
    {
      "id": 3,
      "name": "Group Name - Updated",
      "applicationId": 1,
      "createdOn": "2025-05-20T05:57:28.093534Z"
    }
  ],
  "pagination": {
    "page": 1,
    "size": 10,
    "total": 3
  }
}
```

---

### Update Application Group
**Method:** `PUT`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups/{{group_id}}`
**Description:** Update an application group.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "name": "Group Name - Updated"
}
```

#### Response:
```json
{
	"id": 3,
	"name": "Group Name - Updated",
	"applicationId": 1,
	"createdOn": "2025-05-20T05:57:28.093534Z"
}
```

---

### Add Users in an Application Group
**Method:** `POST`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups/{{group_id}}/users`
**Description:** Add Users in an application group.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "userIds": [1, 2]
}
```

#### Response:
```json
{
	"addedUsersCount": 2,
	"groupId": 3,
	"applicationId": 1,
	"message": "2 user(s) added to group successfully."
}
```

---

### Get Users in an Application Group
**Method:** `GET`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups/{{group_id}}/users?page=1&size=10`
**Description:** Retrieves users in an application group.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Response:
```json
{
	"groupId": 3,
	"name": "Updated Group A",
	"users": [
		{
			"userId": 1,
			"name": "Kota Shamitha"
		},
		{
			"userId": 2,
			"name": "Gopika Singh"
		}
	],
	"pagination": {
		"page": 1,
		"size": 10,
		"total": 2
	}
}
```

---

### Delete Users from an Application Group
**Method:** `DELETE`  
**URL:** `{{PROTOCOL}}://{{BASE_URL}}:{{PORT}}/applications/{{application_id}}/groups/{{group_id}}/users`
**Description:** Delete users from an application group.

#### Headers:
- `Authorization: {{BEARER_TOKEN}}`
- `x-api-key: {{SERVER_API_KEY}}`
- `Accept: application/json`
- `Content-Type: application/json`

#### Request Body:
```json
{
  "userIds": [1, 2]
}
```

#### Response:
```json
{
	"usersDeleted": 2,
	"message": "2 user(s) removed from the group."
}
```

---