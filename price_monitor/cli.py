import argparse
import os
import sys

from .fetch import Fetcher
from .parser import parse_catalog
from .report import diff, export_csv, export_xlsx
from .storage import Storage


def run(args) -> int:
    store = Storage(args.db)
    fetcher = Fetcher(delay=args.delay)
    run_id = store.start_run()
    url, pages, errors = args.url, 0, 0
    while url and (args.max_pages is None or pages < args.max_pages):
        try:
            items, nxt = parse_catalog(fetcher.get(url), url)
        except (RuntimeError, PermissionError) as exc:
            print(f"ошибка: {exc}", file=sys.stderr)
            errors += 1
            break
        store.save_items(run_id, items)
        pages += 1
        print(f"страница {pages}: {len(items)} товаров")
        url = nxt
    if errors:
        print("прогон прерван, данные сохранены частично и не будут использованы для сравнения", file=sys.stderr)
        return 1
    store.finish_run(run_id)
    return 0


def report(args) -> int:
    store = Storage(args.db)
    runs = store.finished_runs()
    if not runs:
        print("нет завершённых прогонов", file=sys.stderr)
        return 1
    current = store.snapshot(runs[-1])
    changes = diff(store.snapshot(runs[-2]), current) if len(runs) > 1 else []
    os.makedirs(args.out, exist_ok=True)
    export_xlsx(os.path.join(args.out, "prices.xlsx"), current, changes)
    export_csv(os.path.join(args.out, "prices.csv"), current)
    print(f"товаров: {len(current)}, изменений относительно прошлого прогона: {len(changes)}")
    for c in changes[:20]:
        print(f"  {c.kind}: {c.title}: {c.old} -> {c.new}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="price_monitor", description="Мониторинг цен каталога с историей и выгрузкой в Excel")
    p.add_argument("--db", default="prices.db")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="собрать каталог")
    r.add_argument("url", nargs="?", default="https://books.toscrape.com/")
    r.add_argument("--max-pages", type=int)
    r.add_argument("--delay", type=float, default=0.5, help="пауза между запросами, сек")
    r.set_defaults(func=run)
    g = sub.add_parser("report", help="сравнить два последних прогона и выгрузить Excel и CSV")
    g.add_argument("--out", default="out")
    g.set_defaults(func=report)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
