# Data integrity audit log

- NULL SPIKE: `customers.email` has 16.0% nulls (80/500)
- NULL SPIKE: `orders.amount` has 1.2% nulls (60/5000)
- BROKEN FK: `orders.product_id` -> products.product_id: 35 orphan rows (e.g. keys [777]). **Root-cause hint:** upstream load did not enforce referential integrity, or reference table is missing late-arriving records.
- BROKEN FK: `orders.customer_id` -> customers.customer_id: 90 orphan rows (e.g. keys [937, 929, 943, 959, 984]). **Root-cause hint:** upstream load did not enforce referential integrity, or reference table is missing late-arriving records.
- DUPLICATE KEY: `orders.order_id` has 25 duplicated values. **Root-cause hint:** re-run of an ingestion batch without idempotent upsert.
- RANGE: `orders.amount < 0` violated 20 times
