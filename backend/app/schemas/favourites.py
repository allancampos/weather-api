from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FavouriteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Use this as `city_id` to remove the favourite")
    name: str
    state: str | None
    country_code: str
    latitude: float
    longitude: float
    created_at: datetime
