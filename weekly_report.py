"""Rapport hebdomadaire réseaux sociaux pour l'agent déployé `social-media-researcher`.

Pourquoi un workflow séparé : l'agent `social-media-researcher` est déployé en
**hardened** (on-behalf-of) parce que ses connecteurs (Tavily, Bright Data) agissent
avec l'identité de l'utilisateur. Or une exécution déclenchée par un schedule n'a
**pas d'utilisateur déclencheur** : elle ne peut donc pas tourner directement sur le
workflow durci de l'agent (le worker refuserait d'attester l'appelant). Ce workflow
tourne en tant que compte de service du déploiement et utilise une **clé API
utilisateur** liée depuis un secret du workspace pour ouvrir une vraie session sur
l'agent ; l'agent agit alors avec les connecteurs de l'utilisateur.

Pattern officiel : https://docs.mistral.ai/studio/agents/examples/private-repository-cleanup-agent
"""

import os
from datetime import timedelta

import temporalio.workflow

import mistralai.workflows as workflows

AGENT_NAME = "social-media-researcher"
SCHEDULED_AGENT_API_KEY_ENV_VAR = "SCHEDULED_AGENT_API_KEY"
TURN_TIMEOUT_SECONDS = 2 * 3600

REPORT_PROMPT = """Rapport hebdomadaire de veille réseaux sociaux — marque VANESSAWU (Vanessa Wu, marque de chaussures française).

Contexte : ce run est automatique (planifié chaque lundi à 9h00, Europe/Paris). Produis le rapport de la semaine écoulée (7 derniers jours).

Mission : établir la présence et l'activité hebdomadaire de VANESSAWU sur les réseaux sociaux.
Pour chaque plateforme pertinente (Instagram, Facebook, LinkedIn, TikTok, YouTube, X/Twitter, Pinterest, Reddit, Threads, Snapchat, et les sites d'e-réputation Trustpilot / Google Avis / Yelp), indique :
1. la présence officielle de la marque (compte, statut vérifié, URL) ;
2. les contenus publiés cette semaine (type, sujet, date) ;
3. les indicateurs publics lisibles (abonnés, likes, vues) ;
4. les mentions, contenus utilisateurs (UGC) et actualités notables de la semaine (ambassadrices, campagnes, lancements, presse).

Règles : sources officielles ou publiques uniquement (recherche Tavily en priorité, Bright Data en complément si nécessaire) ; cite l'URL de chaque source pour chaque fait ; ne jamais inventer de chiffre — si une information n'est pas publique ou vérifiable, écris « non public » ; concentre-toi sur les 7 derniers jours.

Ta réponse finale doit être le rapport complet, structuré en Markdown : (a) résumé exécutif (5 lignes max), (b) détail par plateforme, (c) faits marquants de la semaine, (d) recommandations pour la semaine prochaine, (e) liste des sources avec URL."""


async def run_report(agent, job: str) -> str:
    """Ouvre une session sur l'agent déployé et lance le rapport en un tour."""
    from mistralai import agents

    # Idempotence : un rejeu du même job (crash du worker) continue la même session.
    session = await agent.start_session(idempotency_key=job)
    state = await session.run(
        REPORT_PROMPT,
        idempotency_key=f"{job}:turn-0",
        timeout=TURN_TIMEOUT_SECONDS,
    )
    if isinstance(state, agents.Completed):
        # La session reste ouverte (idle 4h / lifetime 24h) pour que l'utilisateur
        # puisse la relire et poser des questions de suivi dans Vibe / Studio.
        return state.text or ""
    if isinstance(state, agents.Failed):
        raise RuntimeError(f"Agent turn failed: {state.error.message}")
    raise RuntimeError(f"Agent turn did not complete: {state!r}")


def _resolve_user_api_key() -> str:
    """Lit la clé API utilisateur injectée depuis le secret bindé au déploiement.

    Le binding attendu expose le secret sous ``SCHEDULED_AGENT_API_KEY``. Si le
    binding a été mal configuré (nom de variable = valeur de la clé, préfixe
    ``mstrl_``), le secret est quand même présent dans l'environnement sous ce
    nom : on retombe sur cette valeur en secours.
    """
    key = os.environ.get(SCHEDULED_AGENT_API_KEY_ENV_VAR, "").strip()
    if key:
        return key
    for name, value in os.environ.items():
        if name.startswith("mstrl_") and value.strip():
            return value.strip()
    return ""


@workflows.activity(
    start_to_close_timeout=timedelta(hours=2, minutes=30),
    retry_policy_max_attempts=3,
)
async def run_weekly_report(job: str) -> str:
    """Activité : appelle l'agent durci avec la clé API utilisateur du secret."""
    from mistralai import agents

    api_key = _resolve_user_api_key()
    if not api_key:
        raise RuntimeError(
            f"Bind a user API key to {SCHEDULED_AGENT_API_KEY_ENV_VAR}: create the workspace secret "
            "'scheduled-agent-api-key' in Mistral Studio (console.mistral.ai/secrets) and bind it "
            "to this deployment as env var SCHEDULED_AGENT_API_KEY."
        )
    agent = agents.Agent.load_from(agent_name=AGENT_NAME, api_key=api_key)
    return await run_report(agent, job)


@workflows.workflow.define(
    name="weekly-social-report",
    workflow_display_name="Rapport hebdo réseaux sociaux",
    workflow_description=(
        "Ouvre une session sur l'agent social-media-researcher (clé API utilisateur du secret "
        "SCHEDULED_AGENT_API_KEY) et produit le rapport hebdomadaire VANESSAWU."
    ),
    execution_timeout=timedelta(hours=3),
)
class WeeklyReportWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, job: str | None = None) -> str:
        # Un job par exécution : chaque run planifié ouvre une nouvelle session sur l'agent.
        if not job:
            job = temporalio.workflow.info().workflow_id
        return await run_weekly_report(job)
