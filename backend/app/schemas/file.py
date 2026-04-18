from app.schemas.common import BaseSchema


class UploadedFileResponse(BaseSchema):
    filename: str
    stored_path: str
    size_bytes: int
