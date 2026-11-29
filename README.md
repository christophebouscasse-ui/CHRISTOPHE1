# mail-sender-agent

Agent one-shot : envoie un unique email via le connecteur Gmail (OBO).
Le message utilisateur doit contenir TO / SUBJECT / BODY. L'agent appelle
`client.send_email(to=[TO], subject=SUBJECT, body=BODY)` une seule fois puis confirme.
