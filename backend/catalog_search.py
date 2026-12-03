"""Поиск мебели и совместный выбор категории, бренда и модели в каталоге."""
from backend.database import rows


def search(q='', brand='', model='', category=''):
    """Поиск по общим условиям с отдельной передачей параметров SQL."""
    q = q.strip()[:100]
    brand = brand.strip()[:50]
    model = model.strip()[:50]
    category = category.strip()[:50]

    literal = q.replace('!', '!!').replace('%', '!%').replace('_', '!_')
    needle = '%' + literal + '%'
    products = rows(
        """SELECT p.*, COALESCE(SUM(v.stock),0) AS stock,
                  COALESCE(MIN(COALESCE(v.price,p.price)) FILTER(WHERE v.stock>0),
                           MIN(COALESCE(v.price,p.price)), p.price) AS price_low,
                  COALESCE(MAX(COALESCE(v.price,p.price)) FILTER(WHERE v.stock>0),
                           MAX(COALESCE(v.price,p.price)), p.price) AS price_high,
                  COALESCE(ARRAY_AGG(COALESCE(v.photo, p.photo) ORDER BY v.id)
                           FILTER(WHERE v.id IS NOT NULL), ARRAY[p.photo]) AS variant_photos
           FROM products p LEFT JOIN product_variants v ON v.product_id=p.id
           WHERE p.is_active
           AND (p.name ILIKE %s ESCAPE '!' OR p.name_en ILIKE %s ESCAPE '!'
                OR p.brand ILIKE %s ESCAPE '!' OR p.model ILIKE %s ESCAPE '!'
                OR p.category ILIKE %s ESCAPE '!' OR p.description ILIKE %s ESCAPE '!')
           AND (%s='' OR p.brand=%s) AND (%s='' OR p.model=%s)
           AND (%s='' OR p.category=%s OR p.category_en=%s)
           GROUP BY p.id ORDER BY p.id DESC""",
        (
            needle, needle, needle, needle, needle, needle,
            brand, brand, model, model, category, category, category,
        ),
    )
    for product in products:
        product['variant_photos'] = list(
            dict.fromkeys(product.get('variant_photos') or [product['photo']])
        )
    brands = rows('SELECT DISTINCT brand FROM products WHERE is_active ORDER BY brand')
    categories = rows('SELECT DISTINCT category FROM products WHERE is_active ORDER BY category')
    models = rows(
        """SELECT DISTINCT model FROM products
           WHERE is_active AND (%s='' OR brand=%s) ORDER BY model""",
        (brand, brand),
    )
    return {
        'products': products,
        'brands': brands,
        'categories': categories,
        'models': models,
        'q': q,
        'brand': brand,
        'model': model,
        'category': category,
        'found': len(products),
    }
