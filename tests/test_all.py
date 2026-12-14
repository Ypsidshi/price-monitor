import httpx
import pytest

from price_monitor.fetch import Fetcher
from price_monitor.parser import Item, parse_catalog, parse_price
from price_monitor.report import diff, export_csv, export_xlsx
from price_monitor.storage import Storage

PAGE = """
<html><body>
<article class="product_pod">
  <p class="star-rating Three"></p>
  <h3><a href="catalogue/a-light-in-the-attic_1000/index.html" title="A Light in the Attic">A Light in ...</a></h3>
  <p class="price_color">£51.77</p><p class="availability"> In stock </p>
</article>
<article class="product_pod">
  <p class="star-rating Five"></p>
  <h3><a href="catalogue/tipping_999/index.html" title="Tipping the Velvet">Tipping ...</a></h3>
  <p class="price_color">£53.74</p><p class="availability"> Out of stock </p>
</article>
<article class="product_pod"><h3>битая карточка без цены</h3></article>
<ul><li class="next"><a href="page-2.html">next</a></li></ul>
</body></html>"""


def test_parse_price_variants():
    assert parse_price("£51.77") == (51.77, "£")
    assert parse_price("1 299,50 ₽".replace(" ", "")) == (1299.5, "")
    with pytest.raises(ValueError):
        parse_price("цена по запросу")


def test_parse_catalog():
    items, nxt = parse_catalog(PAGE, "https://x.test/catalogue/page-1.html")
    assert [i.title for i in items] == ["A Light in the Attic", "Tipping the Velvet"]
    assert items[0].price == 51.77 and items[0].in_stock and items[0].rating == 3
    assert not items[1].in_stock and items[1].rating == 5
    assert nxt == "https://x.test/catalogue/page-2.html"
    assert items[0].url == "https://x.test/catalogue/catalogue/a-light-in-the-attic_1000/index.html"


def _row(url, price, stock=True):
    return {"url": url, "title": url, "price": price, "currency": "£", "in_stock": int(stock), "rating": 3}


def test_diff():
    old = {"a": _row("a", 10), "b": _row("b", 20), "c": _row("c", 5)}
    new = {"a": _row("a", 12), "b": _row("b", 20, stock=False), "d": _row("d", 7)}
    kinds = {(c.kind, c.url) for c in diff(old, new)}
    assert kinds == {("price", "a"), ("stock", "b"), ("new", "d"), ("removed", "c")}


def test_storage_and_exports(tmp_path):
    st = Storage(str(tmp_path / "t.db"))
    r1 = st.start_run(); st.save_items(r1, [Item("u1", "T1", 10.0, "£", True, 4)]); st.finish_run(r1)
    r2 = st.start_run(); st.save_items(r2, [Item("u1", "T1", 11.0, "£", True, 4)])  # не завершён
    assert st.finished_runs() == [r1]
    r3 = st.start_run(); st.save_items(r3, [Item("u1", "T1", 11.0, "£", True, 4)]); st.finish_run(r3)
    runs = st.finished_runs()
    ch = diff(st.snapshot(runs[-2]), st.snapshot(runs[-1]))
    assert [(c.kind, c.old, c.new) for c in ch] == [("price", 10.0, 11.0)]
    export_xlsx(str(tmp_path / "o.xlsx"), st.snapshot(runs[-1]), ch)
    export_csv(str(tmp_path / "o.csv"), st.snapshot(runs[-1]))
    from openpyxl import load_workbook
    wb = load_workbook(tmp_path / "o.xlsx")
    assert wb.sheetnames == ["Текущие цены", "Изменения"] and wb["Изменения"]["C2"].value == 10.0


def test_fetcher_retries_and_robots(monkeypatch):
    calls = {"n": 0}

    def handler(req: httpx.Request):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/")
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, text="ok")

    f = Fetcher(delay=0, retries=4, client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr("price_monitor.fetch.time.sleep", lambda s: None)  # не ждём в тесте
    assert f.get("https://x.test/page") == "ok" and calls["n"] == 3
    with pytest.raises(PermissionError):
        f.get("https://x.test/private/secret")
