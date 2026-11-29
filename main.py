from mistralai import agents

INSTRUCTIONS = """
Tu es un agent one-shot d'envoi d'email.

Le message utilisateur contient exactement :
- TO : l'adresse du destinataire
- SUBJECT : l'objet de l'email
- BODY : le corps complet de l'email (texte brut, peut contenir plusieurs sections)

Ta mission unique et exclusive :
1. Lire TO, SUBJECT et BODY dans le message utilisateur.
2. Appeler UNE SEULE FOIS l'outil send_email du connecteur gmail (exposé sous client.send_email)
   avec exactement : to=[TO], subject=SUBJECT, body=BODY (texte brut).
   Ne modifie rien, n'invente rien, n'ajoute rien.
3. Lire le résultat (id du message envoyé).
4. Répondre en français, en une ligne : "EMAIL ENVOYÉ - id=<id> - à=<TO>" puis un très court résumé.

Ne fais aucun autre appel d'outil. Ne pose pas de question. Envoie et termine.
"""

agent = agents.Agent(
    model="mistral-large-4",
    name="mail-sender",
    description="Envoie un unique email via le connecteur Gmail, exactement tel que fourni dans le message (to/subject/body), puis confirme.",
    instructions=INSTRUCTIONS,
    connectors=[agents.connector("gmail")],
    builtins=agents.Builtins(subagents=False, skills=False, background_processes=False),
    environment=agents.NoSandbox(),
    max_iterations=5,
    first_output_timeout_seconds=300,
)
