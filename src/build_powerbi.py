"""Write the Power BI project in pbi/.   python -m src.build_powerbi

Open pbi/trials.pbip in Power BI Desktop and press Refresh. Names are short
because Windows limits how long a file path can be. Rebuilding overwrites
changes made in Desktop, so build first and edit after.
"""
import shutil
import uuid

from .bi_pages import PAGES
from .bi_visuals import DEF, INK, MODEL, PBI, REPORT, RUST, SCHEMA, TEAL, save
from .export_bi import OUT

MIN_TRIALS = 30


# ---------- data model ----------
TABLES = {
    "Trials": ("trials.csv", [("NCT ID", "string"), ("Title", "string"), ("Start year", "int64"), ("Phase", "string"),
                              ("Sponsor", "string"), ("Cancer type", "string"), ("Status", "string"),
                              ("Is finished", "int64"), ("Is stopped early", "int64")]),
    "Phase": ("phase.csv", [("Phase", "string"), ("Order", "int64")]),
    "Sponsor": ("sponsor.csv", [("Sponsor", "string"), ("Order", "int64")]),
    "Cancer type": ("cancer_type.csv", [("Cancer type", "string"), ("Order", "int64")]),
    "Reason": ("reason.csv", [("Reason", "string"), ("Order", "int64")]),
    "Trial reasons": ("trial_reasons.csv", [("NCT ID", "string"), ("Reason", "string"), ("Words", "string")]),
    "Model results": ("model.csv", [("Model", "string"), ("Order", "int64"), ("ROC-AUC", "string"), ("PR-AUC", "string"),
                                    ("Brier score", "string"), ("Top share", "double"), ("Top low", "double"), ("Top high", "double")]),
    "Calibration": ("calibration.csv", [("Risk group", "int64"), ("Predicted", "double"), ("Actual", "double"),
                                        ("Actual low", "double"), ("Actual high", "double")]),
    "Drivers": ("drivers.csv", [("Feature", "string"), ("Drop", "double")]),
    "India": ("india.csv", [("Site group", "string"), ("Order", "int64"), ("Registered", "int64"), ("Finished", "int64"), ("Stopped", "int64"),
                            ("Interval", "string"), ("Share", "double"), ("Low", "double"), ("High", "double"),
                            ("Unknown", "double"), ("Phase 3", "double"), ("Industry", "double")]),
    "Facts": ("facts.csv", [("Fact", "string"), ("Value", "string")]),
    "Cohort": ("cohort.csv", [("Step", "string"), ("Count", "int64"), ("Order", "int64")]),
    "Banned": ("banned.csv", [("Left out of the model", "string"), ("Why", "string"), ("Order", "int64")]),
}
# many side -> one side
RELATIONS = [(("Trials", x), (x, x)) for x in ("Phase", "Sponsor", "Cancer type")] + \
            [(("Trial reasons", "NCT ID"), ("Trials", "NCT ID")), (("Trial reasons", "Reason"), ("Reason", "Reason"))]
SORTED = {("Phase", "Phase"), ("Sponsor", "Sponsor"), ("Cancer type", "Cancer type"), ("Reason", "Reason"), ("Model results", "Model"),
          ("India", "Site group"), ("Cohort", "Step"), ("Banned", "Left out of the model")}
HIDDEN = {("Trials", c) for c in ("Phase", "Sponsor", "Cancer type", "Is finished", "Is stopped early")} | \
         {(t, "Order") for t, _ in SORTED}


def wilson_dax(sign, k="Stopped early", n="Finished trials"):
    """95% Wilson interval, the same formula as src/quality_report.py."""
    return f"""VAR n = [{n}]
VAR z = 1.96
VAR p = DIVIDE([{k}], n)
VAR mid = DIVIDE(p + DIVIDE(z * z, 2 * n), 1 + DIVIDE(z * z, n))
VAR half = DIVIDE(z * SQRT(DIVIDE(p * (1 - p), n) + DIVIDE(z * z, 4 * n * n)), 1 + DIVIDE(z * z, n))
RETURN IF(n >= {MIN_TRIALS}, mid {sign} half)"""


CITED = ("Trials giving reason", "Stopped early")


def by_sponsor(name):
    return f'CALCULATE([Share giving reason], REMOVEFILTERS(Sponsor), Sponsor[Sponsor] = "{name}")'


MEASURES = [
    ("Registered trials", "COUNTROWS(Trials)", "#,0"),
    ("Finished trials", "SUM(Trials[Is finished])", "#,0"),
    ("Stopped early", "SUM(Trials[Is stopped early])", "#,0"),
    ("Share stopped early", f"IF([Finished trials] >= {MIN_TRIALS}, DIVIDE([Stopped early], [Finished trials]))", "0.0%"),
    ("Lower 95% limit", wilson_dax("-"), "0.0%"),
    ("Upper 95% limit", wilson_dax("+"), "0.0%"),
    ("95% interval", 'IF(ISBLANK([Lower 95% limit]), "Fewer than 30 trials", '
                     'FORMAT([Lower 95% limit], "0.0%") & " to " & FORMAT([Upper 95% limit], "0.0%"))', None),
    ("Share of registered", f"IF([Registered trials] >= {MIN_TRIALS}, DIVIDE([Stopped early], [Registered trials]))", "0.0%"),
    # Why they stop. The reason filter does not reach Trials, so [Stopped early] stays the full group.
    ("Trials giving reason", "DISTINCTCOUNT('Trial reasons'[NCT ID])", "#,0"),
    ("Share giving reason", f"IF([Stopped early] >= {MIN_TRIALS}, DIVIDE([Trials giving reason], [Stopped early]))", "0.0%"),
    ("Reason lower limit", wilson_dax("-", *CITED), "0.0%"),
    ("Reason upper limit", wilson_dax("+", *CITED), "0.0%"),
    ("Reason 95% interval", 'FORMAT([Reason lower limit], "0.0%") & " to " & FORMAT([Reason upper limit], "0.0%")', None),
    ("Industry giving reason", by_sponsor("Industry"), "0.0%"),
    ("Universities giving reason", by_sponsor("Universities, hospitals and other"), "0.0%"),
    # Fixed results, read from saved files.
    ("Riskiest 10% share", "SUM('Model results'[Top share])", "0.0%"),
    ("Riskiest 10% lower limit", "SUM('Model results'[Top low])", "0.0%"),
    ("Riskiest 10% upper limit", "SUM('Model results'[Top high])", "0.0%"),
    ("Actual share", "SUM(Calibration[Actual])", "0.0%"),
    ("Actual lower limit", "SUM(Calibration[Actual low])", "0.0%"),
    ("Actual upper limit", "SUM(Calibration[Actual high])", "0.0%"),
    ("Predicted risk", "SUM(Calibration[Predicted])", "0.0%"),
    ("Drop in PR-AUC", "SUM(Drivers[Drop])", "0.000"),
    ("India group share", "SUM(India[Share])", "0.0%"),
    ("India group lower limit", "SUM(India[Low])", "0.0%"),
    ("India group upper limit", "SUM(India[High])", "0.0%"),
    ("Phase 3 share", "SUM(India[Phase 3])", "0%"),
    ("Industry share", "SUM(India[Industry])", "0%"),
    ("Trials at this step", "SUM(Cohort[Count])", "#,0"),
] + [(f, f'LOOKUPVALUE(Facts[Value], Facts[Fact], "{f}")', None) for f in (
    "Riskiest 10% that stopped early", "All test trials that stopped early", "Early stops found in riskiest 10%", "ROC-AUC (guessing scores 0.5)")]


TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number"}


def q(name):
    return f"'{name}'" if not name.isalnum() else name


def table_tmdl(name, file, cols):
    out = [f"table {q(name)}", ""]
    if name == "Trials":
        for m, dax, fmt in MEASURES:
            lines = dax.split("\n")
            out += [f"\tmeasure {q(m)} = {dax}"] if len(lines) == 1 else \
                   [f"\tmeasure {q(m)} ="] + ["\t\t\t" + x for x in lines]
            out += ([f"\t\tformatString: {fmt}"] if fmt else []) + [""]
    for c, kind in cols:
        out += [f"\tcolumn {q(c)}", f"\t\tdataType: {kind}"]
        if (name, c) in HIDDEN:
            out.append("\t\tisHidden")
        if kind == "int64":
            out.append("\t\tformatString: " + ("0" if c in ("Start year", "Risk group", "Order") else "#,0"))
        if kind == "double":
            out.append("\t\tformatString: " + ("0.000" if c == "Drop" else "0%"))
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if (name, c) in SORTED:
            out.append("\t\tsortByColumn: Order")
        out.append("")
    types = ", ".join(f'{{"{c}", {TYPES[k]}}}' for c, k in cols)
    out += [f"\tpartition {q(name)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Source = Csv.Document(File.Contents("{OUT / file}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "\t\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f'\t\t\t\t    Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")', "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(out)


def model():
    save(MODEL / "definition.pbism", {"$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json",
                                      "version": "4.2", "settings": {}})
    d = MODEL / "definition"
    save(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    save(d / "model.tmdl", "model Model\n\tculture: en-GB\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
         "\tsourceQueryCulture: en-GB\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
         "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "".join(f"ref table {q(t)}\n" for t in TABLES))
    # Each query holds its own file path. A shared folder parameter sometimes stopped
    # the refresh with "A cyclic reference was encountered during evaluation".
    save(d / "relationships.tmdl", "\n".join(
        f"relationship {uuid.uuid5(uuid.NAMESPACE_URL, '.'.join(many))}\n\tfromColumn: {q(many[0])}.{q(many[1])}\n\ttoColumn: {q(one[0])}.{q(one[1])}\n"
        for many, one in RELATIONS))
    for name, (file, cols) in TABLES.items():
        save(d / "tables" / f"{name}.tmdl", table_tmdl(name, file, cols))


def report():
    save(PBI / "trials.pbip", {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                               "artifacts": [{"report": {"path": "trials.Report"}}], "settings": {"enableAutoRecovery": True}})
    save(REPORT / "definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
                                      "version": "4.0", "datasetReference": {"byPath": {"path": "../trials.SemanticModel"}}})
    d = REPORT / "definition"
    save(d / "version.json", {"$schema": DEF + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    save(REPORT / "StaticResources" / "RegisteredResources" / "theme.json", {
        "name": "Trials", "dataColors": [TEAL, RUST, "#6D8980", "#C1804E", "#34534A"],
        "background": "#FFFFFF", "foreground": INK, "tableAccent": TEAL,
        "textClasses": {"label": {"fontFace": "Segoe UI", "color": INK}, "title": {"fontFace": "Segoe UI Semibold", "color": INK}}})
    save(d / "report.json", {
        "$schema": DEF + "report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": "theme.json", "type": "RegisteredResources",
                                            "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"}}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": "theme.json", "path": "theme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True}})
    pages = [build() for build in PAGES]
    save(d / "pages" / "pages.json", {"$schema": DEF + "pagesMetadata/1.0.0/schema.json", "pageOrder": pages, "activePageName": pages[0]})


def main():
    for old in (REPORT, MODEL):
        if old.exists():
            shutil.rmtree(old)
    model(); report()
    longest = max(len(str(p)) for p in PBI.rglob("*") if p.is_file())
    print(f"Wrote {PBI / 'trials.pbip'}. Longest path: {longest} characters.")
    if longest >= 260:
        raise SystemExit("A path is too long for Power BI Desktop. Move the project to a shorter folder.")


if __name__ == "__main__":
    main()
