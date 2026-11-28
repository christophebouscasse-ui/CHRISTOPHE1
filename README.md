# weekly-social-report-scheduler

Workflow planifié qui produit le **rapport hebdomadaire réseaux sociaux** de la marque
**VANESSAWU** via l'agent déployé `social-media-researcher`.

## Pourquoi un workflow séparé

`social-media-researcher` est déployé **hardened** (on-behalf-of) car ses connecteurs
(Tavily `tavily_683d`, Bright Data `bright_63b4`) agissent avec l'identité de
l'utilisateur. Une exécution déclenchée par un **schedule n'a pas d'utilisateur
déclencheur** : elle ne peut donc pas tourner directement sur le workflow durci de
l'agent. Ce workflow tourne en tant que compte de service et utilise une **clé API
utilisateur** (secret du workspace) pour ouvrir une session réelle sur l'agent, qui
agit alors avec les connecteurs de l'utilisateur.

## Prérequis

1. Secret du workspace `scheduled-agent-api-key` (console.mistral.ai/secrets)
   contenant une clé API **utilisateur** (christophebouscasse@gmail.com, qui a les
   connecteurs Tavily/Bright Data connectés), bindé au déploiement via
   `SCHEDULED_AGENT_API_KEY`.
2. Déploiement géré (non hardened) de ce projet : nom `weekly-social-report-scheduler`.

## Schedule

Workflow `weekly-social-report`, déploiement `weekly-social-report-scheduler`,
cron `0 9 * * 1` (lundi 9h00), fuseau `Europe/Paris`, input `{}`.

Chaque exécution ouvre une **nouvelle session** sur l'agent : le rapport est la réponse
finale de l'agent, lisible dans la session (Studio > Managed Agents > sessions) et dans
le résultat de l'exécution du workflow.
