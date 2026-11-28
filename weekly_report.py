"""Rapport hebdomadaire réseaux sociaux pour l'agent déployé `social-media-researcher`.

Pourquoi un workflow séparé : l'agent `social-media-researcher` est déployé en
**hardened** (on-behalf-of) parce que ses connecteurs (Tavily, Bright Data) agissent
avec l'identité de l'utilisateur. Or une exécution déclenchée par un schedule n'a
**pas d'utilisateur déclencheur** : elle ne peut donc pas tourner directement sur le
workflow durci de l'agent. Ce workflow tourne en tant que compte de service et utilise
une **clé API utilisateur** (secret du workspace) pour démarrer une exécution du
workflow de l'agent via l'API Workflows ; comme la requête porte la clé de
l'utilisateur, l'exécution est attribuée à l'utilisateur et le worker durci peut
attester l'appelant. L'agent agit alors avec les connecteurs de l'utilisateur.

Pattern officiel : https://docs.mistral.ai/studio/agents/examples/private-repository-cleanup-agent
"""

import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import temporalio.workflow

import mistralai.workflows as workflows

AGENT_NAME = "social-media-researcher"
# IDs du workflow/agent déployé (workflow `social-media-researcher`).
AGENT_ID = "01a21f31-27df-7293-aa7d-b3bb557acae8"
APPLICATION_ID = "0f9939e8-70b0-4245-85fc-dfccf28505e4"
APPLICATION_NAME = "vibe_code_web"
# Identité de l'utilisateur (résolue via whoami) : déclarative, le worker durci
# ré-atteste l'appelant depuis le token de l'exécution.
PRINCIPAL = {
    "customer_id": "2b25c5ea-aef8-42f7-960d-cb9fab5d4830",
    "organization_id": "2b25c5ea-aef8-42f7-960d-cb9fab5d4830",
    "workspace_id": "b3c9371e-c49a-4dd0-a8aa-08fbc8b774de",
    "user_id": "795434f9-bb0e-4ad4-83d3-09312754165c",
}
SCHEDULED_AGENT_API_KEY_ENV_VAR = "SCHEDULED_AGENT_API_KEY"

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


def build_start_input() -> dict:
    """Input complet `SessionWorkflowStartInput` pour le workflow de l'agent durci."""
    return {
        "session_id": str(uuid.uuid4()),
        "agent_id": AGENT_ID,
        "agent_name": AGENT_NAME,
        "application_id": APPLICATION_ID,
        "application_name": APPLICATION_NAME,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "principal": PRINCIPAL,
        "app_context": {"single_turn": True},
        "initial_command": {
            "type": "message",
            "source": "agents_sdk",
            "message": {
                "role": "user",
                "parts": [{"type": "text", "text": REPORT_PROMPT}],
            },
        },
    }


def _extract_text(execution) -> str:
    """Extrait le texte final du résultat d'exécution (SessionWorkflowOutput)."""
    result = getattr(execution, "result", None)
    if result is None:
        return ""
    dump = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
    if isinstance(dump, dict):
        candidates = [dump, dump.get("result") if isinstance(dump.get("result"), dict) else {}]
        for node in candidates:
            for key in ("final_message", "public_final_message"):
                value = node.get(key)
                if isinstance(value, str) and value:
                    return value
        return json.dumps(dump, ensure_ascii=False, indent=2)
    return str(dump)


@workflows.activity(
    start_to_close_timeout=timedelta(hours=2, minutes=30),
    retry_policy_max_attempts=3,
)
async def run_weekly_report(job: str) -> str:
    """Démarre une exécution du workflow de l'agent avec la clé API utilisateur."""
    from mistralai.client import Mistral

    api_key = _resolve_user_api_key()
    if not api_key:
        raise RuntimeError(
            f"Bind a user API key to {SCHEDULED_AGENT_API_KEY_ENV_VAR}: create the workspace secret "
            "'scheduled-agent-api-key' in Mistral Studio (console.mistral.ai/secrets) and bind it "
            "to this deployment as env var SCHEDULED_AGENT_API_KEY."
        )
    async with Mistral(api_key=api_key) as client:
        execution = await client.workflows.execute_workflow_async(
            workflow_identifier=AGENT_NAME,
            deployment_name=AGENT_NAME,
            input=build_start_input(),
            wait_for_result=True,
            timeout_seconds=2 * 3600,
            timeout_ms=2 * 3600 * 1000 + 300_000,
        )
    return _extract_text(execution)


@workflows.workflow.define(
    name="weekly-social-report",
    workflow_display_name="Rapport hebdo réseaux sociaux",
    workflow_description=(
        "Démarre une exécution du workflow de l'agent social-media-researcher (clé API utilisateur "
        "du secret SCHEDULED_AGENT_API_KEY) et produit le rapport hebdomadaire VANESSAWU."
    ),
    execution_timeout=timedelta(hours=3),
)
class WeeklyReportWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, job: str | None = None) -> str:
        if not job:
            job = temporalio.workflow.info().workflow_id
        return await run_weekly_report(job)
