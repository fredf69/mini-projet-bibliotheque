from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator


MAX_SQLITE_INTEGER = 2**63 - 1


class BookInput(BaseModel):
	model_config = ConfigDict(extra="forbid", strict=True)

	isbn: StrictStr
	title: StrictStr
	author: StrictStr
	year: Annotated[StrictInt, Field(ge=1450, le=MAX_SQLITE_INTEGER)]
	copies: Annotated[StrictInt, Field(ge=1, le=MAX_SQLITE_INTEGER)]

	@field_validator("isbn")
	@classmethod
	def validate_isbn(cls, value: str) -> str:
		digits = value.replace("-", "")
		if len(digits) not in (10, 13) or any(char < "0" or char > "9" for char in digits):
			raise ValueError("ISBN invalide")
		return value

	@field_validator("title", "author")
	@classmethod
	def normalize_required_text(cls, value: str) -> str:
		normalized = value.strip()
		if not normalized:
			raise ValueError("Champ obligatoire")
		return normalized


class BookResponse(BaseModel):
	id: int
	isbn: str
	title: str
	author: str
	year: int
	copies: int
	available_copies: int
