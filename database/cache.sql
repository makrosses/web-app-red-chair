-- Подготовка необязательного кэша Redis.
ALTER TABLE products
ADD COLUMN IF NOT EXISTS cache_version BIGINT
    NOT NULL DEFAULT 1;

-- Версия кэша увеличивается и после правки напрямую в pgAdmin.
CREATE OR REPLACE FUNCTION advance_product_cache_version()
RETURNS trigger
LANGUAGE plpgsql AS $$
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

CREATE OR REPLACE TRIGGER product_cache_version
BEFORE UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION advance_product_cache_version();
