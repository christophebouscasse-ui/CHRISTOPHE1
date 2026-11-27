import base64

from mistralai import agents

from main import (
    Aggregation,
    add_rows,
    aggregate_by_group,
    describe_columns,
    export_csv,
    filter_rows,
    load_csv_dataset,
    preview_rows,
    split_dataset,
)

CSV = """region;ville;montant;date_vente;client
Nord;Lille;12000;2025-01-10;Alice
Sud;Marseille;9500;2025-01-12;Bob
Nord;Lille;15000;2025-02-03;Chloe
Sud;Nice;8000;2025-02-14;
Nord;Dunkerque;7000;2025-03-01;David
Sud;Marseille;11000;2025-03-05;Emma
"""


def ctx(sid: str = "s1") -> agents.ToolCallbackContext:
    return agents.ToolCallbackContext(agents.CallbackSession(id=sid, turn_id="t1"), tool_call_id="c1")


def run() -> None:
    c = ctx()
    r = load_csv_dataset(c, file_id="f1", file_name="ventes.csv", csv_base64=base64.b64encode(CSV.encode()).decode())
    assert r["loaded_rows"] == 6 and r["truncated"] is False, r
    cols = {col["name"]: col for col in r["columns"]}
    assert "montant" in cols and "region" in cols, cols

    d = describe_columns(c)
    by = {col["column"]: col for col in d["columns"]}
    assert by["montant"]["min"] == 7000 and by["montant"]["max"] == 15000, by["montant"]
    assert by["client"]["null"] == 1, by["client"]

    p = preview_rows(c, n=2)
    assert p["returned"] == 2 and p["rows"][0]["ville"] == "Lille", p

    f = filter_rows(c, column="region", operator="eq", value="Nord")
    assert f["matched_rows"] == 3, f
    f = filter_rows(c, column="montant", operator="ge", value=9500)
    assert f["matched_rows"] == 4, f
    f = filter_rows(c, column="client", operator="is_null")
    assert f["matched_rows"] == 1, f
    f = filter_rows(c, column="ville", operator="contains", value="LILL")
    assert f["matched_rows"] == 2, f
    try:
        filter_rows(c, column="inconnue", operator="eq", value="x")
        raise AssertionError("ToolError attendu")
    except agents.ToolError as e:
        assert "inconnue" in str(e), e

    a = aggregate_by_group(
        c,
        group_by=["region"],
        aggregations=[Aggregation(column="montant", function="sum"), Aggregation(column="montant", function="mean"), Aggregation(column="ville", function="nunique")],
    )
    rows = {row["region"]: row for row in a["rows"]}
    assert a["total_groups"] == 2, a
    assert rows["Nord"]["montant__sum"] == 34000, rows["Nord"]
    assert rows["Sud"]["montant__sum"] == 28500, rows["Sud"]
    assert rows["Sud"]["ville__nunique"] == 2, rows["Sud"]

    try:
        add_rows(c, rows=[{"region": "Est", "zzz": "x"}])
        raise AssertionError("ToolError attendu")
    except agents.ToolError as e:
        assert "inconnues" in str(e), e
    add = add_rows(c, rows=[{"region": "Est", "ville": "Strasbourg", "montant": "20000", "date_vente": "2025-04-01", "client": "Zoe"}])
    assert add["added"] == 1 and add["row_count"] == 7, add

    e = export_csv(c, start_row=6, end_row=7)
    assert e["returned_rows"] == 1 and "Strasbourg" in e["csv"], e
    assert e["csv"].splitlines()[0].startswith("region"), e["csv"]
    e2 = export_csv(c)
    assert e2["returned_rows"] == 7 and e2["truncated"] is False and e2["suggested_file_name"] == "ventes-export.csv", e2

    big = "region;ville;montant;date_vente;client\n" + "".join(
        f"R{i % 5};V{i};{100 + i};2025-01-{(i % 28) + 1:02d};C{i}\n" for i in range(250)
    )
    c2 = ctx("s2")
    load_csv_dataset(c2, file_id="f2", file_name="gros.csv", csv_base64=base64.b64encode(big.encode()).decode())
    sp = split_dataset(c2, part_rows=100)
    assert sp["part_count"] == 3 and sp["total_rows"] == 250, sp
    assert sp["parts"][0]["suggested_file_name"] == "gros-part-1.csv", sp["parts"][0]
    assert sp["parts"][0]["csv"].count("\n") == 101, sp["parts"][0]["csv"]
    assert sp["parts"][2]["row_count"] == 50, sp["parts"][2]

    print("test_tools: OK")


run()
