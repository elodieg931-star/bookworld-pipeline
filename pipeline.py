import requests
import pandas as pd
from bs4 import BeautifulSoup
import sqlite3
import os

URL_CATALOGUE = "https://books.toscrape.com/"
CHEMIN_VENTES = "data/sales_raw.csv"
CHEMIN_REFERENTIEL = "data/bookworld_reference.db"
URL_TAUX = "https://api.frankfurter.dev/v2/rate/GBP/EUR"
TAUX_SECOURS = 1.1992  # taux GBP→EUR relevé le 12/06/2026, utilisé si l'API ne répond pas
CHEMIN_SCHEMA = "schema_final.sql"
CHEMIN_BASE_FINALE = "output/bookworld_final.db"

def extract_catalog():
    """Scrape la première page du catalogue et renvoie le titre et le prix (GBP) des livres."""
    # 1. Télécharger la page
    response = requests.get(URL_CATALOGUE, timeout=10)
    response.raise_for_status()
    response.encoding = "utf-8"

    # 2. Transformer le HTML en objet qu'on peut fouiller
    soup = BeautifulSoup(response.text, "html.parser")
    articles = soup.select("article.product_pod")

    # 3. Pour chaque livre, récupérer le titre complet et le prix
    livres = []
    for article in articles:
        titre = article.select_one("h3 a")["title"]
        prix_texte = article.select_one("p.price_color").text
        prix = float(prix_texte.replace("£", ""))
        livres.append({"title": titre, "price_gbp": prix})

    # 4. Transformer la liste en tableau pandas
    return pd.DataFrame(livres)


def extract_sales():
    """Lit le CSV des ventes et supprime immédiatement les données personnelles (RGPD)."""
    df = pd.read_csv(CHEMIN_VENTES)

    # RGPD : suppression des noms et prénoms dès la lecture (minimisation des données)
    df = df.drop(columns=["customer_first_name", "customer_last_name"])

    # Contrôles qualité
    print("Valeurs manquantes par colonne :")
    print(df.isna().sum())
    print("Lignes en double :", df.duplicated().sum())

    return df


def extract_reference():
    if not os.path.exists(CHEMIN_REFERENTIEL):
        raise FileNotFoundError(f"Base de référence introuvable : {CHEMIN_REFERENTIEL}")
    """Lit les référentiels pays et canaux depuis la base SQLite."""
    connexion = sqlite3.connect(CHEMIN_REFERENTIEL)

    requete_pays = """
        SELECT country_code, country_name, is_active
        FROM countries
    """
    requete_canaux = """
        SELECT channel_code, channel_name, channel_group
        FROM channels
        WHERE is_active = 1
    """

    pays = pd.read_sql_query(requete_pays, connexion)
    canaux = pd.read_sql_query(requete_canaux, connexion)
    connexion.close()

    return pays, canaux


def extract_exchange_rate():
    """Récupère le taux GBP → EUR via l'API Frankfurter, avec un taux de secours en cas d'échec."""
    try:
        response = requests.get(URL_TAUX, timeout=10)
        response.raise_for_status()
        donnees = response.json()
        taux = donnees["rate"]
        print("Taux GBP → EUR du", donnees["date"], ":", taux)
        return taux
    except (requests.RequestException, KeyError) as erreur:
        print("API de change indisponible :", erreur)
        print("Taux de secours utilisé :", TAUX_SECOURS)
        return TAUX_SECOURS


def transform(ventes, catalogue, pays, taux):
    """Joint les sources, calcule le chiffre d'affaires et agrège les ventes par pays."""
    # 1. Ajouter le prix de chaque livre (jointure sur le titre complet)
    df = ventes.merge(catalogue, left_on="book_name", right_on="title", how="left")
    print("Ventes sans prix :", df["price_gbp"].isna().sum())

    # 2. Chiffre d'affaires de chaque commande, remise déduite
    df["revenue_gbp"] = df["quantity"] * df["price_gbp"] * (1 - df["discount_rate"])

    # 3. Ajouter le nom du pays (LEFT JOIN : on garde les Pays-Bas et le Portugal)
    df = df.merge(pays, on="country_code", how="left")
    df["country_name"] = df["country_name"].fillna("Non référencé")

    # 4. Conversion en euros
    df["revenue_eur"] = df["revenue_gbp"] * taux

    # 5. Agrégation par pays
    sales_by_country = df.groupby(["country_code", "country_name"], as_index=False).agg(
        total_orders=("order_id", "nunique"),
        total_quantity=("quantity", "sum"),
        total_revenue_gbp=("revenue_gbp", "sum"),
        total_revenue_eur=("revenue_eur", "sum"),
    ).round(2)

    print("Total commandes :", sales_by_country["total_orders"].sum())
    return df, sales_by_country


def prepare_tables(detail, pays, canaux, sales_by_country):
    """Prépare les tables de la base finale (modèle en étoile), sans donnée personnelle."""
    # Pays : référentiel + pays vendus mais absents du référentiel (NL), signalés "Non référencé"
    pays_manquants = detail.loc[
        ~detail["country_code"].isin(pays["country_code"]),
        ["country_code", "country_name"],
    ].drop_duplicates()
    countries = pd.concat([pays, pays_manquants], ignore_index=True)

    # Livres : un livre par ligne, avec son prix
    books = detail[["book_id", "title", "price_gbp"]].drop_duplicates()

    # Ventes : une ligne par commande, uniquement des codes (normalisation)
    sales = detail[["order_id", "order_date", "book_id", "country_code", "channel_code",
                    "quantity", "discount_rate", "revenue_gbp", "revenue_eur"]]

    # Ordre important : les tables référencées avant celles qui les utilisent
    return {
        "countries": countries,
        "channels": canaux,
        "books": books,
        "sales": sales,
        "sales_by_country": sales_by_country,
    }

def load(tables):
    """Crée la base finale à partir de schema_final.sql et y écrit les tables."""
    os.makedirs("output", exist_ok=True)
    connexion = sqlite3.connect(CHEMIN_BASE_FINALE)
    connexion.execute("PRAGMA foreign_keys = ON")

    # 1. Créer les tables vides (avec clés primaires et étrangères)
    with open(CHEMIN_SCHEMA, encoding="utf-8") as fichier:
        connexion.executescript(fichier.read())

    # 2. Remplir chaque table, dans l'ordre du dictionnaire
    for nom, table in tables.items():
        table.to_sql(nom, connexion, if_exists="append", index=False)
        print(nom, ":", len(table), "lignes écrites")

    # 3. Vérifier qu'aucune relation n'est cassée
    print("Clés étrangères invalides :", connexion.execute("PRAGMA foreign_key_check").fetchall())

    connexion.commit()
    connexion.close()


def main():
    """Point d'entrée : exécute le pipeline complet (extraction → transformation → chargement)."""
    print("=== 1. Extraction ===")
    try:
        catalogue = extract_catalog()
        ventes = extract_sales()
        pays, canaux = extract_reference()
    except requests.RequestException as erreur:
        print("Échec du scraping du catalogue :", erreur)
        print("Pipeline arrêté : sans les prix, le chiffre d'affaires ne peut pas être calculé.")
        return
    except FileNotFoundError as erreur:
        print("Fichier source introuvable :", erreur)
        print("Vérifiez que sales_raw.csv et bookworld_reference.db sont dans le dossier data/.")
        return
    taux = extract_exchange_rate()

    print("=== 2. Transformation ===")
    detail, sales_by_country = transform(ventes, catalogue, pays, taux)
    tables = prepare_tables(detail, pays, canaux, sales_by_country)

    print("=== 3. Chargement ===")
    load(tables)
    print("Pipeline terminé. Base finale :", CHEMIN_BASE_FINALE)


if __name__ == "__main__":
    main()