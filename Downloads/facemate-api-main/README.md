# Face Recognition API

## Overview
This project is a FastAPI-based facial recognition system that allows users to register and recognize faces using FAISS for efficient similarity search. The API supports face registration, recognition, and application management.

## Features
- **Face Registration:** Upload an image with a face, extract its encoding, and store it.
- **Face Recognition:** Identify users in a group photo based on registered face encodings.
- **Application Management:** Register and fetch applications.
- **Server API Key Generation:** Secure API key issuance for registered applications.
- **Health Check Endpoint:** Monitor server status.

## Technologies Used
- **FastAPI** - High-performance web framework for APIs.
- **SQLAlchemy** - ORM for database operations.
- **FAISS** - Efficient similarity search for face recognition.
- **Pydantic** - Data validation and serialization.
- **Face Recognition** - dlib-based facial encoding extraction.
- **PostgreSQL** - Database for storing user and face data.
- **Python 3.12.9** - Latest Python version for performance and security.

## Installation
### Prerequisites
Ensure you have the following installed:
- Python 3.12.9
- PostgreSQL
- Virtual environment (optional but recommended)

### Quick Setup
1. **Clone the repository:**
   ```sh
   git clone http://gitlab.osmosys.co/osmosys-research-and-development/facemate/facemate-api.git
   cd facemate-api
   ```

2. **Create a virtual environment:**
   ```sh
   python -m venv venv
   Linux: source venv/bin/activate
   Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```sh
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   Create a `.env` file and configure database credentials and other settings:
   ```env
   cp .env.example .env
   ```

5. **Run database migrations:**
   ```sh
   alembic upgrade head
   ```

6. **Start the FastAPI server:**
   ```sh
   uvicorn app.main:app --reload
   ```

### Docker Setup
#### Build and Run the container
```sh
docker compose up --build -d
```

#### Start the container
```sh
docker compose start
```

#### Stop the container
```sh
docker compose stop
```

## Documentation
For detailed setup and API usage, refer to the documentation inside the docs folder:

- [Alembic Guide](docs/alembic_guide.md): Covers database migration steps.
- [API Documentation](docs/api_documentation.md): Provides details about available API endpoints.
- [Model Switching Guide](docs/model_switch_guide.md): Covers the steps for switching between models.

## Contributing
1. Fork the repository.
2. Create a new branch: `git checkout -b feature-branch`
3. Commit your changes: `git commit -m 'Add some feature'`
4. Push to the branch: `git push origin feature-branch`
5. Create a pull request.

