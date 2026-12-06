from pydantic import BaseModel, Field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Literal


# ---- Category schemas ----
class CategoryBase(BaseModel):
    name: str
    type: str  # "income" or "expense"

class CategoryCreate(CategoryBase):
    name: str = Field(min_length=1, max_length=50)
    type: Literal["income", "expense"]

class CategoryOut(CategoryBase):
    id: int

    class Config:
        from_attributes = True


# ---- Transaction schemas ----
class TransactionBase(BaseModel):
    amount: Decimal
    note: Optional[str] = None
    date: date
    category_id: int

class TransactionCreate(TransactionBase):
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

class TransactionOut(TransactionBase):
    id: int
    user_id: int
    created_at: datetime
    category: CategoryOut

    class Config:
        from_attributes = True
        # ---- Auth schemas ----
class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserOut(BaseModel):
    id: int
    username: str
    email: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str