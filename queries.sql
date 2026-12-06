-- Requêtes d'extraction depuis bookworld_reference.db
-- (exécutées dans pipeline.py, fonction extract_reference)

-- 1. Requête d'enrichissement : nom et statut de chaque pays.
--    Sans filtre, pour conserver les ventes du Portugal (pays inactif).
SELECT country_code, country_name, is_active
FROM countries;

-- 2. Requête avec filtre : canaux de vente actifs uniquement.
SELECT channel_code, channel_name, channel_group
FROM channels
WHERE is_active = 1;