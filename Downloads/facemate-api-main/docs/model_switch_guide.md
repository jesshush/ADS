# Migration Guide: Updating Face Embeddings and FAISS Index

This guide explains how to migrate user embeddings to a new face recognition model and rebuild the FAISS index inside a running Docker container.

---

## Migration Steps

### a. Update `.env` Configuration

Edit your `.env` file and update the following values based on the new model:

```env
# face_recognition | buffalo_l
MODEL=
THRESHOLD_DISTANCE=
```

---

### b. Build the Docker Container

Rebuild your FastAPI backend container using Docker Compose:

```bash
docker compose build facemate-api
```

---

### c. Start the Docker Container

Run the container:

```bash
docker compose up -d facemate-api
```

---

### d. Run the Migration Script Inside the Container

The migration script will:

* Update all user embeddings using the new model.
* Save the updated FAISS index to disk.

Run the following command from your host machine:

```bash
docker exec -it facemate-api /bin/bash -c "python -m scripts.migrate_embeddings"
```

> **Note:** This script does **not** update the FAISS index loaded in memory. The next step is required.

---

### e. Reload the FAISS Index via `/reload-faiss` Endpoint

Use Swagger UI or any API client (like Postman or curl) to call:

```http
POST /reload-faiss
```

* This endpoint reloads the FAISS index from the updated file saved during migration.
* Make sure to include admin credentials i.e. JWT token.

> Example using `curl` with header auth:
>
> ```bash
> curl -X POST http://localhost:8000/reload-faiss -H "Authorization: Bearer <token>"
> ```

---

## You’re All Set!

The embeddings have been migrated and the in-memory FAISS index has been refreshed successfully.

---

## Important Note

Always ensure that you **call the `/reload-faiss` endpoint *after* running the migration script**.
Failing to do so will result in your server using outdated FAISS data of the previous model until the index file is manually deleted and rebuild.

---
