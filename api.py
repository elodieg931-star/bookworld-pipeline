import os
import secrets
import sqlite3

from dotenv import load_dotenv
from flask import Flask, jsonify, request

load_dotenv()
API_TOKEN = os.getenv("API_TOKEN")
CHEMIN_BASE_FINALE = "output/bookworld_final.db"

app = Flask(__name__)
app.json.ensure_ascii = False  # garder les accents ("Non référencé")
app.json.sort_keys = False     # garder l'ordre des colonnes de la requête


def token_valide():
    """Vérifie que la requête contient le bon token dans l'en-tête Authorization."""
    if not API_TOKEN:
        return False
    entete = request.headers.get("Authorization", "")
    return secrets.compare_digest(entete, f"Bearer {API_TOKEN}")


def connexion_lecture_seule():
    """Ouvre la base finale en lecture seule (erreur si le fichier n'existe pas)."""
    return sqlite3.connect(f"file:{CHEMIN_BASE_FINALE}?mode=ro", uri=True)


@app.get("/health")
def health():
    """Indique si l'API fonctionne et si la base finale est accessible."""
    try:
        connexion = connexion_lecture_seule()
        connexion.execute("SELECT 1 FROM sales_by_country LIMIT 1")
        connexion.close()
        return jsonify({"status": "ok", "database": "accessible"}), 200
    except sqlite3.Error as erreur:
        return jsonify({"status": "error", "database": str(erreur)}), 503


@app.get("/sales-by-country")
def sales_by_country():
    """Renvoie les ventes agrégées par pays (token obligatoire)."""
    if not token_valide():
        return jsonify({"error": "Token manquant ou invalide"}), 401

    connexion = connexion_lecture_seule()
    connexion.row_factory = sqlite3.Row
    lignes = connexion.execute("""
        SELECT country_code, country_name, total_orders, total_quantity,
               total_revenue_gbp, total_revenue_eur
        FROM sales_by_country
        ORDER BY total_revenue_eur DESC
    """).fetchall()
    connexion.close()
    return jsonify([dict(ligne) for ligne in lignes]), 200


if __name__ == "__main__":
    app.run(debug=False)