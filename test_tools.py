import base64

from mistralai import agents

from main import (
    add_records,
    database_stats,
    delete_record,
    export_csv,
    get_record,
    init_database,
    list_records,
    load_csv_base,
    search_records,
    split_export,
    update_record,
)

BASE_CSV = """id;nom;type;adresse;ville;code_postal;pays;tel;mail;contact;site_web;marque_distribuee;derniere_date_publication_marque;source_publication_url;source_url;date_ajout;notes
1;Showroom Exemple;showroom multimarque;10 rue de la Paix;Paris;75002;France;+33 1 42 00 00 00;contact@exemple.fr;Claire Martin;https://exemple.fr;Marque Alpha;2026-01-15;https://alpha.fr/news;https://exemple.fr/brands;2026-11-01;
"""


def ctx(sid: str = "s1") -> agents.ToolCallbackContext:
    return agents.ToolCallbackContext(agents.CallbackSession(id=sid, turn_id="t1"), tool_call_id="c1")


def run() -> None:
    c = ctx()

    # init
    r = init_database(c)
    assert r["row_count"] == 0 and "marque_distribuee" in r["columns"], r
    try:
        init_database(c)
        raise AssertionError("ToolError attendu (déjà initialisée)")
    except agents.ToolError as e:
        assert "déjà initialisée" in str(e), e

    # load base from Drive
    r = load_csv_base(c, file_id="f1", file_name="base-showrooms-part-1.csv", csv_base64=base64.b64encode(BASE_CSV.encode()).decode())
    assert r["added"] == 1 and r["total_rows"] == 1, r
    # doublon au rechargement
    r = load_csv_base(c, file_id="f1", file_name="base-showrooms-part-1.csv", csv_base64=base64.b64encode(BASE_CSV.encode()).decode())
    assert r["added"] == 0 and r["duplicates_skipped"] == 1, r

    # add records
    r = add_records(
        c,
        records=[
            {"nom": "Atelier Mode", "type": "showroom multimarque", "adresse": "5 rue de Turenne", "ville": "Paris", "pays": "France", "tel": "+33 1 44 00 00 00", "mail": "hello@ateliermode.fr", "marque_distribuee": "Marque Beta", "derniere_date_publication_marque": "2026-02-20", "source_publication_url": "https://beta.fr/presse", "source_url": "https://ateliermode.fr"},
            {"nom": "Atelier Mode", "ville": "Paris", "marque_distribuee": "Marque Beta"},  # doublon
            {"nom": "Atelier Mode", "ville": "Paris", "marque_distribuee": "Marque Gamma", "mail": "non trouvé", "tel": "non trouvé"},
        ],
    )
    assert r["added"] == 2 and len(r["duplicates_skipped"]) == 1 and r["row_count"] == 3, r
    try:
        add_records(c, records=[{"nom_bidon": "X"}])
        raise AssertionError("ToolError attendu (champ inconnu)")
    except agents.ToolError as e:
        assert "nom_bidon" in str(e), e
    try:
        add_records(c, records=[{"ville": "Paris"}])
        raise AssertionError("ToolError attendu (nom manquant)")
    except agents.ToolError as e:
        assert "nom" in str(e), e

    # search
    s = search_records(c, query="atelier")
    assert s["matched"] == 2, s
    s = search_records(c, marque="beta")
    assert s["matched"] == 1, s
    s = search_records(c, pays="France", ville="paris")
    assert s["matched"] == 2, s  # la ligne 'Marque Gamma' n'a pas de pays renseigné
    s = search_records(c, query="gamma")
    assert s["matched"] == 1, s

    # list / get / update / delete
    l = list_records(c, limit=2, offset=1)
    assert l["total_rows"] == 3 and l["returned"] == 2, l
    g = get_record(c, record_id=2)
    assert g["found"] and g["record"]["nom"] == "Atelier Mode", g
    u = update_record(c, record_id=2, fields={"mail": "contact@ateliermode.fr", "derniere_date_publication_marque": "2026-03-01"})
    assert u["updated"] and u["record"]["mail"] == "contact@ateliermode.fr", u
    d = delete_record(c, record_id=3)
    assert d["deleted"] and d["row_count"] == 2, d

    # stats
    st = database_stats(c)
    assert st["row_count"] == 2 and st["missing_or_non_trouve"]["tel"] == 0, st

    # export / split
    e = export_csv(c)
    assert e["returned_rows"] == 2 and e["csv"].startswith("id;nom;type;"), e
    lines = e["csv"].strip().split("\n")
    assert len(lines) == 3, lines
    sp = split_export(c, part_rows=1)
    assert sp["part_count"] == 2 and sp["parts"][0]["export_hint"] == "export_csv(start_row=0, end_row=1)", sp
    e2 = export_csv(c, start_row=1, end_row=99)
    assert e2["returned_rows"] == 1 and e2["truncated"] is False, e2

    print("ALL TOOL TESTS PASSED")


if __name__ == "__main__":
    run()
