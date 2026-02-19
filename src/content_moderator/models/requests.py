from pydantic import BaseModel, Field, HttpUrl


class AnalyzeRequest(BaseModel):
    video_url: HttpUrl = Field(
        ...,
        description="Public URL of the video to analyze",
        examples=["https://www.tiktok.com/@user/video/123456"],
    )
