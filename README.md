# showroom-distributor-finder

Agent de **prospection B2B dans la mode**, construit avec le SDK Agent de Mistral
(`mistralai-agents`, `from mistralai import agents`).

Il recherche sur le web (Tavily) les **showrooms multimarques, showrooms permanents,
distributeurs, agents commerciaux et espaces wholesale** de mode — prêt-à-porter,
chaussures, accessoires, maroquinerie, joaillerie — dans le monde entier, vérifie les
contacts sur les sources officielles, relève la **dernière date de publication**
(actualité/presse) de chaque marque sur son site officiel, et construit une **base de
données sourcée** exportable en CSV dans Google Drive.

- Connecteurs **OBO** (connectés par l'utilisateur de la session) : Tavily
  (`tavily_683d`) + Google Drive (`google_drive_mcp`) → déploiement **hardened** obligatoire.
- `environment=agents.NoSandbox()` : aucune exécution de code arbitraire ; uniquement
  des **outils fixes** (`@agents.tool(model_access="direct")`) gérant la base en mémoire
  de session : `init_database`, `load_csv_base`, `add_records`, `search_records`,
  `list_records`, `get_record`, `update_record`, `delete_record`, `database_stats`,
  `export_csv`, `split_export`.
- Schéma fixe d'une ligne = un couple (distributeur, marque) : `id, nom, type, adresse,
  ville, code_postal, pays, tel, mail, contact, site_web, marque_distribuee,
  derniere_date_publication_marque, source_publication_url, source_url, date_ajout, notes`.
- Persistance : nouveaux fichiers CSV versionnés dans Drive via `create_file`
  (`base-showrooms-distributeurs-YYYYMMDD-part-N.csv`, ~100 lignes/partie) ;
  `update_file` est interdit par la `permission_policy` (fichiers d'origine en lecture seule).
- RGPD : données publiques professionnelles uniquement (emails/tél pro, adresses de
  showrooms) ; pas de scraping derrière login, pas de contournement de paywall.
- Réponses en français, sourcées (URL citées), jamais de données inventées
  (champ non trouvé → « non trouvé »). Mémoire de session persistante.

## Déploiement géré (Mistral Cloud)

Projet poussé sur une branche du dépôt GitHub (fichiers à la racine), puis :

```python
# deploy_workflow_deployment(deployment_name="showroom-distributor-finder",
#   github_url="https://github.com/<owner>/<repo>", revision="<branche>",
#   build_directory=".", dockerfile_path="Dockerfile", hardened=True)
# puis wait_workflow_deployment_ready(deployment_name=..., expected_revision=<sha>)
```

Le Dockerfile construit l'image avec `uv sync --no-dev` et lance `agents run-worker`.

## Utilisation via Vibe

`https://chat.mistral.ai/managed-agents/showroom-distributor-finder` (Vibe Code Web),
ou Studio → Managed Agents → sessions, ou `agents.Agent.load_from(agent_name="showroom-distributor-finder")`.

Exemple de demande : « Trouve les showrooms multimarques de prêt-à-porter femme à Paris
(Le Marais, Saint-Germain) avec leurs marques, contacts, et la dernière date d'actualité
de chaque marque, ajoute-les à la base et exporte la base dans mon Drive. »

## Test local

```bash
uv sync
uv run agents info          # vérifie l'entrypoint et les capacités exposées
python test_tools.py        # test scripté des outils de base (sans modèle ni clé)
```
