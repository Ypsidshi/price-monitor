"""Разбор HTML каталога. Для демо используется учебный сайт books.toscrape.com,
созданный специально для тренировки парсинга. Под другой сайт меняются только селекторы."""
import re
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


@dataclass
class Item:
    url: str
    title: str
    price: float
    currency: str
    in_stock: bool
    rating: int | None


def parse_price(text: str) -> tuple[float, str]:
    m = re.search(r"([^\d\s.,-]*)\s*([\d]+(?:[.,]\d+)?)", text.strip())
    if not m:
        raise ValueError(f"не удалось разобрать цену: {text!r}")
    return float(m.group(2).replace(",", ".")), (m.group(1) or "").strip()


def parse_catalog(html: str, page_url: str) -> tuple[list[Item], str | None]:
    """Возвращает товары страницы и ссылку на следующую страницу (или None)."""
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        price_tag = card.select_one(".price_color")
        if not link or not price_tag:
            continue  # битая карточка не должна ронять весь прогон
        price, currency = parse_price(price_tag.get_text())
        rating_cls = next((c for c in (card.select_one("p.star-rating") or {}).get("class", []) if c in RATINGS), None)
        stock = card.select_one(".availability")
        items.append(Item(
            url=urljoin(page_url, link.get("href", "")),
            title=link.get("title") or link.get_text(strip=True),
            price=price,
            currency=currency,
            in_stock="in stock" in (stock.get_text().lower() if stock else ""),
            rating=RATINGS.get(rating_cls),
        ))
    nxt = soup.select_one("li.next a")
    return items, (urljoin(page_url, nxt["href"]) if nxt else None)
