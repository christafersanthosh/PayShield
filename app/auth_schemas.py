from pydantic import BaseModel, Field, EmailStr

class RegisterUser(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)

class UserOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    role: str

class LedgerLineIn(BaseModel):
    account_code: str
    side: str
    amount_minor: int = Field(gt=0)

class JournalEntryIn(BaseModel):
    reference: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=3, max_length=300)
    currency: str = Field(default='INR', min_length=3, max_length=3)
    lines: list[LedgerLineIn] = Field(min_length=2)

class IncidentActionIn(BaseModel):
    note: str = Field(min_length=5, max_length=1000)
    assignee: str | None = Field(default=None, max_length=100)
