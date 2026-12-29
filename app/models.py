from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BookCreate(BaseModel):
    model_config = ConfigDict(strict=True)

    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=100)
    year: int | None = Field(default=None, ge=0, description="0 to the current year")
    read: bool = False

    @field_validator("year")
    @classmethod
    def year_not_in_future(cls, value: int | None) -> int | None:
        if value is not None and value > date.today().year:
            raise ValueError("year must not be later than the current year")
        return value


class Book(BookCreate):
    id: int


class Comparison(BaseModel):
    """A saved set of choices. The asset is not checked, so a rollback can read newer rows."""

    id: int
    asset: str
    from_year: int
    to_year: int
    amount: float
    saved_at: datetime


class ReleaseInfo(BaseModel):
    version: str
    commit: str
    environment: str
    pod: str
    prices_from: str
    prices_until: date
