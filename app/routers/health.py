from fastapi import APIRouter

router = APIRouter(
    prefix="/api",
    tags=["Health"]
)

@router.get("/")
def root():
    return {
        "message": "Car Classification API",
        "version": "1.0.0",
        "status": "running"
    }

@router.get("/hello")
def hello():
    return {"message": "Hello World"}

@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "app": "Car Classification API",
        "version": "1.0.0"
    }