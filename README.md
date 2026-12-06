# BookWorld — Pipeline de données des ventes par pays

Projet réalisé dans le cadre de la certification RNCP (bloc « collecte, stockage et mise à disposition des données »).

BookWorld, librairie en ligne fictive, souhaite piloter ses ventes à l'international. Ce projet construit un pipeline qui :

1. **collecte** les données de quatre sources : un fichier CSV de ventes, une base SQLite de référentiels, le catalogue du site [books.toscrape.com](https://books.toscrape.com/) (scraping de la première page) et l'API publique de taux de change [Frankfurter](https://frankfurter.dev/) ;
2. **nettoie, enrichit et agrège** les ventes par pays, en livres sterling et en euros ;
3. **stocke** le résultat dans une base SQLite finale, **sans aucune donnée personnelle** (RGPD) ;
4. **expose** les ventes agrégées par pays via une **API REST** protégée par token.

---

## Structure du projet

```
bookworld-pipeline/
├── pipeline.py          # Pipeline complet : extraction → transformation → chargement
├── api.py               # API REST Flask (endpoints /health et /sales-by-country)
├── queries.sql          # Requêtes SQL d'extraction utilisées sur la base de référence
├── schema_final.sql     # Schéma de la base finale (tables, clés primaires et étrangères)
├── requirements.txt     # Dépendances Python
├── .env.example         # Modèle du fichier de configuration du token
├── output/
│   └── bookworld_final.db   # Base finale produite par le pipeline (anonymisée)
└── data/                # Données sources — NON versionnées (voir ci-dessous)
    ├── sales_raw.csv
    └── bookworld_reference.db
```

| Fichier | Rôle |
|---|---|
| `pipeline.py` | Extrait les 4 sources, supprime les noms et prénoms dès la lecture, calcule le chiffre d'affaires, agrège par pays et écrit la base finale. Point d'entrée : `main()`. |
| `api.py` | Lit la base finale en lecture seule et expose les données agrégées. |
| `queries.sql` | Version lisible des requêtes exécutées par `pipeline.py` sur `bookworld_reference.db`. |
| `schema_final.sql` | Crée les 5 tables de la base finale. Exécuté automatiquement par le pipeline. |
| `output/bookworld_final.db` | Base finale : `countries`, `channels`, `books`, `sales`, `sales_by_country`. |

> **Pourquoi `data/` n'est pas sur GitHub ?** Le fichier `sales_raw.csv` contient les noms et prénoms des clients. Conformément au principe de minimisation du RGPD, ces données ne sont ni conservées dans la base finale, ni publiées dans ce dépôt public (`data/` est exclu via `.gitignore`).

---

## 1. Installation

**Prérequis** : Python 3.12 ou plus récent, Git.

### Cloner le dépôt (avec une clé SSH)

```bash
git clone git@github.com:elodieg931-star/bookworld-pipeline.git
cd bookworld-pipeline
```

Le clonage en SSH nécessite une clé SSH associée à votre compte GitHub (voir [Configurer une clé SSH](#5-configurer-une-clé-ssh-pour-github)). Sans clé, utilisez l'adresse HTTPS : `https://github.com/elodieg931-star/bookworld-pipeline.git`.

### Créer l'environnement virtuel et installer les dépendances

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Si PowerShell refuse l'activation (« l'exécution de scripts est désactivée »), lancez une fois :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Ajouter les données sources

Créez un dossier `data/` à la racine et placez-y les deux fichiers fournis :

- `data/sales_raw.csv`
- `data/bookworld_reference.db`

---

## 2. Exécuter le pipeline

Environnement virtuel activé :

```bash
python pipeline.py
```

Le pipeline affiche ses trois étapes :

```
=== 1. Extraction ===
...
=== 2. Transformation ===
Total commandes : 240
=== 3. Chargement ===
...
Clés étrangères invalides : []
Pipeline terminé. Base finale : output/bookworld_final.db
```

Le pipeline peut être relancé autant de fois que nécessaire : la base finale est recréée à chaque exécution, sans doublons.

**Gestion des erreurs**

| Situation | Comportement |
|---|---|
| Site books.toscrape.com inaccessible | Arrêt avec message explicite (sans prix, le chiffre d'affaires ne peut pas être calculé) |
| Fichier source absent de `data/` | Arrêt avec message indiquant le fichier manquant |
| API de change indisponible | Le pipeline continue avec un taux de secours documenté, et le signale |

---

## 3. Configurer le token d'authentification

L'endpoint `/sales-by-country` est protégé par un token. Il n'est **jamais** écrit dans le code : il est lu dans un fichier `.env`, exclu du dépôt.

1. Copiez le modèle :

   ```powershell
   copy .env.example .env        # Windows
   cp .env.example .env          # macOS / Linux
   ```

2. Générez un token aléatoire :

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Collez-le dans `.env` :

   ```
   API_TOKEN=votre_token_genere
   ```

Si `API_TOKEN` n'est pas défini, l'API refuse toutes les requêtes protégées.

---

## 4. Lancer et utiliser l'API

Le pipeline doit avoir été exécuté au moins une fois (la base `output/bookworld_final.db` doit exister).

```bash
python api.py
```

L'API est disponible sur `http://127.0.0.1:5000`. Elle reste active tant que le terminal est ouvert (`Ctrl + C` pour l'arrêter).

### Endpoints

| Méthode | Endpoint | Authentification | Description |
|---|---|---|---|
| GET | `/health` | Aucune | Indique si l'API fonctionne et si la base finale est accessible |
| GET | `/sales-by-country` | Token obligatoire | Renvoie les ventes agrégées par pays, triées par chiffre d'affaires en euros |

Le token se transmet dans l'en-tête HTTP `Authorization`, au format `Bearer <token>`.

### Exemples (dans un second terminal)

> Sous Windows PowerShell, utilisez `curl.exe` (et non `curl`, qui est un alias d'une autre commande).

```bash
# État de l'API
curl.exe http://127.0.0.1:5000/health
# → {"status":"ok","database":"accessible"}

# Sans token : accès refusé
curl.exe http://127.0.0.1:5000/sales-by-country
# → 401 {"error":"Token manquant ou invalide"}

# Avec token : données
curl.exe -H "Authorization: Bearer <votre_token>" http://127.0.0.1:5000/sales-by-country
# → 200 [{"country_code":"DE","country_name":"Germany","total_orders":40, ...}, ...]
```

### Codes de réponse

| Code | Signification |
|---|---|
| 200 | Requête réussie |
| 401 | Token manquant ou invalide |
| 503 | Base finale inaccessible (pipeline non exécuté) |

### Format d'une entrée de `/sales-by-country`

```json
{
  "country_code": "DE",
  "country_name": "Germany",
  "total_orders": 40,
  "total_quantity": 110,
  "total_revenue_gbp": 4014.7,
  "total_revenue_eur": 4814.43
}
```

---

## 5. Configurer une clé SSH pour GitHub

La clé SSH permet de cloner le dépôt et d'y envoyer des modifications sans saisir de mot de passe.

1. Générer la clé (terminal Git Bash) :

   ```bash
   ssh-keygen -t ed25519 -C "votre-email@exemple.com"
   ```

   Appuyez sur Entrée à chaque question.

2. Afficher la clé **publique** et la copier :

   ```bash
   cat ~/.ssh/id_ed25519.pub
   ```

3. Sur GitHub : **Settings → SSH and GPG keys → New SSH key**, coller la clé.

4. Tester la connexion :

   ```bash
   ssh -T git@github.com
   # → Hi <pseudo>! You've successfully authenticated...
   ```

Ne partagez jamais le fichier `~/.ssh/id_ed25519` (clé privée).

---

## Choix de traitement des données

- **RGPD** : `customer_first_name` et `customer_last_name` sont supprimés dès la lecture du CSV (principe de minimisation) ; la base finale ne contient aucune donnée personnelle.
- **Chiffre d'affaires** : `quantité × prix catalogue (GBP) × (1 − remise)`, converti en euros avec le taux Frankfurter du jour.
- **Pays absents ou inactifs** : toutes les ventes sont conservées (jointure externe gauche). Les Pays-Bas, absents du référentiel, apparaissent comme « Non référencé » ; le Portugal, marqué inactif, est conservé car ses ventes ont réellement eu lieu.

Sources des taux de change : [Frankfurter](https://frankfurter.dev/).

---

*Auteure : Élodie Formation Data Analyst, DataBird, 2026.*