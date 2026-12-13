"""Validate literal catalog fields before writing anything to the database."""

import csv
from dataclasses import asdict, fields
from datetime import date, datetime
from io import BytesIO, StringIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from core.ingredients import Ingredient

FIELDS = tuple(field.name for field in fields(Ingredient))
TEXT_FIELDS = {"ingredient_id", "name", "category", "supplier", "batch_number", "source", "last_updated", "notes", "carbohydrate_method"}
MAX_ROWS = 2000
MAX_BYTES = 5 * 1024 * 1024
MAX_XLSX_UNPACKED = 20 * 1024 * 1024


def _needs_csv_escape(value: str) -> bool:
    return value.startswith("'") or bool(value.lstrip() and value.lstrip()[0] in "=+-@＝＋－＠") or value.startswith(("\t", "\r", "\n"))


def _csv_value(value: object) -> object:
    return "'" + value if isinstance(value, str) and _needs_csv_escape(value) else value


def export_csv(items: list[Ingredient]) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(FIELDS)
    for item in items:
        writer.writerow([_csv_value(value) for value in asdict(item).values()])
    return output.getvalue().encode("utf-8-sig")


def export_excel(items: list[Ingredient]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Ingredients"
    sheet.append(FIELDS)
    sheet.freeze_panes = "A2"
    for item in items:
        sheet.append(list(asdict(item).values()))
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # metadata is literal, not an Excel expression
    sheet.auto_filter.ref = sheet.dimensions
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


def _xlsx_rows(data: bytes):
    with ZipFile(BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) > 1000 or sum(entry.file_size for entry in members) > MAX_XLSX_UNPACKED:
            raise ValueError("The expanded Excel workbook exceeds the import limit.")
    book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        if len(book.worksheets) != 1:
            raise ValueError("The workbook must have one worksheet.")
        sheet = book.worksheets[0]
        sheet.reset_dimensions()  # don't trust dimensions declared by a third party
        for index, row in enumerate(sheet.iter_rows(), 1):
            if index > MAX_ROWS + 1 or len(row) > len(FIELDS):
                raise ValueError(f"Use at most {MAX_ROWS} data rows and {len(FIELDS)} columns.")
            if any(cell.data_type in {"f", "e"} for cell in row):
                raise ValueError(f"Row {index}: formulas and error cells are not accepted. Paste values instead.")
            yield [cell.value for cell in row]
    finally:
        book.close()


def parse_catalog(filename: str, data: bytes) -> list[Ingredient]:
    """Read a UTF-8 CSV or one-sheet XLSX matching the exported schema."""
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Upload a nonempty file under 5 MiB.")
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".csv":
            rows = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        elif suffix == ".xlsx":
            rows = _xlsx_rows(data)
        else:
            raise ValueError("Use a CSV (UTF-8) or an XLSX file.")
        return _validate_rows(rows, suffix == ".csv")
    except (UnicodeDecodeError, csv.Error, ParseError, DefusedXmlException, BadZipFile, InvalidFileException, KeyError, OSError) as exc:
        raise ValueError("Could not read the catalog. Use the downloaded template and save as UTF-8 CSV or XLSX.") from exc


def _validate_rows(rows, is_csv: bool) -> list[Ingredient]:
    header = next(rows, ())
    header = [str(value).strip() for value in header]
    if len(header) != len(FIELDS) or set(header) != set(FIELDS):
        raise ValueError("Catalog columns must match the download template, with each heading present exactly once.")
    ids = set()
    result = []
    for index, row in enumerate(rows, 2):
        if index > MAX_ROWS + 1:
            raise ValueError(f"Import at most {MAX_ROWS} data rows per file.")
        if not any(value is not None and value != "" for value in row):
            continue
        if not is_csv and len(row) < len(header):
            row = [*row, *([None] * (len(header) - len(row)))]
        if len(row) != len(header):
            raise ValueError(f"Row {index}: expected {len(header)} columns.")
        record = dict(zip(header, row, strict=True))
        for key in TEXT_FIELDS:
            value = record[key]
            if key == "last_updated" and isinstance(value, (date, datetime)):
                value = (value.date() if isinstance(value, datetime) else value).isoformat()
            elif value is None:
                value = ""
            elif key == "batch_number" and not isinstance(value, str):
                value = str(value)
            if is_csv and isinstance(value, str) and value.startswith("'") and _needs_csv_escape(value[1:]):
                value = value[1:]
            record[key] = value
        flag = str(record["demo"]).strip().lower()
        if flag not in {"true", "false", "1", "0"}:
            raise ValueError(f"Row {index}: demo must be true or false.")
        record["demo"] = flag in {"true", "1"}
        if record["carbohydrate_pct"] in (None, ""):
            record["carbohydrate_pct"] = None
        try:
            item = Ingredient(**record)
        except ValueError as exc:
            raise ValueError(f"Row {index}: {exc}") from exc
        if item.ingredient_id in ids:
            raise ValueError(f"Row {index}: duplicate ingredient ID {item.ingredient_id}.")
        ids.add(item.ingredient_id)
        result.append(item)
    if not result:
        raise ValueError("No ingredient rows found.")
    return result
