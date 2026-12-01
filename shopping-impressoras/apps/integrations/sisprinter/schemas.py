"""Contratos dos dados externos. Todo dado vindo do ERP passa por aqui antes de tocar o banco."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore", frozen=True)


class ExternalProduct(_Strict):
    external_id: str = Field(min_length=1, max_length=60)
    sku: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=255)
    barcode: str = ""
    unit: str = "UN"
    brand: str = ""
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    active: bool = True
    category_hint: str = ""  # sugestão do ERP (grupo); a categoria comercial é do Django
    updated_at: datetime | None = None

    @field_validator("updated_at")
    @classmethod
    def _aware(cls, v):
        if v is not None and v.tzinfo is None:
            raise ValueError("datas devem ter fuso horário")
        return v


class ExternalInventory(_Strict):
    product_external_id: str = Field(min_length=1)
    location_external_id: str = "1"
    location_name: str = "Loja"
    quantity: Decimal = Field(max_digits=12, decimal_places=3)
    as_of: datetime

    @field_validator("as_of")
    @classmethod
    def _aware(cls, v):
        if v.tzinfo is None:
            raise ValueError("datas devem ter fuso horário")
        return v


class ExternalSaleItem(_Strict):
    external_item_id: str
    product_external_id: str | None = None
    description: str
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    discount: Decimal = Field(default=Decimal("0"), ge=0)


class ExternalSale(_Strict):
    external_id: str = Field(min_length=1)
    sold_at: datetime
    status: Literal["completed", "canceled", "returned"] = "completed"
    channel: Literal["store", "online", "phone"] = "store"
    gross_total: Decimal = Field(ge=0)
    discount_total: Decimal = Field(default=Decimal("0"), ge=0)
    net_total: Decimal = Field(ge=0)
    customer_name: str = ""
    order_reference: str = ""  # número do pedido online, quando o funcionário informa no ERP
    items: list[ExternalSaleItem] = []

    @field_validator("sold_at")
    @classmethod
    def _aware(cls, v):
        if v.tzinfo is None:
            raise ValueError("datas devem ter fuso horário")
        return v
