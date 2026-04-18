from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.schemas.file import UploadedFileResponse

router = APIRouter()


@router.post("/upload-csv", response_model=UploadedFileResponse, status_code=status.HTTP_201_CREATED)
async def upload_csv(
    file: UploadFile = File(...),
    _: object = Depends(get_current_user),
) -> UploadedFileResponse:
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is required")
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only CSV uploads are supported")

    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid4()}-{Path(file.filename).name}"
    stored_path = upload_dir / stored_filename
    content = await file.read()
    stored_path.write_bytes(content)

    return UploadedFileResponse(
        filename=file.filename,
        stored_path=str(stored_path),
        size_bytes=len(content),
    )
