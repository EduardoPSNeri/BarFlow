from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=1024)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=128)


class ItemIn(BaseModel):
    product_id: int = Field(gt=0)
    qty: int = Field(ge=1, le=999)
    request_id: str = Field(min_length=8, max_length=100)


class PayIn(BaseModel):
    method: Literal["pix", "cartao", "credito", "debito", "dinheiro"]
    received_cents: int = Field(gt=0, le=100000000)
    request_id: str = Field(min_length=8, max_length=100)


class ProductIn(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
    ]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] = "Geral"
    price_cents: int = Field(ge=0, le=100000000)
    stock_qty: int = Field(ge=0, le=1000000)
    track_stock: bool = True
    active: bool = True


class ProductUpdateIn(ProductIn):
    stock_qty: int


class MovementIn(BaseModel):
    request_id: str | None = Field(default=None, min_length=8, max_length=100)
    delta: int = Field(ge=-100000, le=100000)
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)
    ]


class SettingIn(BaseModel):
    allow_negative_stock: bool


class ShiftOpenIn(BaseModel):
    starting_cash_cents: int = Field(ge=0, le=100000000)


class ShiftCloseIn(BaseModel):
    shift_id: int | None = Field(default=None, gt=0)
    counted_cash_cents: int = Field(ge=0, le=100000000)
    difference_reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=250)
    ] | None = None


class CancelIn(BaseModel):
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=250)
    ]


Username = Annotated[
    str, StringConstraints(min_length=3, max_length=60, pattern=r"^[a-zA-Z0-9._-]+$")
]


class UserIn(BaseModel):
    username: Username
    password: str = Field(min_length=12, max_length=128)
    role: Literal["ADMINISTRADOR", "GERENTE", "CAIXA", "GARCOM", "ESTOQUISTA", "VISUALIZADOR"]


class TableIn(BaseModel):
    number: int = Field(ge=1, le=9999)


class TransferIn(BaseModel):
    destination_number: int = Field(ge=1, le=9999)
    request_id: str = Field(min_length=8, max_length=100)


class ExpenseIn(BaseModel):
    request_id: str | None = Field(default=None, min_length=8, max_length=100)
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=160)
    ]
    category: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)
    ]
    method: str = Field(pattern=r"^(dinheiro|pix|cartao)$")
    amount_cents: int = Field(gt=0, le=100000000)

class RefundIn(CancelIn):
    request_id: str = Field(min_length=8, max_length=100)
    amount_cents: int = Field(gt=0, le=100000000)


class CashAdjustmentIn(RefundIn):
    kind: Literal["supply", "withdrawal"]
