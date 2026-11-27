from pydantic import BaseModel, Field, field_validator


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("Email không hợp lệ.")
        return value


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class ProfileUpdate(BaseModel):
    faculty: str = Field(default="", max_length=120)
    major: str = Field(default="", max_length=120)
    cohort: str = Field(default="", max_length=40)


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: str = Field(default="", max_length=30)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tên việc cần làm không được để trống.")
        return value


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    due_date: str | None = Field(default=None, max_length=30)
    done: bool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Tên việc cần làm không được để trống.")
        return value


class WebSourceCreate(BaseModel):
    url: str = Field(min_length=10, max_length=2000)
    faculty: str = Field(default="", max_length=120)
    major: str = Field(default="", max_length=120)
    cohort: str = Field(default="", max_length=40)
