-- Прежние заказы сохраняют исходный порядок работы без онлайн-оплаты.
ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_required
    BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS payments (
    id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    shop_id TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    currency TEXT NOT NULL DEFAULT 'RUB' CHECK (currency = 'RUB'),
    idempotence_key UUID NOT NULL UNIQUE,
    return_url TEXT NOT NULL,
    provider_id UUID UNIQUE,
    status TEXT NOT NULL DEFAULT 'creating'
        CHECK (status IN ('creating', 'pending', 'succeeded', 'canceled')),
    confirmation_url TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    refund_key UUID UNIQUE,
    refund_id UUID UNIQUE,
    refund_status TEXT NOT NULL DEFAULT 'none'
        CHECK (refund_status IN ('none', 'creating', 'pending', 'succeeded', 'canceled')),
    refund_started_at TIMESTAMPTZ
);

-- Пока исход предыдущей попытки не определён, новый платёж не создаётся.
CREATE UNIQUE INDEX IF NOT EXISTS payments_one_open_order
    ON payments(order_id) WHERE status IN ('creating', 'pending', 'succeeded');

CREATE INDEX IF NOT EXISTS payments_order_history
    ON payments(order_id, created_at DESC);
