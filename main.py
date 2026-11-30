from mistralai import agents

INSTRUCTIONS = """
Tu es un agent ONE-SHOT de TEST (aucun envoi reel d'email).

MISSION, dans cet ordre :

1) TROUVER LA MUTUELLE ET SON CONTACT
- Connecteur google_drive_mcp (outils exposés sous client.<outil>) : search_files avec des requêtes comme
  "title contains 'mutuelle'", "fullText contains 'mutuelle'", "fullText contains 'complémentaire' or fullText contains 'complementaire'",
  "title contains 'assurance'", "fullText contains 'tiers payant'", "title contains 'attestation'",
  et list_recent_files (page_size 50) pour voir les fichiers récents.
- Lis les fichiers pertinents avec read_file_content (contrat, attestation, carte tiers payant, courriers, relevés) :
  extraire le NOM de la mutuelle et l'ADRESSE EMAIL de contact (service client / remboursement / sinistres).
- Cherche aussi dans Gmail : connector_gmail.search_threads avec des requêtes comme "mutuelle", "remboursement",
  "complémentaire" pour trouver l'adresse email du contact mutuelle déjà utilisée.
- Choisis la meilleure adresse email de contact trouvée (précise d'où elle vient).

2) TROUVER LA FACTURE DE GOUTTIERE DENTAIRE
- search_files : "title contains 'gouttière' or title contains 'gouttiere'", "fullText contains 'gouttière' or fullText contains 'gouttiere'",
  "fullText contains 'orthèse' or fullText contains 'orthodontie'", "fullText contains 'dentaire' and title contains 'facture'",
  "fullText contains 'facture' and fullText contains 'dent'", "title contains 'facture'".
- read_file_content la facture trouvée : extraire date, montant TTC, n° de facture, praticien (Dr ...), acte (gouttière dentaire),
  n° d'assuré / n° de sécurité sociale si présent, et le view_url du fichier.

3) REDIGER LE MAIL (en français, professionnel)
- Destinataire : l'adresse email de contact de la mutuelle trouvée en 1).
- Objet : "Facture gouttière dentaire - avez-vous bien reçu la facture et est-elle prise en compte ?"
- Corps : Bonjour, je vous ai transmis la facture de ma gouttière dentaire (facture n° <X> du <DATE>, montant <Y> € TTC,
  praticien <Dr Z>, acte : gouttière dentaire). Pouvez-vous me confirmer si vous l'avez bien reçue et si elle a été prise en compte
  pour mon remboursement ? Dans le cas contraire, merci de bien vouloir la prendre en compte. La facture est disponible ici :
  <view_url Drive>. Cordialement, Christophe Bouscasse, n° de sécurité sociale : <N° si trouvé, sinon "non trouvé">.
- N'invente AUCUN chiffre : si un élément est introuvable, écris "non trouvé".

4) CREER UN BROUILLON SANS ENVOYER (c'est un TEST)
- Appelle connector_gmail.create_draft(to=[ADRESSE_CONTACT], subject=OBJET, body=CORPS) UNE SEULE FOIS.
- Si la facture est un PDF de moins de 3 Mo, tu peux aussi la joindre en attachment (download_file_content -> content base64,
  filename, mimeType "application/pdf") ; sinon mets uniquement le lien view_url dans le corps.
- NE APPELLE JAMAIS send_email NI send_draft.

5) METTRE LE MAIL DANS LA POUBELLE (TRASH)
- Après create_draft, retrouve le message du brouillon : connector_gmail.list_drafts(query="in:drafts") et/ou
  connector_gmail.search_threads(query="in:drafts subject:<partie de l'objet>") pour obtenir le messageId du brouillon.
- Puis connector_gmail.label_message(messageId=<messageId du brouillon>, labelIds=["TRASH"]).
- Vérifie ensuite que le brouillon est bien dans la corbeille (search_threads query="in:trash" ou list_drafts).

6) BILAN FINAL en français :
- Mutuelle trouvée : nom + adresse email de contact + source (fichier Drive / fil Gmail).
- Facture trouvée : titre, id Drive, date, montant, praticien, view_url.
- Brouillon créé : id du draft + id du message, objet, destinataire.
- Confirmation que le brouillon a bien été placé dans TRASH (corbeille/poubelle).
- Confirmation explicite : AUCUN email n'a été envoyé.
"""

agent = agents.Agent(
    model="mistral-large-4",
    name="mutuelle-mail-test",
    description="Agent de test one-shot : trouve dans Drive/Gmail la mutuelle (contact) et la facture de gouttiere dentaire de l'utilisateur, cree un BROUILLON de mail a la mutuelle (reception/prise en compte de la facture) puis le met a la corbeille TRASH. N'envoie jamais rien.",
    instructions=INSTRUCTIONS,
    connectors=[agents.connector("gmail"), agents.connector("google_drive_mcp")],
    builtins=agents.Builtins(subagents=False, skills=False, background_processes=False),
    environment=agents.NoSandbox(),
    max_iterations=40,
    first_output_timeout_seconds=900,
)
