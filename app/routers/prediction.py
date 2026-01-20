from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime
from pathlib import Path
import shutil

from ..database.connection import get_db
from ..database.models import Prediction
from ..schemas.prediction import (
    PredictionResponse,
    PredictResponse,
    StatsResponse
)
from ..services.mock_model import get_model

router = APIRouter(
    prefix="/api",
    tags=["Predictions"]
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp"}

@router.post("/predict", response_model=PredictResponse)
async def predict_car(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = UPLOAD_DIR / f"{timestamp}_{file.filename}"

    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        model = get_model()
        result = model.predict(str(file_path))

        db_prediction = Prediction(
            image_path=str(file_path),
            predicted_class=result["predicted_class"],
            confidence=result["confidence"]
        )
        db.add(db_prediction)
        db.commit()
        db.refresh(db_prediction)

        return PredictResponse(
            predicted_class=result["predicted_class"],
            confidence=result["confidence"],
            all_predictions=result["all_predictions"],
            prediction_id=db_prediction.id,
            image_path=str(file_path)
        )

    except Exception as e:
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/predictions", response_model=List[PredictionResponse])
def get_predictions(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    return (
        db.query(Prediction)
        .order_by(Prediction.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/predictions/{prediction_id}", response_model=PredictionResponse)
def get_prediction(
    prediction_id: int,
    db: Session = Depends(get_db)
):
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    return prediction


@router.delete("/predictions/{prediction_id}")
def delete_prediction(
    prediction_id: int,
    db: Session = Depends(get_db)
):
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")

    if Path(prediction.image_path).exists():
        Path(prediction.image_path).unlink()

    db.delete(prediction)
    db.commit()
    return {"message": "Prediction deleted successfully"}


@router.get("/stats", response_model=StatsResponse)
def get_statistics(db: Session = Depends(get_db)):
    total = db.query(func.count(Prediction.id)).scalar()

    if total == 0:
        return StatsResponse(
            total_predictions=0,
            average_confidence=0.0,
            most_common_class=None,
            predictions_today=0,
            class_distribution={}
        )

    avg_confidence = db.query(func.avg(Prediction.confidence)).scalar()

    most_common = (
        db.query(Prediction.predicted_class, func.count().label("count"))
        .group_by(Prediction.predicted_class)
        .order_by(func.count().desc())
        .first()
    )

    class_dist = (
        db.query(Prediction.predicted_class, func.count())
        .group_by(Prediction.predicted_class)
        .all()
    )

    return StatsResponse(
        total_predictions=total,
        average_confidence=float(avg_confidence),
        most_common_class=most_common[0] if most_common else None,
        predictions_today=0,
        class_distribution={c: n for c, n in class_dist}
    )