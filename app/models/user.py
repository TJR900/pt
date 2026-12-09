from pydantic import BaseModel, EmailStr


class UserModel(BaseModel):
    """Represents a user document as stored in MongoDB."""
    username: str
    email: EmailStr
    country: str
    name: str
    score: float = 0.0

    model_config = {
        "populate_by_name": True,
        "arbitrary_types_allowed": True,
    }
