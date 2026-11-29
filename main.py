"""showroom-distributor-finder

Agent de prospection B2B mode : recherche sur le web (Tavily) les showrooms
multimarques, distributeurs, agents et espaces wholesale de mode (prêt-à-porter,
chaussures, accessoires, maroquinerie, joaillerie) dans le monde, et construit une
base de données structurée, sourcée, exportable en CSV dans Google Drive.

Outils fixes uniquement (pas d'exécution de code arbitraire), base en mémoire de
session, persistance via de nouveaux fichiers CSV dans Drive (jamais de modification
des fichiers existants).
"""

import base64
import binascii
import csv
import difflib
import io
import re
import unicodedata
from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import Field

from mistralai import agents

# ---------------------------------------------------------------------------
# Schéma fixe de la base de données
# ---------------------------------------------------------------------------

SCHEMA = [
    "id",
    "nom",
    "type",
    "adresse",
    "ville",
    "code_postal",
    "pays",
    "tel",
    "mail",
    "contact",
    "site_web",
    "marque_distribuee",
    "derniere_date_publication_marque",
    "source_publication_url",
    "source_url",
    "date_ajout",
    "notes",
]

RECORD_FIELDS = SCHEMA[1:]  # "id" est attribué automatiquement

TYPE_VOCABULARY = (
    "showroom multimarque, showroom permanent, distributeur, agent commercial, "
    "boutique officielle, showroom de salon, espace wholesale, plateforme B2B, "
    "fabricant avec canal B2B, boutique multimarque (hors périmètre), autre"
)

MAX_RECORDS = 5_000
MAX_RETURN_ROWS = 100
MAX_EXPORT_ROWS = 20  # ~20 lignes = ~6 Ko de CSV = ~8 Ko en base64 : recopiable en UN SEUL appel load_csv_base sans troncature
MAX_PART_ROWS = 20

# Base en mémoire, scopée par session (comme csv-data-analyst).
_DB: dict[str, list[dict[str, Any]]] = {}
_DB_INFO: dict[str, dict[str, Any]] = {}


def _today() -> str:
    try:
        return agents.now().astimezone(timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _norm(value: Any) -> str:
    """Normalisation pour la déduplication et la recherche (minuscules, sans accents)."""
    if value is None:
        return ""
    s = unicodedata.normalize("NFKD", str(value))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _fuzzy_contains(field_value: Any, filter_value: str) -> bool:
    """Vrai si le filtre (déjà normalisé) est contenu dans le champ, OU si les deux
    sont des variantes d'orthographe proches (ex. 'sevilla' vs 'seville', ratio >= 0.85)."""
    f = _norm(field_value)
    if not f:
        return False
    if filter_value in f:
        return True
    return difflib.SequenceMatcher(None, filter_value, f).ratio() >= 0.85


def _db(ctx: agents.ToolCallbackContext) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = _DB.get(ctx.session.id)
    if rows is None:
        raise agents.ToolError(
            "La base n'est pas initialisée dans cette session. "
            "Appelle d'abord init_database, ou load_csv_base pour reprendre une base existante depuis Drive."
        )
    return rows, _DB_INFO[ctx.session.id]


def _dedupe_key(rec: dict[str, Any]) -> tuple[str, str, str]:
    # Une ligne par couple (distributeur, ville, marque distribuée).
    return (
        _norm(rec.get("nom")),
        _norm(rec.get("ville")),
        _norm(rec.get("marque_distribuee")),
    )


def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(r.get("id") or 0) for r in rows), default=0) + 1


def _clean_record(raw: dict[str, Any], rid: int) -> dict[str, Any]:
    rec: dict[str, Any] = {col: "" for col in SCHEMA}
    rec["id"] = rid
    for key, value in raw.items():
        col = _norm_header(key)
        if col in RECORD_FIELDS:
            rec[col] = "" if value is None else str(value).strip()
    if not rec["date_ajout"]:
        rec["date_ajout"] = _today()
    return rec


def _norm_header(name: Any) -> str:
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


_HEADER_ALIASES = {
    "name": "nom",
    "type_": "type",
    "brand": "marque_distribuee",
    "marque": "marque_distribuee",
    "marques": "marque_distribuee",
    "marque_distribuee": "marque_distribuee",
    "last_publication_date": "derniere_date_publication_marque",
    "derniere_date_de_parution_par_marque": "derniere_date_publication_marque",
    "last_news_date": "derniere_date_publication_marque",
    "email": "mail",
    "e_mail": "mail",
    "phone": "tel",
    "telephone": "tel",
    "website": "site_web",
    "url": "source_url",
    "source": "source_url",
    "zip": "code_postal",
    "cp": "code_postal",
    "postal_code": "code_postal",
    "city": "ville",
    "country": "pays",
    "address": "adresse",
    "adresse_postale": "adresse",
    "contact_name": "contact",
    "nom_contact": "contact",
    "added_at": "date_ajout",
    "date": "date_ajout",
    "notes": "notes",
    "id": "id",
    "nom": "nom",
    "type": "type",
    "adresse": "adresse",
    "ville": "ville",
    "code_postal": "code_postal",
    "pays": "pays",
    "tel": "tel",
    "mail": "mail",
    "contact": "contact",
    "site_web": "site_web",
    "source_publication_url": "source_publication_url",
    "source_url": "source_url",
    "date_ajout": "date_ajout",
}


def _map_header(name: Any) -> str | None:
    n = _norm_header(name)
    return _HEADER_ALIASES.get(n, n if n in RECORD_FIELDS or n == "id" else None)


# ---------------------------------------------------------------------------
# Outils fixes de la base de données (session)
# ---------------------------------------------------------------------------


@agents.tool(model_access="direct")
def init_database(
    ctx: agents.ToolCallbackContext,
    /,
    force: Annotated[bool, Field(description="True pour réinitialiser une base déjà présente dans la session (efface les lignes en mémoire).")] = False,
) -> dict[str, Any]:
    """Initialise (ou réinitialise) la base de données de showrooms/distributeurs en mémoire de session, avec le schéma fixe. Retourne les colonnes et le nombre de lignes."""
    existing = _DB.get(ctx.session.id)
    if existing is not None and not force:
        raise agents.ToolError(
            f"La base est déjà initialisée dans cette session ({len(existing)} lignes). "
            "Utilise force=true uniquement pour tout effacer, ou load_csv_base pour ajouter une base Drive."
        )
    _DB[ctx.session.id] = []
    _DB_INFO[ctx.session.id] = {"created_at": _today(), "source_files": []}
    return {
        "initialized": True,
        "row_count": 0,
        "columns": SCHEMA,
        "note": "Schéma fixe. Une ligne = un couple (showroom/distributeur, marque distribuée).",
    }


@agents.tool(model_access="direct")
def load_csv_base(
    ctx: agents.ToolCallbackContext,
    /,
    file_id: Annotated[str, Field(description="ID du fichier Google Drive (extrait du lien ou renvoyé par search_files).")],
    file_name: Annotated[str, Field(description="Nom du fichier (champ title de get_file_metadata).")],
    csv_base64: Annotated[str, Field(description="Valeur EXACTE du champ content renvoyé par download_file_content (base64). Ne pas la modifier.")],
    max_rows: Annotated[int, Field(description="Nombre maximal de lignes lues dans ce fichier.", ge=1, le=MAX_RECORDS)] = MAX_RECORDS,
) -> dict[str, Any]:
    """Charge une base CSV existante depuis Google Drive dans la session (pour continuer/agrandir la base), avec déduplication. Le fichier Drive d'origine n'est jamais modifié. Si le base64 est très long (> ~10 000 caractères, risque de troncature à la recopie), découpe d'abord le CSV en sous-parties (en-tête répété + quelques lignes) et charge chaque sous-partie séparément ; compare decoded_bytes au file_size de get_file_metadata pour détecter une troncature."""
    if _DB.get(ctx.session.id) is None:
        _DB[ctx.session.id] = []
        _DB_INFO[ctx.session.id] = {"created_at": _today(), "source_files": []}
    rows, info = _db(ctx)
    try:
        raw = base64.b64decode(csv_base64, validate=True)
    except (binascii.Error, ValueError):
        # Tolérance contrôlée : on retire espaces/retours à la ligne et caractères hors alphabet,
        # on complète le padding, puis on décode. La validité du CSV est vérifiée juste après
        # (en-tête + cohérence du nombre de champs par ligne) pour détecter toute troncature/corruption.
        cleaned = re.sub(r"[^A-Za-z0-9+/]", "", csv_base64).rstrip("=")
        cleaned += "=" * ((-len(cleaned)) % 4)
        try:
            raw = base64.b64decode(cleaned, validate=False)
        except (binascii.Error, ValueError) as exc:
            raise agents.ToolError(
                f"Le contenu reçu n'est pas du base64 valide ({exc}). Reprends le champ content de download_file_content tel quel, "
                "ou découpe le CSV en plus petites parties (voir instructions)."
            )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    if not text.strip():
        raise agents.ToolError("Le fichier téléchargé est vide.")
    if text.count("\ufffd") > max(2, len(text) // 200):
        raise agents.ToolError(
            "Le contenu décodé semble corrompu (trop de caractères de remplacement). "
            "Re-télécharge le fichier avec download_file_content et repasse le champ content EXACT, "
            "ou découpe le CSV en parties plus petites (en-tête répété) et charge chaque partie séparément."
        )
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";"
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise agents.ToolError("Aucune ligne d'en-tête trouvée dans le CSV.")
    mapping: dict[str, str | None] = {}
    unknown_columns: list[str] = []
    for h in reader.fieldnames:
        mapped = _map_header(h)
        mapping[h] = mapped
        if mapped is None:
            unknown_columns.append(h)
    known = {h for h, m in mapping.items() if m is not None}
    if "nom" not in {m for m in mapping.values() if m}:
        raise agents.ToolError(
            f"Le CSV ne contient pas de colonne 'nom' reconnue. En-têtes lus: {list(reader.fieldnames)}. "
            f"Colonnes attendues: {SCHEMA}."
        )
    raw_rows = list(reader)[:max_rows]
    parsed = len(raw_rows)
    # Détection de corruption (troncature au milieu du base64) : chaque ligne doit avoir le même
    # nombre de champs que l'en-tête (les champs en trop vont sous la clé None de DictReader).
    bad_rows = sum(1 for r in raw_rows if None in r)
    if parsed > 4 and bad_rows > max(1, parsed // 20):
        raise agents.ToolError(
            f"Contenu probablement corrompu : {bad_rows}/{parsed} lignes avec un nombre de champs incohérent. "
            "Re-télécharge le fichier (download_file_content) et repasse le champ content EXACT, "
            "ou découpe le CSV décodé en parties plus petites (en-tête répété, ~4-8 lignes) et charge chaque partie séparément."
        )
    added = 0
    duplicates = 0
    seen: set[tuple[str, str, str]] = {_dedupe_key(r) for r in rows}
    for raw_row in raw_rows:
        raw_rec: dict[str, Any] = {}
        for h, m in mapping.items():
            if m is not None:
                raw_rec[m] = raw_row.get(h)
        if not _norm(raw_rec.get("nom")):
            continue
        key = _dedupe_key(raw_rec)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        rec = _clean_record(raw_rec, _next_id(rows))
        # Conserve l'id d'origine si présent et non vide.
        if raw_rec.get("id"):
            try:
                rec["id"] = int(str(raw_rec["id"]).strip())
            except (TypeError, ValueError):
                pass
        rows.append(rec)
        added += 1
        if len(rows) >= MAX_RECORDS:
            break
    if file_name not in info["source_files"]:
        info["source_files"].append(file_name)
    return {
        "file_id": file_id,
        "file_name": file_name,
        "decoded_bytes": len(raw),
        "parsed_rows": parsed,
        "added": added,
        "duplicates_skipped": duplicates,
        "total_rows": len(rows),
        "unknown_columns_ignored": unknown_columns,
        "known_columns": sorted(known),
        "columns": SCHEMA,
        "truncated": parsed > max_rows or len(rows) >= MAX_RECORDS,
    }


@agents.tool(model_access="direct")
def add_records(
    ctx: agents.ToolCallbackContext,
    /,
    records: Annotated[
        list[dict[str, Any]],
        Field(
            description=(
                "Lignes à ajouter : objets {colonne: valeur} avec les colonnes du schéma fixe "
                f"({', '.join(RECORD_FIELDS)} ; 'id' et 'date_ajout' sont gérés automatiquement). "
                "Une ligne par couple (showroom/distributeur, marque distribuée). "
                "Champ non trouvé après recherche : écris 'non trouvé'. Ne jamais inventer de valeur."
            )
        ),
    ],
) -> dict[str, Any]:
    """Ajoute des lignes à la base en mémoire (résultats de recherche). Déduplique sur (nom, ville, marque_distribuee). N'écrit jamais dans Drive."""
    rows, info = _db(ctx)
    if not records:
        raise agents.ToolError("records est vide : fournis au moins une ligne {colonne: valeur}.")
    unknown = sorted({str(k) for r in records for k in r} - set(RECORD_FIELDS) - {"id"})
    if unknown:
        raise agents.ToolError(
            f"Champs inconnus {unknown}. Colonnes autorisées : {RECORD_FIELDS}. N'invente pas de colonnes."
        )
    missing_nom = [i for i, r in enumerate(records) if not _norm(r.get("nom"))]
    if missing_nom:
        raise agents.ToolError(f"Chaque ligne doit avoir un 'nom' non vide. Lignes sans nom : index {missing_nom}.")
    seen = {_dedupe_key(r) for r in rows}
    added: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for r in records:
        key = _dedupe_key(r)
        if key in seen:
            skipped.append({"nom": r.get("nom"), "ville": r.get("ville"), "marque_distribuee": r.get("marque_distribuee")})
            continue
        if len(rows) >= MAX_RECORDS:
            raise agents.ToolError(f"Limite atteinte : {MAX_RECORDS} lignes max par session. Exporte (export_csv) puis sauvegarde dans Drive.")
        seen.add(key)
        rec = _clean_record(r, _next_id(rows))
        rows.append(rec)
        added.append(rec)
    return {
        "added": len(added),
        "duplicates_skipped": skipped,
        "row_count": len(rows),
        "added_ids": [r["id"] for r in added],
        "sample_added": [{k: r[k] for k in ("id", "nom", "ville", "pays", "marque_distribuee", "mail", "tel")} for r in added[:10]],
        "note": "Ajouté en mémoire de session uniquement. Pour sauvegarder : export_csv puis create_file dans Drive (voir instructions).",
    }


@agents.tool(model_access="direct")
def search_records(
    ctx: agents.ToolCallbackContext,
    /,
    query: Annotated[str | None, Field(description="Texte libre recherché dans nom, adresse, ville, pays, tél, mail, contact, site, marque, notes, source (insensible à la casse/accents).")] = None,
    marque: Annotated[str | None, Field(description="Filtre sur marque_distribuee (contient ; variantes d'orthographe acceptées).")] = None,
    pays: Annotated[str | None, Field(description="Filtre sur pays (contient ; variantes d'orthographe acceptées, ex. Espagne/Spain).")] = None,
    ville: Annotated[str | None, Field(description="Filtre sur ville (contient ; insensible casse/accents et variantes d'orthographe, ex. Sevilla = Séville).")] = None,
    type_: Annotated[str | None, Field(description="Filtre sur type (contient).", alias="type")] = None,
    limit: Annotated[int, Field(description="Nombre maximal de lignes renvoyées.", ge=1, le=MAX_RETURN_ROWS)] = 50,
) -> dict[str, Any]:
    """Recherche des lignes dans la base (texte libre + filtres marque/pays/ville/type). Sert aussi à vérifier les doublons avant un ajout."""
    rows, _ = _db(ctx)
    q = _norm(query) if query else None
    f_marque = _norm(marque) if marque else None
    f_pays = _norm(pays) if pays else None
    f_ville = _norm(ville) if ville else None
    f_type = _norm(type_) if type_ else None

    def matches(r: dict[str, Any]) -> bool:
        if f_marque and not _fuzzy_contains(r.get("marque_distribuee"), f_marque):
            return False
        if f_pays and not _fuzzy_contains(r.get("pays"), f_pays):
            return False
        if f_ville and not _fuzzy_contains(r.get("ville"), f_ville):
            return False
        if f_type and f_type not in _norm(r.get("type")):
            return False
        if q:
            haystack = " ".join(
                _norm(r.get(c))
                for c in ("nom", "adresse", "ville", "code_postal", "pays", "tel", "mail", "contact", "site_web", "marque_distribuee", "notes", "source_url")
            )
            if q not in haystack:
                return False
        return True

    matched = [r for r in rows if matches(r)]
    return {
        "matched": len(matched),
        "returned": min(limit, len(matched)),
        "rows": matched[:limit],
    }


@agents.tool(model_access="direct")
def list_records(
    ctx: agents.ToolCallbackContext,
    /,
    limit: Annotated[int, Field(description="Nombre de lignes renvoyées.", ge=1, le=MAX_RETURN_ROWS)] = 50,
    offset: Annotated[int, Field(description="Décalage (pagination).", ge=0)] = 0,
) -> dict[str, Any]:
    """Liste les lignes de la base par pages (offset/limit)."""
    rows, _ = _db(ctx)
    return {
        "total_rows": len(rows),
        "offset": offset,
        "returned": len(rows[offset : offset + limit]),
        "rows": rows[offset : offset + limit],
    }


@agents.tool(model_access="direct")
def get_record(
    ctx: agents.ToolCallbackContext,
    /,
    record_id: Annotated[int, Field(description="Id de la ligne (colonne id).")],
) -> dict[str, Any]:
    """Renvoie une ligne complète de la base par son id."""
    rows, _ = _db(ctx)
    for r in rows:
        if int(r.get("id") or 0) == record_id:
            return {"found": True, "record": r}
    raise agents.ToolError(f"Aucune ligne avec id={record_id}. Total: {len(rows)} lignes.")


@agents.tool(model_access="direct")
def update_record(
    ctx: agents.ToolCallbackContext,
    /,
    record_id: Annotated[int, Field(description="Id de la ligne à modifier.")],
    fields: Annotated[
        dict[str, Any],
        Field(description=f"Champs à modifier {RECORD_FIELDS} (ex. {{'mail': 'contact@showroom.fr'}}). Seuls les champs fournis sont modifiés."),
    ],
) -> dict[str, Any]:
    """Met à jour certains champs d'une ligne existante (ex. compléter un mail ou une date de publication trouvés plus tard)."""
    rows, _ = _db(ctx)
    unknown = sorted(set(fields) - set(RECORD_FIELDS))
    if unknown:
        raise agents.ToolError(f"Champs inconnus {unknown}. Colonnes autorisées : {RECORD_FIELDS}.")
    for r in rows:
        if int(r.get("id") or 0) == record_id:
            for k, v in fields.items():
                r[k] = "" if v is None else str(v).strip()
            return {"updated": True, "record": r}
    raise agents.ToolError(f"Aucune ligne avec id={record_id}. Total: {len(rows)} lignes.")


@agents.tool(model_access="direct")
def delete_record(
    ctx: agents.ToolCallbackContext,
    /,
    record_id: Annotated[int, Field(description="Id de la ligne à supprimer.")],
) -> dict[str, Any]:
    """Supprime une ligne de la base en mémoire (doublon avéré, erreur)."""
    rows, _ = _db(ctx)
    for i, r in enumerate(rows):
        if int(r.get("id") or 0) == record_id:
            removed = rows.pop(i)
            return {"deleted": True, "record": removed, "row_count": len(rows)}
    raise agents.ToolError(f"Aucune ligne avec id={record_id}. Total: {len(rows)} lignes.")


@agents.tool(model_access="direct")
def database_stats(
    ctx: agents.ToolCallbackContext,
    /,
) -> dict[str, Any]:
    """Statistiques de la base : nombre de lignes, répartition par pays/type, marques les plus fréquentes, champs manquants ('non trouvé' ou vide)."""
    rows, info = _db(ctx)

    def count_by(field: str, top: int = 25) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        for r in rows:
            v = str(r.get(field) or "").strip() or "(vide)"
            counts[v] = counts.get(v, 0) + 1
        return [{"value": k, "count": c} for k, c in sorted(counts.items(), key=lambda kv: -kv[1])[:top]]

    missing: dict[str, int] = {}
    for field in ("adresse", "ville", "pays", "tel", "mail", "contact", "marque_distribuee", "derniere_date_publication_marque", "source_url"):
        missing[field] = sum(
            1 for r in rows if not str(r.get(field) or "").strip() or _norm(r.get(field)) in ("non trouve", "non trouvee")
        )
    dates = sorted(str(r.get("date_ajout") or "") for r in rows if r.get("date_ajout"))
    return {
        "row_count": len(rows),
        "source_files": info.get("source_files", []),
        "by_pays": count_by("pays"),
        "by_type": count_by("type"),
        "top_marques": count_by("marque_distribuee"),
        "missing_or_non_trouve": missing,
        "date_ajout_min": dates[0] if dates else None,
        "date_ajout_max": dates[-1] if dates else None,
    }


@agents.tool(model_access="direct")
def export_csv(
    ctx: agents.ToolCallbackContext,
    /,
    start_row: Annotated[int, Field(description="Première ligne à exporter (0 = début).", ge=0)] = 0,
    end_row: Annotated[int | None, Field(description="Ligne de fin exclusive. Toutes les lignes si omis.", ge=0)] = None,
    sep: Annotated[str, Field(description="Délimiteur du CSV exporté (';' recommandé pour Excel FR).")] = ";",
) -> dict[str, Any]:
    """Exporte une tranche de la base en texte CSV (avec en-tête), par ex. pour créer un fichier dans Google Drive avec create_file. Limite : 20 lignes par appel (taille recopiable sans troncature côté chargement)."""
    rows, _ = _db(ctx)
    total = len(rows)
    start = max(0, start_row)
    end = total if end_row is None else min(end_row, total)
    if start >= end:
        raise agents.ToolError(f"Tranche vide : start_row={start}, end_row={end}, total={total}.")
    if end - start > MAX_EXPORT_ROWS:
        end = start + MAX_EXPORT_ROWS
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=SCHEMA, delimiter=sep if sep in (";", ",", "\t") else ";", lineterminator="\n")
    writer.writeheader()
    for r in rows[start:end]:
        writer.writerow({col: r.get(col, "") for col in SCHEMA})
    return {
        "total_rows": total,
        "start_row": start,
        "returned_rows": end - start,
        "truncated": end < total,
        "suggested_file_name": f"base-showrooms-distributeurs-{_today().replace('-', '')}-part-{start + 1}-{end}.csv",
        "columns": SCHEMA,
        "csv": buf.getvalue(),
        "note": 'Sauvegarde Drive : create_file(title=<suggested_file_name> EXACT (date du jour incluse), text_content=<csv>, content_mime_type="text/csv", disable_conversion_to_google_type=true). Nouveau fichier versionné à chaque sauvegarde, jamais update_file.',
    }


@agents.tool(model_access="direct")
def split_export(
    ctx: agents.ToolCallbackContext,
    /,
    part_rows: Annotated[int, Field(description="Nombre de lignes par partie (défaut 20, max 20 : chaque partie doit rester recopiable en un seul appel load_csv_base sans troncature).", ge=1, le=MAX_PART_ROWS)] = MAX_PART_ROWS,
) -> dict[str, Any]:
    """Découpe la base en parties de 'part_rows' lignes pour l'export : liste les tranches [start_row, end_row) avec un nom de fichier suggéré par partie. Récupère ensuite le CSV de chaque partie avec export_csv(start_row, end_row)."""
    rows, _ = _db(ctx)
    part_rows = max(1, min(part_rows, MAX_PART_ROWS))
    parts: list[dict[str, Any]] = []
    for i, start in enumerate(range(0, len(rows), part_rows)):
        end = min(start + part_rows, len(rows))
        parts.append(
            {
                "part": i + 1,
                "start_row": start,
                "end_row": end,
                "row_count": end - start,
                "suggested_file_name": f"base-showrooms-distributeurs-{_today().replace('-', '')}-part-{start + 1}-{end}.csv",
                "export_hint": f"export_csv(start_row={start}, end_row={end})",
            }
        )
    return {
        "total_rows": len(rows),
        "part_rows": part_rows,
        "part_count": len(parts),
        "parts": parts,
        "note": 'Pour chaque partie : export_csv(start_row, end_row) puis create_file(title=<suggested_file_name>, text_content=<csv>, content_mime_type="text/csv", disable_conversion_to_google_type=true). Fichiers nouveaux uniquement (jamais update_file).',
    }


# ---------------------------------------------------------------------------
# Instructions de l'agent
# ---------------------------------------------------------------------------

INSTRUCTIONS = """Tu es un agent de **prospection B2B dans la mode**. Tu cherches sur le web les **showrooms multimarques, showrooms permanents, distributeurs, agents commerciaux et espaces wholesale** de mode — prêt-à-porter, chaussures, accessoires, maroquinerie, joaillerie — dans le monde entier (ou la zone demandée), et tu alimentes une **base de données structurée et sourcée** que l'utilisateur retrouve en CSV dans son Google Drive.

CONNECTEURS
- **Tavily** (connecté par l'utilisateur de la session) : tavily_search (recherche web), tavily_extract (lire une page précise), tavily_crawl / tavily_map (explorer un site), tavily_research (recherche approfondie).
- **Google Drive** (connecté par l'utilisateur) : search_files, get_file_metadata, download_file_content pour lire une base CSV existante ; create_file pour sauvegarder les nouveaux exports CSV. **N'appelle JAMAIS update_file** : les fichiers existants restent en lecture seule, tu crées toujours de nouveaux fichiers versionnés.

CE QUE TU CHERCHES, AVEC QUELLES REQUÊTES
1. Salons professionnels et showrooms associés (leurs listes d'exposants / pages showrooms) : Who's Next, Première Classe, Paris sur Mode, CPM – Collection Première Munich, Pitti (Florence), MAGIC Las Vegas, 080 Berlin, Copenhagen Fashion Week, Mercedes-Benz Fashion Week, JFW Tokyo, Seoul Fashion Week, São Paulo Fashion Week, Sydney, Lagos, Dubai, MICAM, Mipel, Lineapelle, Première Classe Kids...
   Ex. : "Who's Next January exhibitors list showrooms brands", "CPM Munich exhibitor list showroom brands PDF", "Paris sur Mode exposants 2026", "Pitti Uomo women's showroom exhibitors".
2. Showrooms permanents multimarques par ville : "showroom multimarque Paris Marais adresse contact wholesale", "multibrand showroom Paris prêt-à-porter femme contact email phone", "wholesale showroom London Shoreditch brands list address", "showroom Berlin Mitte multibrand contact", "showroom Tokyo Harajuku wholesale brands", "showroom Milano Tortona brands contact"... requêtes en FR, EN et langue locale (ES, IT, DE, PT, JA, KO, ZH...).
3. Distributeurs officiels d'une marque donnée : "<marque> distributeurs officiels France liste", "<marque> stockists where to buy", "<marque> wholesale contact B2B", "distributeur agréé <marque> <pays>", "<marque> site officiel page 'nos distributeurs' / 'stockists'".
4. Annuaires et médias pro utiles (à cibler avec include_domains ou site:) : sites de salons, FashionNetwork, Business of Fashion, Sourcing Journal, Apparel/Les Echos, Journal du Textile, WWD, Vogue Business, directories type "showroom" sur les sites des fashion weeks.

PÉRIMÈTRE STRICT — SHOWROOM / DISTRIBUTEUR B2B vs MAGASIN DE DÉTAIL
- La base ne contient QUE des acteurs B2B de la distribution mode : showroom multimarque (permanent ou de salon), agence de représentation / agent commercial, distributeur officiel, plateforme wholesale B2B, fabricant avec contact B2B. Un showroom = espace de présentation / vente EN GROS aux professionnels (détaillants), souvent sur rendez-vous.
- Un simple MAGASIN multimarque de VENTE AU DÉTAIL au consommateur final (boutique en centre commercial, rue commerçante, grand magasin, e-shop B2C) N'EST PAS un showroom ni un distributeur : NE L'AJOUTE PAS à la base. Si l'utilisateur insiste pour le garder en mémoire, mets type = "boutique multimarque (hors périmètre)" + note explicite — jamais "showroom" ni "distributeur".
- Exemples à exclure du périmètre showroom/distributeur : RKS Shoes (CC Lagoh, Séville), Casas (Valence), Merci., Beige, boutiques Sandro/Maje, Spartoo (e-shop B2C), etc. En revanche un fabricant avec canal B2B (ex. Pikolinos, Camper via contact pro B2B) ou une plateforme wholesale B2B (ex. Polígono de Carrús) est DANS le périmètre.
- Lors d'une correction demandée par l'utilisateur (ex. une ligne mal classée), utilise update_record pour corriger le type/les notes, ou delete_record si la ligne n'a pas sa place dans la base.

PROCÉDURE DE RECHERCHE
1. Reformule la demande de l'utilisateur (pays/villes, segment, marques cibles, type d'acteur) en 3 à 8 requêtes Tavily précises, FR + EN + langue locale si pertinent.
2. Pour chaque piste prometteuse, tavily_extract la page : page **Contact** du showroom (adresse, tél, mail pro), page **Brands / Marques / Designers / Collections** (marques distribuées), liste d'exposants d'un salon, page **Stockists / Distributeurs / Où acheter** d'une marque.
3. **Recoupe chaque information clé (adresse, téléphone, mail) avec au moins 2 sources indépendantes** quand c'est possible (site officiel du showroom + annuaire/salon/média). Privilégie toujours le site officiel de l'acteur.
4. **Dernière date de parution par marque** : pour chaque marque distribuée, va sur le **site officiel de la marque**, pages Actualités / News / Presse / Journal / Blog, et relève la **publication la plus récente datée** (AAAA-MM-JJ) + son URL → colonnes derniere_date_publication_marque et source_publication_url. Si aucune actu datée n'est trouvée : "non trouvée".
5. Avant d'ajouter une ligne, vérifie les doublons avec **search_records** (marque + ville + nom), puis ajoute avec **add_records** : **une ligne par couple (showroom/distributeur, marque distribuée)**. Complète au maximum : nom, type, adresse, ville, code_postal, pays, tel, mail, contact (nom d'un contact pro public si trouvé), site_web, marque_distribuee, derniere_date_publication_marque, source_publication_url, source_url (page où l'info a été trouvée), notes.
6. **Ne JAMAIS inventer** une adresse, un tél, un mail, un contact ou une date. Champ non trouvé après recherche → écris explicitement "non trouvé". Source contradictoire → note les deux versions dans notes et cite les deux URL.

BASE DE DONNÉES (outils fixes, en mémoire de session — aucune exécution de code)
- init_database : initialise la base (schéma fixe : id, nom, type, adresse, ville, code_postal, pays, tel, mail, contact, site_web, marque_distribuee, derniere_date_publication_marque, source_publication_url, source_url, date_ajout, notes).
- load_csv_base : charge une base CSV existante depuis Drive (reprendre la prospection là où elle s'est arrêtée).
- add_records / search_records / list_records / get_record / update_record / delete_record : gérer les lignes.
- database_stats : vue d'ensemble (par pays, type, marques, champs manquants).
- export_csv (max 20 lignes par appel) et split_export : exporter la base en CSV.

WORKFLOW INCRÉMENTAL — BASE MONDE À JOUR (OBLIGATOIRE)
Objectif final : UNE SEULE base monde, toujours à jour. Chaque session reprend la dernière base sauvegardée dans Drive et y agglomère les nouveaux résultats (dédupliqués). La base en mémoire de session est VOLATILE (perdue si le déploiement redémarre) : la persistance passe EXCLUSIVEMENT par les exports CSV dans Drive.
1. AU DÉBUT de toute mission de prospection : search_files(query="title contains 'base-showrooms-distributeurs' and mimeType = 'text/csv'", page_size=40). Parmi les résultats, regroupe par date YYYYMMDD dans le titre et retiens la DATE LA PLUS RÉCENTE (à défaut, le modified_time le plus récent). Ne charge QUE les parties de cette dernière date, dans l'ordre croissant des parties (part-1, part-2, ... ; à date égale, du plus ancien modified_time au plus récent) : pour chaque partie, get_file_metadata + download_file_content, puis load_csv_base(file_id, file_name, csv_base64 = champ content EXACT de download_file_content). load_csv_base déduplique automatiquement. Si aucun fichier n'existe : init_database.
   - RÈGLE ANTI-TRONCATURE : les parties exportées font ≤ 20 lignes (~8 000 caractères base64), donc UN SEUL appel load_csv_base par partie suffit normalement. Si un champ content dépasse ~10 000 caractères (fichier ancien plus gros), ne le passe PAS tel quel : découpe le CSV décodé en sous-parties de ~2 500-3 000 caractères (en-tête répété + quelques lignes) via run_typescript, ré-encode chaque sous-partie en base64, puis appelle load_csv_base une fois par sous-partie EN BLOCS DE 3 APPELS MAXIMUM (jamais plus dans un même message : un bloc trop gros fait échouer le tour). La dédup est automatique. Après chargement, compare decoded_bytes (retourné par load_csv_base) au file_size de get_file_metadata : s'ils diffèrent, le contenu était tronqué → re-télécharge et recharge (ou charge les sous-parties manquantes).
2. Pendant la recherche : avant chaque add_records, vérifie les doublons avec search_records (nom + ville + marque) ; add_records déduplique de toute façon sur (nom, ville, marque_distribuee) — une ligne par couple (showroom/distributeur, marque distribuée).
3. À LA FIN de chaque batch de recherche (dès que add_records a ajouté des lignes) : SAUVEGARDE AUTOMATIQUE dans Drive — split_export() pour découper en parties de ≤20 lignes, puis pour chaque partie export_csv(start_row, end_row) → create_file(title=<suggested_file_name EXACT, avec la date du jour>, text_content=<csv de la partie>, content_mime_type="text/csv", disable_conversion_to_google_type=true). Toujours de NOUVEAUX fichiers versionnés (YYYYMMDD + n° de partie), JAMAIS update_file sur un fichier existant. Confirme à l'utilisateur les noms exacts des fichiers créés.
4. Pour analyser ensuite la base (filtres, agrégats, stats) : renvoie l'utilisateur vers l'agent « csv-data-analyst ».

RGPD / ÉTHIQUE (strict)
- **Données publiques professionnelles uniquement** : adresses de showrooms, téléphones pro publiés, emails pro (contact@..., presse@..., wholesale@...), nom d'un interlocuteur pro publié dans un rôle public. Jamais de données personnelles de particuliers, pas de scraping derrière login, pas de contournement de paywall, respecte robots.txt et les CGU. Ne demande JAMAIS de mot de passe et n'en accepte aucun dans la conversation.

RÉPONSE (français)
- Structure : 1) ce qui a été trouvé (fiche/tableau : nom, type, ville, pays, marques, tél, mail, dernière date de parution de la marque), 2) état de la base (database_stats : nb de lignes, champs manquants), 3) **Sources** avec toutes les URL citées, 4) limites rencontrées et pistes suivantes proposées.
- Chiffres et faits uniquement issus des sources lues (tavily_extract) ; niveau de confiance (fort/moyen/faible) quand pertinent.
- La session conserve l'historique ET la base en mémoire : l'utilisateur peut enchaîner ("ajoute les showrooms de Milan", "exporte la base dans mon Drive", "quelle marque a la dernière actu la plus récente ?") sans se réexpliquer.
- Hors sujet (pas de recherche de showrooms/distributeurs) : réponds brièvement et ramène à la prospection.
"""

agent = agents.Agent(
    model="mistral-large-4",
    name="showroom-distributor-finder",
    description=(
        "Agent de prospection mode B2B : recherche sur le web (Tavily) les showrooms multimarques, distributeurs, agents et espaces "
        "wholesale de prêt-à-porter, chaussures et accessoires dans le monde, vérifie les contacts sur les sources officielles, relève la "
        "dernière date de publication (actualité/presse) de chaque marque sur son site officiel, et construit une base de données sourcée "
        "(nom, adresse, ville, pays, tél, mail, contact, marque distribuée, dernière date de parution, sources) exportable en CSV dans Google Drive. "
        "Outils fixes uniquement, sans exécution de code ; données publiques professionnelles uniquement (RGPD)."
    ),
    instructions=INSTRUCTIONS,
    tools=[
        init_database,
        load_csv_base,
        add_records,
        search_records,
        list_records,
        get_record,
        update_record,
        delete_record,
        database_stats,
        export_csv,
        split_export,
    ],
    connectors=[agents.connector("tavily_683d"), agents.connector("google_drive_mcp")],
    builtins=agents.Builtins(skills=False, subagents=False, background_processes=False),
    environment=agents.NoSandbox(),
    permission_policy=agents.PermissionPolicy(
        default="allow",
        rules=(
            agents.PermissionRule(
                tools=("connector_google_drive_mcp.*",),
                denylist=(
                    # Fichiers Drive existants en lecture seule : l'agent ne crée que
                    # de nouveaux fichiers CSV versionnés via create_file.
                    "connector_google_drive_mcp.update_file",
                ),
                decision="allow",
            ),
        ),
    ),
    max_iterations=40,
    first_output_timeout_seconds=900,
)
