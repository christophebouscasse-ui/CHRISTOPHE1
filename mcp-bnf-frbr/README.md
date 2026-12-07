# mcp-bnf-frbr — Serveur MCP du MCD FRBR de la BnF

Petit serveur MCP (stdio) qui expose le **modèle conceptuel FRBR / IFLA LRM de la BnF**
(`data.bnf.fr`) et deux outils de consultation **publics et sans authentification** :
le catalogue (SRU) et les notices data.bnf.fr (JSON-LD).

## Contenu
- `mcd.md` — le MCD complet : entités/attributs, associations Merise avec cardinalités,
  diagramme Mermaid, mapping vers les classes/propriétés RDF de data.bnf.fr.
- `server.py` — le serveur MCP (FastMCP).

## Outils / ressources exposés
| Nom | Type | Description |
|---|---|---|
| `mcd://bnf-frbr` | ressource | Le MCD complet (markdown) |
| `liste_entites` | outil | Liste les entités du MCD |
| `recherche_sru` | outil | `recherche_sru(query, max_records)` — API SRU publique du catalogue BnF, ex. `bib.isbn all "9782070612758"` |
| `notice_data_bnf` | outil | `notice_data_bnf(ark)` — notice JSON-LD, ex. `11248/cb11909772t` |

## Installation / lancement
```bash
# avec uv (recommandé)
uv run --with mcp --with httpx server.py

# ou en environnement virtuel classique
pip install mcp httpx
python server.py
```

## Ajout dans Vibe / Claude Desktop (config MCP)
```json
{
  "mcpServers": {
    "bnf-frbr": {
      "command": "uv",
      "args": ["run", "--with", "mcp", "--with", "httpx", "server.py"],
      "cwd": "/chemin/vers/mcp-bnf-frbr"
    }
  }
}
```

## Exemples de requêtes SRU (index `bib.*`)
- `bib.isbn all "9782070612758"`
- `bib.title all "les miserables" and bib.author all "hugo"`
- `bib.anywhere all "gallica" and bib.doctype all "a"` (livres)

Documentation : https://catalogue.bnf.fr/api/SRU (CQL) · https://data.bnf.fr/semanticweb (modèle de données)
