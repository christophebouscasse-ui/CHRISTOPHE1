"""Serveur MCP — MCD FRBR de la BnF (data.bnf.fr).

Expose :
- la ressource `mcd://bnf-frbr` : le MCD complet (mcd.md, Merise + Mermaid + mapping RDF) ;
- l'outil `liste_entites` : les entités du MCD ;
- l'outil `recherche_sru` : recherche dans le catalogue BnF via l'API SRU publique
  (https://catalogue.bnf.fr/api/SRU — aucune authentification requise) ;
- l'outil `notice_data_bnf` : notice JSON-LD de data.bnf.fr pour un ARK donné.

Lancement : `python server.py` (stdio) ou via uv : `uv run --with mcp --with httpx server.py`
"""

import json
import pathlib

import httpx
from mcp.server.fastmcp import FastMCP

HERE = pathlib.Path(__file__).resolve().parent
MCD_PATH = HERE / "mcd.md"

mcp = FastMCP("bnf-frbr-mcd")


@mcp.resource("mcd://bnf-frbr", mime_type="text/markdown", description="MCD FRBR/IFLA-LRM de la BnF (data.bnf.fr)")
def mcd_frbr() -> str:
    return MCD_PATH.read_text(encoding="utf-8")


@mcp.tool(description="Liste les entités du MCD FRBR BnF (Oeuvre, Expression, Manifestation, Exemplaire, Agent, Concept, Lieu, Date, Document numerique, Spectacle).")
def liste_entites() -> list[str]:
    text = MCD_PATH.read_text(encoding="utf-8")
    entites = []
    for line in text.splitlines():
        if line.startswith("### E_"):
            entites.append(line.removeprefix("### ").strip())
    return entites


@mcp.tool(description="Recherche dans le catalogue general de la BnF via l'API SRU publique (sans compte). query = requete CQL, ex. : bib.isbn all \"9782070612758\" ou bib.title all \"les miserables\". Retourne le XML Unimarc.")
def recherche_sru(query: str, max_records: int = 5) -> str:
    r = httpx.get(
        "https://catalogue.bnf.fr/api/SRU",
        params={
            "version": "1.2",
            "operation": "searchRetrieve",
            "query": query,
            "maximumRecords": str(max_records),
            "recordSchema": "unimarcxchange",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.text


@mcp.tool(description="Recupere la notice JSON-LD de data.bnf.fr pour un ARK BnF, ex. : 11248/cb11909772t (sans le prefixe ark:/).")
def notice_data_bnf(ark: str) -> str:
    ark = ark.strip().removeprefix("ark:/").strip("/")
    r = httpx.get(
        f"https://data.bnf.fr/ark:/{ark}.json",
        headers={"Accept": "application/json"},
        timeout=30,
    )
    r.raise_for_status()
    return json.dumps(r.json(), ensure_ascii=False, indent=2)[:8000]


if __name__ == "__main__":
    mcp.run()
