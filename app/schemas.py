from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    country: str
    countryCode: str = ""
    name: str
    score: float = 0.0


class UserResponse(BaseModel):
    username: str
    email: str
    country: str
    countryCode: str = ""
    name: str
    score: float

    model_config = {"from_attributes": True}


class UserRegistrationResponse(UserResponse):
    profile_token: str


class UserProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr


class PrizeCreate(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    firstPrize: float
    secondPrize: float
    thirdPrize: float


class PrizeResponse(PrizeCreate):
    model_config = {"from_attributes": True}


class MonthlyScoreCreate(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    monthScore: float = 0.0


class MonthlyScoreUpdate(BaseModel):
    monthScore: float = Field(ge=0)


class MonthlyScoreResponse(MonthlyScoreCreate):
    createdAt: datetime
    updatedAt: datetime

    model_config = {"from_attributes": True}


class MonthlyLeaderboardEntry(BaseModel):
    rank: Optional[int] = Field(default=None, ge=1)
    name: str
    countryCode: str = ""
    monthScore: float = Field(ge=0)
    isCurrentUser: bool


class MonthlyLeaderboardResponse(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    top25: List[MonthlyLeaderboardEntry]
    currentUser: Optional[MonthlyLeaderboardEntry] = None
