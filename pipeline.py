import requests
import pandas as pd
from bs4 import BeautifulSoup
import sqlite3

URL_CATALOGUE = "https://books.toscrape.com/"
CHEMIN_VENTES = "data/sales_raw.csv"
CHEMIN_REFERENTIEL = "data/bookworld_reference.db"
URL_TAUX = "https://api.frankfurter.dev/v2/rate/XXX/EUR"
TAUX_SECOURS = 1.1992  # taux GBP→EUR relevé le JJ/MM/2026, utilisé si l'API ne répond pas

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

if __name__ == "__main__":
    catalogue = extract_catalog()
    print(catalogue)
    print(len(catalogue), "livres")

    ventes = extract_sales()
    print(ventes.head())
    print(ventes.columns.tolist())

    pays, canaux = extract_reference()
    print(pays)
    print(canaux)

    taux = extract_exchange_rate()