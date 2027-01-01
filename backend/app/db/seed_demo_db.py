from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings

COUNTRIES = ["US", "CA", "UK", "DE", "IN", "AU", "JP", "FR"]
TIERS = ["free", "pro", "enterprise"]
CATEGORIES = ["compute", "storage", "networking", "ai_credits", "support"]
ORDER_STATUSES = ["pending", "paid", "shipped", "delivered", "refunded", "cancelled"]
PAYMENT_PROVIDERS = ["stripe", "adyen", "invoice"]
TICKET_CATEGORIES = ["billing", "technical", "refund", "account"]
TICKET_PRIORITIES = ["low", "medium", "high", "urgent"]
TICKET_STATUSES = ["open", "in_progress", "resolved", "closed"]


async def seed_demo_db() -> None:
    """Seed deterministic e-commerce/analytics data using DEMO_SQL_ADMIN_URL."""
    settings = get_settings()
    engine = create_async_engine(settings.DEMO_SQL_ADMIN_URL, echo=False)
    rng = random.Random(42)
    base_time = datetime(2026, 1, 1, tzinfo=UTC)

    async with engine.begin() as conn:
        count: int = int((await conn.execute(text("SELECT COUNT(*) FROM customers"))).scalar_one())
        if count > 0:
            print(f"Demo DB already seeded ({count} customers). Skipping.")
            await engine.dispose()
            return

        # 1. Seed 200 customers
        customers = [
            {
                "email": f"user{i}@example.com",
                "full_name": f"Customer {i}",
                "country": rng.choice(COUNTRIES),
                "tier": rng.choices(TIERS, weights=[0.6, 0.3, 0.1])[0],
                "created_at": base_time + timedelta(days=rng.randint(0, 300)),
            }
            for i in range(1, 201)
        ]
        await conn.execute(
            text(
                "INSERT INTO customers (email, full_name, country, tier, created_at) "
                "VALUES (:email, :full_name, :country, :tier, :created_at)"
            ),
            customers,
        )

        # 2. Seed 50 products
        products = [
            {
                "sku": f"SKU-{i:04d}",
                "name": f"Cloud Resource Pack {i}",
                "category": rng.choice(CATEGORIES),
                "unit_price_cents": rng.randint(500, 50000),
                "stock_qty": rng.randint(10, 500),
                "is_active": rng.random() > 0.1,
            }
            for i in range(1, 51)
        ]
        await conn.execute(
            text(
                "INSERT INTO products (sku, name, category, unit_price_cents, stock_qty, is_active) "
                "VALUES (:sku, :name, :category, :unit_price_cents, :stock_qty, :is_active)"
            ),
            products,
        )

        # 3. Seed 600 orders + order_items + payments
        orders: list[dict[str, Any]] = []
        for _i in range(1, 601):
            orders.append(
                {
                    "customer_id": rng.randint(1, 200),
                    "status": rng.choice(ORDER_STATUSES),
                    "total_cents": rng.randint(1000, 150000),
                    "currency": "USD",
                    "ordered_at": base_time + timedelta(days=rng.randint(0, 360)),
                }
            )
        await conn.execute(
            text(
                "INSERT INTO orders (customer_id, status, total_cents, currency, ordered_at) "
                "VALUES (:customer_id, :status, :total_cents, :currency, :ordered_at)"
            ),
            orders,
        )

        order_items = [
            {
                "order_id": oid,
                "product_id": rng.randint(1, 50),
                "quantity": rng.randint(1, 5),
                "unit_price_cents": rng.randint(500, 50000),
            }
            for oid in range(1, 601)
            for _ in range(rng.randint(1, 3))
        ]
        await conn.execute(
            text(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price_cents) "
                "VALUES (:order_id, :product_id, :quantity, :unit_price_cents)"
            ),
            order_items,
        )

        payments = [
            {
                "order_id": oid,
                "provider": rng.choice(PAYMENT_PROVIDERS),
                "status": "succeeded" if rng.random() > 0.08 else "failed",
                "amount_cents": orders[oid - 1]["total_cents"],
                "paid_at": orders[oid - 1]["ordered_at"] + timedelta(minutes=5),
            }
            for oid in range(1, 601)
        ]
        await conn.execute(
            text(
                "INSERT INTO payments (order_id, provider, status, amount_cents, paid_at) "
                "VALUES (:order_id, :provider, :status, :amount_cents, :paid_at)"
            ),
            payments,
        )

        # 4. Seed 150 support tickets
        tickets = [
            {
                "customer_id": rng.randint(1, 200),
                "order_id": rng.randint(1, 600) if rng.random() > 0.2 else None,
                "category": rng.choice(TICKET_CATEGORIES),
                "priority": rng.choice(TICKET_PRIORITIES),
                "status": rng.choice(TICKET_STATUSES),
                "subject": f"Support inquiry #{i}",
                "created_at": base_time + timedelta(days=rng.randint(0, 360)),
            }
            for i in range(1, 151)
        ]
        await conn.execute(
            text(
                "INSERT INTO support_tickets "
                "(customer_id, order_id, category, priority, status, subject, created_at) "
                "VALUES (:customer_id, :order_id, :category, :priority, :status, :subject, :created_at)"
            ),
            tickets,
        )

    await engine.dispose()
    print("Seeded demo DB: 200 customers, 50 products, 600 orders, 150 tickets.")


if __name__ == "__main__":
    asyncio.run(seed_demo_db())
