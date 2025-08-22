class ErrorMessages:
    class Application:
        ALREADY_EXISTS = "Application with this name already exists"
        NOT_FOUND = "Application not found"
        INVALID_ID = "Invalid application ID"
        NO_APPLICATIONS = "No applications found"

    class ApplicationGroup:
        NO_GROUPS = "Groups not found"
        NOT_FOUND = "Application Group not found"
        NO_USERS = "Users not found in group"
        NO_USERS_TO_DELETE = "No users found to delete from group"

    class Admin:
        USER_ALREADY_EXISTS = "System user already exists"
        ROLE_NOT_FOUND = "Role with the specified ID does not exist"
        USER_NOT_FOUND = "System user not found"
        LOGOUT_SUCCESS = "Logged out successfully"
        FAISS_RELOAD_FAILED = "Failed to reload FAISS"
        FAISS_RELOAD_SUCCESS = "FAISS index reloaded from disk"

    class User:
        INVALID_USER_ID_FORMAT = "UserId must be a valid integer"
        NO_FACE = "No face found in the image"
        MORE_THAN_ONE_FACE = "More than 1 face found in the image. Only one face is allowed on user addition"
        NOT_FOUND = "User ID not found"
        FILE_NOT_FOUND = "File not found"
        USER_ID_MISMATCH = "User ID mismatch in User Photo ID"
        APPLICATION_ID_MISMATCH = "Application ID mismatch in User Photo ID"
        INVALID_USER_PHOTO_ID_FORMAT = "Invalid User Photo ID format"
        USER_PHOTO_NOT_FOUND = "User Photo ID not found or already deleted"
        NO_USERS = "Users not found"

    class Auth:
        MISSING_CREDS = "Missing credentials"
        INVALID_API_KEY = "Invalid API key"
        JWT_TOKEN_REQUIRED = "JWT token required for this endpoint"
        JWT_DECODE_ERROR = "JWT Decode Error"
        INVALID_CREDENTIALS = "Invalid credentials"
        MISSING_TOKEN = "Missing token"
        TOKEN_NOT_FOUND = "Token not found or already inactive"
        INVALID_PAYLOAD = "Invalid payload"
