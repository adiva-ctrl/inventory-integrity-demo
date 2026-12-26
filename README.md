# Two orders, one cap

A packing request succeeds, but the screen times out. The operator taps again. Should stock move twice?

I built this small SQLite example to show how I handle a lost response, a partial shortage and two people trying to use the last item. All records are fictional. This is independent of ABENA’s production code.

## Run it locally

Python 3.10+ with SQLite. No packages or accounts required.

```sh
python3 packing.py
python3 -m unittest -v
```

| Request | Receipt or error | Atomizers left | Caps left |
|---|---|---:|---:|
| Opening stock | — | 2 | 1 |
| A17 with K1 | A17, K1, R3 | 1 | 0 |
| A17 with K1 again | Same receipt | 1 | 0 |
| B20 with K2 | Shortage | 1 | 0 |

## Where the failure gets interesting

The code processes atomizers first. B20 can take an atomizer before it discovers the missing cap. A transaction rolls back the earlier deduction, its movement and the provisional receipt. Check the entire database before and after in [the rollback test](test_packing.py).

[The implementation](packing.py) acquires SQLite’s writer lock before checking receipts. A unique request key prevents reuse across orders. A unique order ID prevents a second pack under a fresh key. This assumes one bottle per order and fixed revision requirements. Split shipments would need a separate fulfillment ID.

SQLite serializes writers here. At higher volume I would measure lock waits and test row-level locking with a consistent SKU order on the target database. A successful database commit cannot prove that someone physically packed the bottle.

[Architecture](https://github.com/adiva-ctrl/abena-architecture) · [QA lab](https://github.com/adiva-ctrl/qa-engineering-lab) · [Product brief](https://github.com/adiva-ctrl/product-management-portfolio) · [Amber Rose McDowell](https://amberrose.online/)
