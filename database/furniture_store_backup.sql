--
-- PostgreSQL database dump
--


-- Dumped from database version 17.6
-- Dumped by pg_dump version 17.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

ALTER TABLE IF EXISTS ONLY public.product_variants DROP CONSTRAINT IF EXISTS product_variants_product_id_fkey;
ALTER TABLE IF EXISTS ONLY public.points_ledger DROP CONSTRAINT IF EXISTS points_ledger_user_id_fkey;
ALTER TABLE IF EXISTS ONLY public.points_ledger DROP CONSTRAINT IF EXISTS points_ledger_order_id_fkey;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_order_id_fkey;
ALTER TABLE IF EXISTS ONLY public.orders DROP CONSTRAINT IF EXISTS orders_user_id_fkey;
ALTER TABLE IF EXISTS ONLY public.order_items DROP CONSTRAINT IF EXISTS order_items_variant_id_fkey;
ALTER TABLE IF EXISTS ONLY public.order_items DROP CONSTRAINT IF EXISTS order_items_order_id_fkey;
ALTER TABLE IF EXISTS ONLY public.guest_carts DROP CONSTRAINT IF EXISTS guest_carts_merged_user_id_fkey;
ALTER TABLE IF EXISTS ONLY public.guest_cart_items DROP CONSTRAINT IF EXISTS guest_cart_items_variant_id_fkey;
ALTER TABLE IF EXISTS ONLY public.guest_cart_items DROP CONSTRAINT IF EXISTS guest_cart_items_cart_id_fkey;
ALTER TABLE IF EXISTS ONLY public.cart_items DROP CONSTRAINT IF EXISTS cart_items_variant_id_fkey;
ALTER TABLE IF EXISTS ONLY public.cart_items DROP CONSTRAINT IF EXISTS cart_items_user_id_fkey;
DROP TRIGGER IF EXISTS product_cache_version ON public.products;
DROP INDEX IF EXISTS public.payments_order_history;
DROP INDEX IF EXISTS public.payments_one_open_order;
DROP INDEX IF EXISTS public.guest_carts_expiry;
DROP INDEX IF EXISTS public.admin_session_expiry;
DROP INDEX IF EXISTS public.admin_challenge_expiry;
ALTER TABLE IF EXISTS ONLY public.users DROP CONSTRAINT IF EXISTS users_pkey;
ALTER TABLE IF EXISTS ONLY public.users DROP CONSTRAINT IF EXISTS users_phone_key;
ALTER TABLE IF EXISTS ONLY public.products DROP CONSTRAINT IF EXISTS products_pkey;
ALTER TABLE IF EXISTS ONLY public.products DROP CONSTRAINT IF EXISTS products_model_key;
ALTER TABLE IF EXISTS ONLY public.product_variants DROP CONSTRAINT IF EXISTS product_variants_product_id_variant_name_key;
ALTER TABLE IF EXISTS ONLY public.product_variants DROP CONSTRAINT IF EXISTS product_variants_pkey;
ALTER TABLE IF EXISTS ONLY public.points_ledger DROP CONSTRAINT IF EXISTS points_ledger_pkey;
ALTER TABLE IF EXISTS ONLY public.points_ledger DROP CONSTRAINT IF EXISTS points_ledger_order_id_kind_key;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_refund_key_key;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_refund_id_key;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_provider_id_key;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_pkey;
ALTER TABLE IF EXISTS ONLY public.payments DROP CONSTRAINT IF EXISTS payments_idempotence_key_key;
ALTER TABLE IF EXISTS ONLY public.orders DROP CONSTRAINT IF EXISTS orders_pkey;
ALTER TABLE IF EXISTS ONLY public.orders DROP CONSTRAINT IF EXISTS orders_checkout_token_key;
ALTER TABLE IF EXISTS ONLY public.order_items DROP CONSTRAINT IF EXISTS order_items_pkey;
ALTER TABLE IF EXISTS ONLY public.order_items DROP CONSTRAINT IF EXISTS order_items_order_id_variant_id_key;
ALTER TABLE IF EXISTS ONLY public.guest_carts DROP CONSTRAINT IF EXISTS guest_carts_pkey;
ALTER TABLE IF EXISTS ONLY public.guest_cart_items DROP CONSTRAINT IF EXISTS guest_cart_items_pkey;
ALTER TABLE IF EXISTS ONLY public.cart_items DROP CONSTRAINT IF EXISTS cart_items_pkey;
ALTER TABLE IF EXISTS ONLY public.admin_sessions DROP CONSTRAINT IF EXISTS admin_sessions_pkey;
ALTER TABLE IF EXISTS ONLY public.admin_login_challenges DROP CONSTRAINT IF EXISTS admin_login_challenges_pkey;
ALTER TABLE IF EXISTS ONLY public.admin_auth_state DROP CONSTRAINT IF EXISTS admin_auth_state_pkey;
DROP TABLE IF EXISTS public.users;
DROP TABLE IF EXISTS public.products;
DROP TABLE IF EXISTS public.product_variants;
DROP TABLE IF EXISTS public.points_ledger;
DROP TABLE IF EXISTS public.payments;
DROP TABLE IF EXISTS public.orders;
DROP TABLE IF EXISTS public.order_items;
DROP TABLE IF EXISTS public.guest_carts;
DROP TABLE IF EXISTS public.guest_cart_items;
DROP TABLE IF EXISTS public.cart_items;
DROP TABLE IF EXISTS public.admin_sessions;
DROP TABLE IF EXISTS public.admin_login_challenges;
DROP TABLE IF EXISTS public.admin_auth_state;
DROP FUNCTION IF EXISTS public.advance_product_cache_version();
--
-- Name: advance_product_cache_version(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.advance_product_cache_version() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF ROW(NEW.name, NEW.name_en, NEW.model, NEW.brand,
           NEW.category, NEW.category_en,
           NEW.description, NEW.description_en, NEW.photo,
           NEW.is_active)
       IS DISTINCT FROM
       ROW(OLD.name, OLD.name_en, OLD.model, OLD.brand,
           OLD.category, OLD.category_en,
           OLD.description, OLD.description_en, OLD.photo,
           OLD.is_active) THEN
        NEW.cache_version := OLD.cache_version + 1;
    ELSE
        NEW.cache_version := OLD.cache_version;
    END IF;
    RETURN NEW;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_auth_state; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_auth_state (
    id smallint NOT NULL,
    credential_fingerprint text NOT NULL,
    failures integer DEFAULT 0 NOT NULL,
    window_started bigint DEFAULT 0 NOT NULL,
    blocked_until bigint DEFAULT 0 NOT NULL,
    CONSTRAINT admin_auth_state_failures_check CHECK ((failures >= 0)),
    CONSTRAINT admin_auth_state_id_check CHECK ((id = 1))
);


--
-- Name: admin_login_challenges; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_login_challenges (
    token_hash text NOT NULL,
    credential_fingerprint text NOT NULL,
    code_hash text NOT NULL,
    expires_at bigint NOT NULL
);


--
-- Name: admin_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_sessions (
    token_hash text NOT NULL,
    credential_fingerprint text NOT NULL,
    expires_at bigint NOT NULL
);


--
-- Name: cart_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.cart_items (
    user_id bigint NOT NULL,
    variant_id bigint NOT NULL,
    quantity integer NOT NULL,
    CONSTRAINT cart_items_quantity_check CHECK (((quantity >= 1) AND (quantity <= 99)))
);


--
-- Name: guest_cart_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.guest_cart_items (
    cart_id text NOT NULL,
    variant_id bigint NOT NULL,
    quantity integer NOT NULL,
    CONSTRAINT guest_cart_items_quantity_check CHECK (((quantity >= 1) AND (quantity <= 99)))
);


--
-- Name: guest_carts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.guest_carts (
    id text NOT NULL,
    expires_at timestamp with time zone DEFAULT (CURRENT_TIMESTAMP + '08:00:00'::interval) NOT NULL,
    merged_user_id bigint,
    CONSTRAINT guest_carts_id_check CHECK ((length(id) = 43))
);


--
-- Name: order_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.order_items (
    id bigint NOT NULL,
    order_id bigint NOT NULL,
    variant_id bigint NOT NULL,
    name text NOT NULL,
    name_en text DEFAULT ''::text NOT NULL,
    model text NOT NULL,
    variant_name text NOT NULL,
    variant_name_en text DEFAULT ''::text NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(12,2) NOT NULL,
    photo text DEFAULT '/static/products/hero-furniture.png'::text NOT NULL,
    CONSTRAINT order_items_quantity_check CHECK (((quantity >= 1) AND (quantity <= 99))),
    CONSTRAINT order_items_unit_price_check CHECK ((unit_price > (0)::numeric))
);


--
-- Name: order_items_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.order_items ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.order_items_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: orders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.orders (
    id bigint NOT NULL,
    user_id bigint NOT NULL,
    checkout_token text NOT NULL,
    payment_required boolean DEFAULT false NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    status text DEFAULT 'new'::text NOT NULL,
    recipient_name text NOT NULL,
    address text NOT NULL,
    subtotal numeric(12,2) NOT NULL,
    points_spent integer NOT NULL,
    total numeric(12,2) NOT NULL,
    points_earned integer DEFAULT 0 NOT NULL,
    CONSTRAINT orders_check CHECK ((total = (subtotal - (points_spent)::numeric))),
    CONSTRAINT orders_points_earned_check CHECK ((points_earned >= 0)),
    CONSTRAINT orders_points_spent_check CHECK ((points_spent >= 0)),
    CONSTRAINT orders_status_check CHECK ((status = ANY (ARRAY['new'::text, 'accepted'::text, 'rejected'::text, 'completed'::text, 'cancelled'::text]))),
    CONSTRAINT orders_subtotal_check CHECK ((subtotal > (0)::numeric)),
    CONSTRAINT orders_total_check CHECK ((total > (0)::numeric))
);


--
-- Name: orders_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.orders ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.orders_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: payments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.payments (
    id uuid NOT NULL,
    order_id bigint NOT NULL,
    shop_id text NOT NULL,
    amount numeric(12,2) NOT NULL,
    currency text DEFAULT 'RUB'::text NOT NULL,
    idempotence_key uuid NOT NULL,
    return_url text NOT NULL,
    provider_id uuid,
    status text DEFAULT 'creating'::text NOT NULL,
    confirmation_url text DEFAULT ''::text NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    refund_key uuid,
    refund_id uuid,
    refund_status text DEFAULT 'none'::text NOT NULL,
    refund_started_at timestamp with time zone,
    CONSTRAINT payments_amount_check CHECK ((amount > (0)::numeric)),
    CONSTRAINT payments_currency_check CHECK ((currency = 'RUB'::text)),
    CONSTRAINT payments_refund_status_check CHECK ((refund_status = ANY (ARRAY['none'::text, 'creating'::text, 'pending'::text, 'succeeded'::text, 'canceled'::text]))),
    CONSTRAINT payments_status_check CHECK ((status = ANY (ARRAY['creating'::text, 'pending'::text, 'succeeded'::text, 'canceled'::text])))
);


--
-- Name: points_ledger; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.points_ledger (
    id bigint NOT NULL,
    user_id bigint NOT NULL,
    order_id bigint NOT NULL,
    kind text NOT NULL,
    amount integer NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT points_ledger_amount_check CHECK ((amount <> 0)),
    CONSTRAINT points_ledger_kind_check CHECK ((kind = ANY (ARRAY['spend'::text, 'refund'::text, 'earn'::text])))
);


--
-- Name: points_ledger_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.points_ledger ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.points_ledger_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: product_variants; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.product_variants (
    id bigint NOT NULL,
    product_id bigint NOT NULL,
    variant_name text NOT NULL,
    variant_name_en text DEFAULT ''::text NOT NULL,
    stock integer DEFAULT 0 NOT NULL,
    price numeric(12,2),
    photo text,
    CONSTRAINT product_variants_price_check CHECK ((price > (0)::numeric)),
    CONSTRAINT product_variants_stock_check CHECK ((stock >= 0)),
    CONSTRAINT product_variants_variant_name_check CHECK ((btrim(variant_name) <> ''::text))
);


--
-- Name: product_variants_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.product_variants ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.product_variants_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: products; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.products (
    id bigint NOT NULL,
    name text NOT NULL,
    name_en text DEFAULT ''::text NOT NULL,
    model text NOT NULL,
    brand text NOT NULL,
    category text DEFAULT 'Мебель'::text NOT NULL,
    category_en text DEFAULT 'Furniture'::text NOT NULL,
    description text NOT NULL,
    description_en text DEFAULT ''::text NOT NULL,
    price numeric(12,2) NOT NULL,
    photo text DEFAULT '/static/products/hero-furniture.png'::text NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    cache_version bigint DEFAULT 1 NOT NULL,
    CONSTRAINT products_price_check CHECK ((price > (0)::numeric))
);


--
-- Name: products_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.products ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.products_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id bigint NOT NULL,
    phone text NOT NULL,
    points_balance integer DEFAULT 0 NOT NULL,
    CONSTRAINT users_points_balance_check CHECK ((points_balance >= 0))
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.users ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: cart_items; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: order_items; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (12, 12, 5, 'Диван «Сканди Лофт»', 'Scandi Loft Sofa', 'KS-02', '240×100 см, графитовая рогожка', '240×100 cm, graphite weave', 1, 49990.00, '/static/products/ks-02-sofa.png');
INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (13, 12, 26, 'Журнальный столик «Красный акцент» (Макаров Роман Олегович)', 'Red Accent Coffee Table (Makarov Roman Olegovich)', 'KS-06', '90×55 см, рубиновый лак / дуб', '90×55 cm, ruby lacquer / oak', 2, 11900.00, '/static/products/ks-06-coffee-table.png');
INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (15, 14, 27, 'Журнальный столик «Красный акцент» (Макаров Роман Олегович)', 'Red Accent Coffee Table (Makarov Roman Olegovich)', 'KS-06', '110×60 см, матовый бордо / орех', '110×60 cm, matte burgundy / walnut', 1, 13400.00, '/static/products/ks-06-coffee-table.png');
INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (16, 15, 11, 'Комод «Берген»', 'Bergen Sideboard', 'KS-05', '180×45×82 см, тёмный орех', '180×45×82 cm, dark walnut', 1, 36900.00, '/static/products/ks-05-sideboard.png');
INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (25, 24, 26, 'Журнальный столик «Красный акцент» (Макаров Роман Олегович)', 'Red Accent Coffee Table (Makarov Roman Olegovich)', 'KS-06', '90×55 см, рубиновый лак / дуб', '90×55 cm, ruby lacquer / oak', 1, 11900.00, '/static/products/ks-06-coffee-table.png');
INSERT INTO public.order_items OVERRIDING SYSTEM VALUE VALUES (26, 25, 26, 'Журнальный столик «Красный акцент» (Макаров Роман Олегович)', 'Red Accent Coffee Table (Makarov Roman Olegovich)', 'KS-06', '90×55 см, рубиновый лак / дуб', '90×55 cm, ruby lacquer / oak', 1, 11900.00, '/static/products/ks-06-coffee-table.png');


--
-- Data for Name: orders; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.orders OVERRIDING SYSTEM VALUE VALUES (15, 12, 'yx5CNJIKxNsgUku3U5-1TkkRyr01C8_L', false, '2026-11-29 15:07:33.403538+03', 'completed', 'Роман', 'Самовывоз со склада', 36900.00, 4359, 32541.00, 1627);
INSERT INTO public.orders OVERRIDING SYSTEM VALUE VALUES (12, 12, '5bxLlVFyu93skZeHv9Twqo3jbqweZTxb', false, '2026-11-29 14:58:30.034235+03', 'completed', 'Роман Макаров', 'Нижний Новгород, ул. Пушкина, д. 52 кв 52', 73790.00, 0, 73790.00, 3689);
INSERT INTO public.orders OVERRIDING SYSTEM VALUE VALUES (14, 12, 'kkeXMyKxmcHHgcjQqJqzuRXK6D78qiNx', false, '2026-11-29 15:05:38.309267+03', 'completed', 'Роман Макаров', 'Нижний Новгород, ул Пушкина д.52 кв 58', 13400.00, 0, 13400.00, 670);
INSERT INTO public.orders OVERRIDING SYSTEM VALUE VALUES (24, 12, '7V4RzTbhy8ueor0TrhSzC1FwWTKTQT6E', false, '2026-11-29 21:15:42.619175+03', 'completed', 'Роман', 'Самовывоз', 11900.00, 1627, 10273.00, 513);
INSERT INTO public.orders OVERRIDING SYSTEM VALUE VALUES (25, 12, 'Ndf2a1dL1uHWnsI8vDcfeyuyJAUKBPC0', false, '2026-11-29 21:18:02.334982+03', 'rejected', 'Роман', 'Самовывоз', 11900.00, 0, 11900.00, 0);


--
-- Data for Name: payments; Type: TABLE DATA; Schema: public; Owner: -
--



--
-- Data for Name: points_ledger; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (23, 12, 12, 'earn', 3689, '2026-11-29 14:59:08.645834+03');
INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (26, 12, 14, 'earn', 670, '2026-11-29 15:05:55.913801+03');
INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (27, 12, 15, 'spend', -4359, '2026-11-29 15:07:33.403538+03');
INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (28, 12, 15, 'earn', 1627, '2026-11-29 15:07:46.460266+03');
INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (45, 12, 24, 'spend', -1627, '2026-11-29 21:15:42.619175+03');
INSERT INTO public.points_ledger OVERRIDING SYSTEM VALUE VALUES (46, 12, 24, 'earn', 513, '2026-11-29 21:16:06.386375+03');


--
-- Data for Name: product_variants; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (11, 5, '180×45×82 см, тёмный орех', '180×45×82 cm, dark walnut', 1, 36900.00, '/static/products/ks-05-sideboard.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (1, 1, 'Алый велюр / Бук', 'Scarlet velvet / Beech', 12, NULL, '/static/products/ks-01-chair.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (2, 1, 'Терракота / Орех', 'Terracotta / Walnut', 7, 9490.00, '/static/products/ks-01-chair-terracotta.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (3, 1, 'Графит / Дуб', 'Graphite / Oak', 5, 9490.00, '/static/products/ks-01-chair-graphite.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (4, 2, '210×95 см, шалфейный велюр', '210×95 cm, sage velvet', 4, NULL, '/static/products/ks-02-sofa.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (5, 2, '240×100 см, графитовая рогожка', '240×100 cm, graphite weave', 2, 49990.00, '/static/products/ks-02-sofa-graphite.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (6, 3, '160×90 см, натуральный дуб', '160×90 cm, natural oak', 6, NULL, '/static/products/ks-03-table.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (7, 3, '200×100 см, выбеленный дуб', '200×100 cm, whitewashed oak', 3, 33900.00, '/static/products/ks-03-table-bleached.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (8, 4, 'Бордовый бархат', 'Burgundy velvet', 8, NULL, '/static/products/ks-04-armchair.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (9, 4, 'Тёплый беж / Бук', 'Warm beige / Beech', 4, NULL, '/static/products/ks-04-armchair-beige.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (24, 5, '150×45×82 см, дуб сонома', '150×45×82 cm, sonoma oak', 5, NULL, '/static/products/ks-05-sideboard-sonoma.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (27, 8, '110×60 см, матовый бордо / орех', '110×60 cm, matte burgundy / walnut', 3, 13400.00, '/static/products/ks-06-coffee-table-bordo.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (28, 9, '120×35×180 см, дуб / чёрный металл', '120×35×180 cm, oak / black steel', 5, NULL, '/static/products/ks-07-shelf.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (29, 9, '150×35×180 см, орех / чёрный металл', '150×35×180 cm, walnut / black steel', 3, 21900.00, '/static/products/ks-07-shelf-walnut.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (26, 8, '90×55 см, рубиновый лак / дуб', '90×55 cm, ruby lacquer / oak', 3, NULL, '/static/products/ks-06-coffee-table.png');
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (52, 32, 'Кармин / Орех и латунь', 'Кармин / Орех и латунь', 6, NULL, NULL);
INSERT INTO public.product_variants OVERRIDING SYSTEM VALUE VALUES (53, 32, 'Матовый графит / Светлый дуб', 'Matte graphite / Light oak', 4, 7490.00, '/static/uploads/9dec32ad056e48b0a0e71c05a9e8ba44.webp');


--
-- Data for Name: products; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (1, 'Дизайнерский стул «Алый акцент»', 'Scarlet Accent Chair', 'KS-01', 'Красный стул · Макаров Роман Олегович', 'Стулья', 'Chairs', 'Фирменный стул из коллекции Макарова Романа Олеговича: мягкий велюр и массив бука.', 'Signature velvet chair from Makarov Roman Olegovich collection with solid beechwood legs.', 8990.00, '/static/products/ks-01-chair.png', true, 2);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (2, 'Диван «Сканди Лофт»', 'Scandi Loft Sofa', 'KS-02', 'Nordic Wood · Макаров Роман Олегович', 'Диваны', 'Sofas', 'Трёхместный раскладной диван (подборка Макарова Романа Олеговича) со съёмными чехлами.', 'Three-seater sleeper sofa curated by Makarov Roman Olegovich with removable covers.', 44990.00, '/static/products/ks-02-sofa.png', true, 2);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (3, 'Обеденный стол «Осло»', 'Oslo Dining Table', 'KS-03', 'Nordic Wood · Макаров Роман Олегович', 'Столы', 'Tables', 'Столешница из цельноламельного дуба на стальном каркасе. Автор проекта: Макаров Роман Олегович.', 'Solid oak dining table on steel legs. Project catalog by Makarov Roman Olegovich.', 28900.00, '/static/products/ks-03-table.png', true, 2);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (4, 'Кресло для отдыха «Венеция»', 'Venice Lounge Armchair', 'KS-04', 'Красный стул · Макаров Роман Олегович', 'Кресла', 'Armchairs', 'Мягкое кресло для гостиной из коллекции Макарова Романа Олеговича (гр. 3524П1ИН1).', 'Deep lounge armchair from Makarov Roman Olegovich collection (group 3524П1ИН1).', 21500.00, '/static/products/ks-04-armchair.png', true, 2);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (5, 'Комод «Берген»', 'Bergen Sideboard', 'KS-05', 'Loft Studio · Макаров Роман Олегович', 'Шкафы и комоды', 'Storage', 'Вместительный комод с доводчиками. Позиция каталога: Макаров Роман Олегович.', 'Spacious sideboard with soft-close hinges. Catalog item by Makarov Roman Olegovich.', 32400.00, '/static/products/ks-05-sideboard.png', true, 2);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (8, 'Журнальный столик «Красный акцент» (Макаров Роман Олегович)', 'Red Accent Coffee Table (Makarov Roman Olegovich)', 'KS-06', 'Красный стул · Макаров Роман Олегович', 'Столы', 'Tables', 'Компактный журнальный столик с нижней полкой из дуба, серия Макарова Романа Олеговича.', 'Compact coffee table with lower oak shelf, Makarov Roman Olegovich series.', 11900.00, '/static/products/ks-06-coffee-table.png', true, 1);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (9, 'Стеллаж «Геометрия Лофт» (Макаров Роман Олегович)', 'Geometry Loft Bookcase (Makarov Roman Olegovich)', 'KS-07', 'Loft Studio · Макаров Роман Олегович', 'Шкафы и комоды', 'Storage', 'Открытый стеллаж на металлической раме для гостиной и кабинета. Автор: Макаров Роман Олегович.', 'Open metal-frame bookcase for living room and study by Makarov Roman Olegovich.', 18700.00, '/static/products/ks-07-shelf.png', true, 1);
INSERT INTO public.products OVERRIDING SYSTEM VALUE VALUES (32, 'Настольная лампа «Рубин» (Макаров Роман Олегович)', 'Rubin Table Lamp (Makarov Roman)', 'KS-08', 'Красный стул · Макаров Роман Олегович', 'Освещение', 'Lighting', 'Дизайнерская настольная лампа с тканевым абажуром, стойкой из массива дерева и мягким тёплым свечением. Автор проекта: Макаров Роман Олегович.', 'Designer table lamp with a fabric shade, solid wood stem and warm ambient glow. Project by Makarov Roman.', 6990.00, '/static/uploads/3f8d6487646c4eb7b95f4e97cc37e2eb.webp', true, 1);


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.users OVERRIDING SYSTEM VALUE VALUES (12, '+79001234567', 513);


--
-- Name: order_items_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.order_items_id_seq', 33, true);


--
-- Name: orders_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.orders_id_seq', 32, true);


--
-- Name: points_ledger_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.points_ledger_id_seq', 60, true);


--
-- Name: product_variants_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.product_variants_id_seq', 56, true);


--
-- Name: products_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.products_id_seq', 35, true);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.users_id_seq', 34, true);


--
-- Name: admin_auth_state admin_auth_state_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_auth_state
    ADD CONSTRAINT admin_auth_state_pkey PRIMARY KEY (id);


--
-- Name: admin_login_challenges admin_login_challenges_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_login_challenges
    ADD CONSTRAINT admin_login_challenges_pkey PRIMARY KEY (token_hash);


--
-- Name: admin_sessions admin_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_sessions
    ADD CONSTRAINT admin_sessions_pkey PRIMARY KEY (token_hash);


--
-- Name: cart_items cart_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cart_items
    ADD CONSTRAINT cart_items_pkey PRIMARY KEY (user_id, variant_id);


--
-- Name: guest_cart_items guest_cart_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.guest_cart_items
    ADD CONSTRAINT guest_cart_items_pkey PRIMARY KEY (cart_id, variant_id);


--
-- Name: guest_carts guest_carts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.guest_carts
    ADD CONSTRAINT guest_carts_pkey PRIMARY KEY (id);


--
-- Name: order_items order_items_order_id_variant_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_order_id_variant_id_key UNIQUE (order_id, variant_id);


--
-- Name: order_items order_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_pkey PRIMARY KEY (id);


--
-- Name: orders orders_checkout_token_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_checkout_token_key UNIQUE (checkout_token);


--
-- Name: orders orders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_pkey PRIMARY KEY (id);


--
-- Name: payments payments_idempotence_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_idempotence_key_key UNIQUE (idempotence_key);


--
-- Name: payments payments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_pkey PRIMARY KEY (id);


--
-- Name: payments payments_provider_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_provider_id_key UNIQUE (provider_id);


--
-- Name: payments payments_refund_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_refund_id_key UNIQUE (refund_id);


--
-- Name: payments payments_refund_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_refund_key_key UNIQUE (refund_key);


--
-- Name: points_ledger points_ledger_order_id_kind_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.points_ledger
    ADD CONSTRAINT points_ledger_order_id_kind_key UNIQUE (order_id, kind);


--
-- Name: points_ledger points_ledger_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.points_ledger
    ADD CONSTRAINT points_ledger_pkey PRIMARY KEY (id);


--
-- Name: product_variants product_variants_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_variants
    ADD CONSTRAINT product_variants_pkey PRIMARY KEY (id);


--
-- Name: product_variants product_variants_product_id_variant_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_variants
    ADD CONSTRAINT product_variants_product_id_variant_name_key UNIQUE (product_id, variant_name);


--
-- Name: products products_model_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.products
    ADD CONSTRAINT products_model_key UNIQUE (model);


--
-- Name: products products_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.products
    ADD CONSTRAINT products_pkey PRIMARY KEY (id);


--
-- Name: users users_phone_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_phone_key UNIQUE (phone);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: admin_challenge_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX admin_challenge_expiry ON public.admin_login_challenges USING btree (expires_at);


--
-- Name: admin_session_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX admin_session_expiry ON public.admin_sessions USING btree (expires_at);


--
-- Name: guest_carts_expiry; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX guest_carts_expiry ON public.guest_carts USING btree (expires_at);


--
-- Name: payments_one_open_order; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX payments_one_open_order ON public.payments USING btree (order_id) WHERE (status = ANY (ARRAY['creating'::text, 'pending'::text, 'succeeded'::text]));


--
-- Name: payments_order_history; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX payments_order_history ON public.payments USING btree (order_id, created_at DESC);


--
-- Name: products product_cache_version; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER product_cache_version BEFORE UPDATE ON public.products FOR EACH ROW EXECUTE FUNCTION public.advance_product_cache_version();


--
-- Name: cart_items cart_items_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cart_items
    ADD CONSTRAINT cart_items_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: cart_items cart_items_variant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cart_items
    ADD CONSTRAINT cart_items_variant_id_fkey FOREIGN KEY (variant_id) REFERENCES public.product_variants(id) ON DELETE CASCADE;


--
-- Name: guest_cart_items guest_cart_items_cart_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.guest_cart_items
    ADD CONSTRAINT guest_cart_items_cart_id_fkey FOREIGN KEY (cart_id) REFERENCES public.guest_carts(id) ON DELETE CASCADE;


--
-- Name: guest_cart_items guest_cart_items_variant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.guest_cart_items
    ADD CONSTRAINT guest_cart_items_variant_id_fkey FOREIGN KEY (variant_id) REFERENCES public.product_variants(id) ON DELETE CASCADE;


--
-- Name: guest_carts guest_carts_merged_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.guest_carts
    ADD CONSTRAINT guest_carts_merged_user_id_fkey FOREIGN KEY (merged_user_id) REFERENCES public.users(id);


--
-- Name: order_items order_items_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_order_id_fkey FOREIGN KEY (order_id) REFERENCES public.orders(id);


--
-- Name: order_items order_items_variant_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.order_items
    ADD CONSTRAINT order_items_variant_id_fkey FOREIGN KEY (variant_id) REFERENCES public.product_variants(id);


--
-- Name: orders orders_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: payments payments_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.payments
    ADD CONSTRAINT payments_order_id_fkey FOREIGN KEY (order_id) REFERENCES public.orders(id);


--
-- Name: points_ledger points_ledger_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.points_ledger
    ADD CONSTRAINT points_ledger_order_id_fkey FOREIGN KEY (order_id) REFERENCES public.orders(id);


--
-- Name: points_ledger points_ledger_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.points_ledger
    ADD CONSTRAINT points_ledger_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: product_variants product_variants_product_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_variants
    ADD CONSTRAINT product_variants_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--


