"""Idempotent PricePilot AI catalog enrichment & demo offer seed helper.

- NEVER deletes or overwrites existing products or valid Cloudinary image URLs.
- Ensures the 4 platform records (Amazon, Flipkart, Meesho, Myntra) exist.
- Ensures each existing product has baseline `price_history` and clearly-labeled
  demo merchant offers (if it does not already have verified offers).

Usage (from backend/):
    python scripts/seed_pricepilot.py
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app  # noqa: E402
from app.comparison import get_price_history_summary  # noqa: E402
from app.db import get_db  # noqa: E402
from app.platforms import ensure_default_merchants, sync_offers_for_product  # noqa: E402


def main():
    app = create_app()
    with app.app_context():
        db = get_db()
        ensure_default_merchants(db)
        products = list(db.products.find({}))
        for doc in products:
            sync_offers_for_product(db, doc, app.config, only_missing=True)
            get_price_history_summary(db, doc)
        print(f"PricePilot AI enrichment complete across {len(products)} existing products.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
