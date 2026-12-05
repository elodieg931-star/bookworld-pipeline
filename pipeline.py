import requests
import pandas as pd
from bs4 import BeautifulSoup

URL_CATALOGUE = "https://books.toscrape.com/"
CHEMIN_VENTES = "data/sales_raw.csv"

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


if __name__ == "__main__":
    catalogue = extract_catalog()
    print(catalogue)
    print(len(catalogue), "livres")

    ventes = extract_sales()
    print(ventes.head())
    print(ventes.columns.tolist())