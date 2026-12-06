-- Schéma de la base finale BookWorld
-- Aucune donnée personnelle (noms et prénoms exclus, RGPD)

DROP TABLE IF EXISTS sales_by_country;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS channels;
DROP TABLE IF EXISTS countries;

-- Dimension : pays (référentiel + pays absents signalés "Non référencé")
CREATE TABLE countries (
    country_code TEXT PRIMARY KEY,
    country_name TEXT NOT NULL,
    is_active    INTEGER
);

-- Dimension : canaux de vente actifs
CREATE TABLE channels (
    channel_code  TEXT PRIMARY KEY,
    channel_name  TEXT NOT NULL,
    channel_group TEXT NOT NULL
);

-- Dimension : livres (catalogue scrapé)
CREATE TABLE books (
    book_id   TEXT PRIMARY KEY,
    title     TEXT NOT NULL,
    price_gbp REAL NOT NULL
);

-- Faits : une ligne par commande, anonymisée
CREATE TABLE sales (
    order_id      TEXT PRIMARY KEY,
    order_date    TEXT NOT NULL,
    book_id       TEXT NOT NULL REFERENCES books(book_id),
    country_code  TEXT NOT NULL REFERENCES countries(country_code),
    channel_code  TEXT NOT NULL REFERENCES channels(channel_code),
    quantity      INTEGER NOT NULL,
    discount_rate REAL NOT NULL,
    revenue_gbp   REAL NOT NULL,
    revenue_eur   REAL NOT NULL
);

-- Agrégat exposé par l'API
CREATE TABLE sales_by_country (
    country_code      TEXT PRIMARY KEY REFERENCES countries(country_code),
    country_name      TEXT NOT NULL,
    total_orders      INTEGER NOT NULL,
    total_quantity    INTEGER NOT NULL,
    total_revenue_gbp REAL NOT NULL,
    total_revenue_eur REAL NOT NULL
);