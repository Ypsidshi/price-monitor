import csv
from dataclasses import dataclass

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


@dataclass
class Change:
    kind: str  # price | new | removed | stock
    url: str
    title: str
    old: object
    new: object


def diff(old: dict, new: dict) -> list[Change]:
    changes = []
    for url, row in new.items():
        prev = old.get(url)
        if prev is None:
            changes.append(Change("new", url, row["title"], None, row["price"]))
            continue
        if abs(prev["price"] - row["price"]) > 1e-9:
            changes.append(Change("price", url, row["title"], prev["price"], row["price"]))
        if prev["in_stock"] != row["in_stock"]:
            changes.append(Change("stock", url, row["title"], bool(prev["in_stock"]), bool(row["in_stock"])))
    for url, row in old.items():
        if url not in new:
            changes.append(Change("removed", url, row["title"], row["price"], None))
    return changes


def export_xlsx(path: str, current: dict, changes: list[Change]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Текущие цены"
    ws.append(["Название", "Цена", "Валюта", "В наличии", "Рейтинг", "Ссылка"])
    for r in current.values():
        ws.append([r["title"], r["price"], r["currency"], "да" if r["in_stock"] else "нет", r["rating"], r["url"]])
    ws2 = wb.create_sheet("Изменения")
    ws2.append(["Тип", "Название", "Было", "Стало", "Ссылка"])
    labels = {"price": "цена", "new": "новый", "removed": "удалён", "stock": "наличие"}
    for c in changes:
        ws2.append([labels[c.kind], c.title, c.old, c.new, c.url])
    for sheet in (ws, ws2):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for i, col in enumerate(sheet.columns, 1):
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 60)
    wb.save(path)


def export_csv(path: str, current: dict) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["title", "price", "currency", "in_stock", "rating", "url"])
        for r in current.values():
            w.writerow([r["title"], r["price"], r["currency"], int(r["in_stock"]), r["rating"], r["url"]])
