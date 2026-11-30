# mutuelle-mail-test-agent

Agent one-shot de TEST (neuf envoi reel) :

1. Recherche dans Google Drive + Gmail la mutuelle de l'utilisateur (nom + adresse email de contact).
2. Recherche la facture de gouttiere dentaire (date, montant, praticien, n°).
3. Redige un mail en francais a la mutuelle : "avez-vous bien recu la facture, est-elle prise en compte, sinon merci de la prendre en compte".
4. Cree un BROUILLON Gmail (create_draft) — jamais send_email / send_draft.
5. Met le brouillon a la corbeille : label_message(messageId, ["TRASH"]).
6. Retourne le bilan complet en francais.

Deploiement : branche `mutuelle-mail-test` du repo christophebouscasse-ui/CHRISTOPHE1, deploiement `mutuelle-mail-test` (hardened).
