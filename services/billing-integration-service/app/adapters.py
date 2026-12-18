from abc import ABC, abstractmethod
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import io
from typing import Any
from uuid import UUID

from kim_common.errors import BusinessRuleError


@dataclass
class ParsedSaleRow:
    row_index: int
    sale_date: date
    dish_id: UUID | None
    dish_name: str
    quantity_sold: Decimal
    unit_price: Decimal | None
    external_reference: str | None


class BasePOSAdapter(ABC):
    source_type: str

    @abstractmethod
    def parse(self, raw_payload: Any) -> tuple[list[ParsedSaleRow], list[dict[str, Any]]]:
        """Parse provider-specific payload into normalized sale rows + row-level errors."""


class CsvPOSAdapter(BasePOSAdapter):
    source_type = "CSV"

    def parse(self, raw_payload: str) -> tuple[list[ParsedSaleRow], list[dict[str, Any]]]:
        reader = csv.DictReader(io.StringIO(raw_payload.strip()))
        if not reader.fieldnames:
            return [], [{"row": 0, "error": "CSV file is empty or missing headers"}]

        rows: list[ParsedSaleRow] = []
        errors: list[dict[str, Any]] = []
        for idx, raw in enumerate(reader, start=1):
            norm = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in raw.items() if k}
            try:
                sale_date_str = norm.get("sale_date") or norm.get("date")
                if not sale_date_str:
                    raise ValueError("Missing sale_date")
                sale_date_val = date.fromisoformat(sale_date_str)

                dish_name = norm.get("dish_name") or norm.get("item") or norm.get("dish")
                if not dish_name:
                    raise ValueError("Missing dish_name")

                qty_str = norm.get("quantity_sold") or norm.get("quantity") or norm.get("qty")
                if not qty_str:
                    raise ValueError("Missing quantity_sold")
                qty = Decimal(qty_str)
                if qty <= 0:
                    raise ValueError("quantity_sold must be > 0")

                price_str = norm.get("unit_price") or norm.get("price")
                unit_price = Decimal(price_str) if price_str else None
                if unit_price is not None and unit_price < 0:
                    raise ValueError("unit_price cannot be negative")

                dish_id_raw = norm.get("dish_id")
                dish_id = UUID(dish_id_raw) if dish_id_raw else None
                ext_ref = norm.get("external_reference") or norm.get("reference") or norm.get("bill_id") or None

                rows.append(
                    ParsedSaleRow(
                        row_index=idx,
                        sale_date=sale_date_val,
                        dish_id=dish_id,
                        dish_name=dish_name,
                        quantity_sold=qty,
                        unit_price=unit_price,
                        external_reference=ext_ref,
                    )
                )
            except (ValueError, InvalidOperation) as exc:
                errors.append({"row": idx, "error": str(exc), "raw": norm})
        return rows, errors


class WebhookPOSAdapter(BasePOSAdapter):
    source_type = "WEBHOOK"

    def parse(self, raw_payload: list[dict[str, Any]]) -> tuple[list[ParsedSaleRow], list[dict[str, Any]]]:
        rows: list[ParsedSaleRow] = []
        errors: list[dict[str, Any]] = []
        for idx, ev in enumerate(raw_payload, start=1):
            try:
                sale_date_val = date.fromisoformat(str(ev["sale_date"]))
                dish_name = str(ev["dish_name"]).strip()
                if not dish_name:
                    raise ValueError("Empty dish_name")
                qty = Decimal(str(ev["quantity_sold"]))
                if qty <= 0:
                    raise ValueError("quantity_sold must be > 0")
                unit_price = Decimal(str(ev["unit_price"])) if ev.get("unit_price") is not None else None
                dish_id = UUID(str(ev["dish_id"])) if ev.get("dish_id") else None
                ext_ref = str(ev["external_reference"]).strip() if ev.get("external_reference") else None
                rows.append(
                    ParsedSaleRow(
                        row_index=idx,
                        sale_date=sale_date_val,
                        dish_id=dish_id,
                        dish_name=dish_name,
                        quantity_sold=qty,
                        unit_price=unit_price,
                        external_reference=ext_ref,
                    )
                )
            except Exception as exc:
                errors.append({"row": idx, "error": str(exc)})
        return rows, errors


class RestAPIPOSAdapter(BasePOSAdapter):
    source_type = "REST_API"

    def parse(self, raw_payload: Any) -> tuple[list[ParsedSaleRow], list[dict[str, Any]]]:
        raise BusinessRuleError(
            "No external POS REST endpoint is connected for this provider; use CSV import, webhook, or manual sales entry",
            code="EXTERNAL_POS_NOT_CONFIGURED",
        )
