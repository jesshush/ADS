"""
Global variables for the application
"""

# Global state for FAISS index readiness
faiss_ready = False

from fastapi import HTTPException


def check_faiss_ready():
    import app.globals as globals_module

    if not globals_module.faiss_ready:
        raise HTTPException(
            status_code=503,
            detail="FAISS index not initialized yet. Please try again later.",
        )
