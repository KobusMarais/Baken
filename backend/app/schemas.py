"""Pydantic request/response models — mirror api-contract.md exactly."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    display_name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


class UserPublic(BaseModel):
    id: uuid.UUID
    display_name: str
    email: EmailStr
    is_admin: bool


class UserMe(BaseModel):
    id: uuid.UUID
    email: EmailStr
    display_name: str
    is_admin: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    user: UserPublic


class MessageResponse(BaseModel):
    message: str


LocationType = Literal["peak", "trailhead", "other"]


class LocationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: LocationType
    latitude: float
    longitude: float
    elevation: int | None
    range: str | None


class LocationAdmin(LocationPublic):
    is_active: bool


class LocationCreate(BaseModel):
    name: str = Field(min_length=1)
    type: LocationType
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    elevation: int | None = None
    range: str | None = None


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    type: LocationType | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    elevation: int | None = None
    range: str | None = None
    is_active: bool | None = None


MissionType = Literal["single", "segment"]
MissionDirection = Literal["a_to_b", "b_to_a", "either"]


class MissionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    week_start: date
    type: MissionType
    title: str
    riddle_text: str
    ends_at: datetime


class MissionAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    week_start: date
    type: MissionType
    title: str
    riddle_text: str
    target_location_id: int
    target_location_id_2: int | None
    direction: MissionDirection | None


class MissionUpsertRequest(BaseModel):
    week_start: date
    type: MissionType
    title: str = Field(min_length=1)
    riddle_text: str = Field(min_length=1)
    target_location_id: int
    target_location_id_2: int | None = None
    direction: MissionDirection | None = None


BonusType = Literal["riddle", "segment", "tagged_together"]
TagSyncStatus = Literal["created", "duplicate", "rejected"]


class TagSyncItem(BaseModel):
    """No lat/long/type range constraints here on purpose — a bad value must fail as one
    rejected item in the batch (api-contract.md), not 400 the whole request."""

    client_tag_id: uuid.UUID
    location_id: int
    captured_at: datetime
    latitude: float
    longitude: float
    accuracy_m: float | None = None


class TagSyncRequest(BaseModel):
    tags: list[TagSyncItem]


class TagSyncErrorDetail(BaseModel):
    code: str
    message: str


class TagSyncLocationRef(BaseModel):
    id: int
    name: str


class TagSyncResultItem(BaseModel):
    client_tag_id: uuid.UUID
    status: TagSyncStatus
    id: uuid.UUID | None = None
    location: TagSyncLocationRef | None = None
    captured_at: datetime | None = None
    synced_at: datetime | None = None
    scored: bool | None = None
    base_points: int | None = None
    bonus_points: int | None = None
    bonus_type: BonusType | None = None
    note: Literal["ALREADY_TAGGED_THIS_WEEK"] | None = None
    error: TagSyncErrorDetail | None = None


class TagSyncResponse(BaseModel):
    results: list[TagSyncResultItem]


class TagMeItem(BaseModel):
    id: uuid.UUID
    location: TagSyncLocationRef
    captured_at: datetime
    base_points: int
    bonus_points: int
    bonus_type: BonusType | None
    synced_at: datetime


LeaderboardRange = Literal["week", "last_week", "all_time"]


class LeaderboardRow(BaseModel):
    rank: int
    user_id: uuid.UUID
    display_name: str
    points: int


class LeaderboardResponse(BaseModel):
    range: LeaderboardRange
    week_start: date | None
    top: list[LeaderboardRow]
    me: LeaderboardRow
    eventually_consistent: bool = True


class ScoringConfigPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    base_points: int
    riddle_multiplier: float
    together_bonus: int
    segment_bonus: int
    effective_from: datetime
    created_by: uuid.UUID


class ScoringConfigCreate(BaseModel):
    base_points: int = Field(ge=0)
    riddle_multiplier: float = Field(ge=1)
    together_bonus: int = Field(ge=0)
    segment_bonus: int = Field(ge=0)
    effective_from: datetime
