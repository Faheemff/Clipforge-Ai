"""Video source inspection endpoints."""

import asyncio

from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser
from app.schemas.video import VideoMetadataRequest, VideoMetadataResponse
from app.services.youtube import VideoSourceError, inspect_video

router = APIRouter(prefix="/videos", tags=["videos"])


@router.post("/metadata", response_model=VideoMetadataResponse)
async def video_metadata(payload: VideoMetadataRequest, _user: CurrentUser) -> dict[str, object]:
    """Inspect the source and list the formats available from YouTube."""

    try:
        return await asyncio.to_thread(inspect_video, payload.url)
    except VideoSourceError as exc:
        raise HTTPException(422, detail={"code": exc.code, "message": exc.message}) from exc
