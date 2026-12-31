"""Building blocks for the Power BI pages: charts, cards, tables and slicers."""
import json

from .config import ROOT

PBI = ROOT / "pbi"
REPORT, MODEL = PBI / "trials.Report", PBI / "trials.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
DEF = SCHEMA + "item/report/definition/"
TEAL, RUST, INK, MUTED, GRID, PALE = "#146A8A", "#AB5119", "#142E42", "#456072", "#DCE6EF", "#F4F7FA"


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content, indent=2)
    path.write_text(text, encoding="utf-8", newline="\n")


lit = lambda v: {"expr": {"Literal": {"Value": v}}}
text = lambda v: lit("'" + v.replace("'", "''") + "'")
yes, no = lit("true"), lit("false")
colour = lambda c: {"solid": {"color": text(c)}}


def field(table, name, measure=False):
    return {"Measure" if measure else "Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def m(name):
    return projection("Trials", name, True)


def projection(table, name, measure=False, label=None):
    p = {"field": field(table, name, measure), "queryRef": f"{table}.{name}", "nativeQueryRef": name}
    return {**p, "displayName": label} if label else p


def visual(page, name, box, kind, roles=None, objects=None, title=None, sort=None, alt=None, fill=None, pad=0):
    x, y, w, h = box
    v = {"visualType": kind, "drillFilterOtherVisuals": True}
    if roles:
        v["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    sides = {k: lit(f"{pad}D") for k in ("top", "bottom", "left", "right")}
    box_style = {
        "title": [{"properties": {"show": yes, "text": text(title), "fontSize": lit("12D"), "fontColor": colour(INK),
                                  "fontFamily": text("Segoe UI Semibold")} if title else {"show": no}}],
        "padding": [{"properties": sides}], "visualHeader": [{"properties": {"show": no}}],
        "background": [{"properties": {"show": yes, "color": colour(fill), "transparency": lit("0D")} if fill else {"show": no}}],
        "border": [{"properties": {"show": yes, "color": colour(GRID), "radius": lit("3D")} if fill else {"show": no}}]}
    if alt:
        box_style["general"] = [{"properties": {"altText": text(alt)}}]
    v["visualContainerObjects"] = box_style
    save(REPORT / "definition" / "pages" / page / "visuals" / name / "visual.json",
         {"$schema": DEF + "visualContainer/2.4.0/schema.json", "name": name,
          "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": y * 10 + x // 100}, "visual": v})


def textbox(page, name, box, runs, fill=None, pad=0):
    visual(page, name, box, "textbox", fill=fill, pad=pad, objects={"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": t, "textStyle": {"fontSize": f"{s}pt", "color": c, "fontFamily": "Segoe UI Semibold" if b else "Segoe UI"}}]}
        for t, s, c, b in runs]}}]})


def error_bars(metric, low="Lower 95% limit", high="Upper 95% limit"):
    """Draw the 95% limits on each bar or point."""
    limit = lambda n: {"expr": field("Trials", n, True)}
    return [{"properties": {"enabled": yes}, "selector": {"metadata": f"Trials.{metric}"}},
            {"properties": {"errorRange": {"kind": "ErrorRange", "explicit": {
                "isRelative": no, "upperBound": limit(high), "lowerBound": limit(low)}}},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 0}}], "metadata": f"Trials.{metric}",
                          "highlightMatching": 1}},
            {"properties": {"barColor": colour(INK), "barWidth": lit("1D"), "markerShow": no},
             "selector": {"metadata": f"Trials.{metric}"}}]


def axis(size=10, **extra):
    return [{"properties": {"showAxisTitle": no, "labelColor": colour(MUTED), "fontSize": lit(f"{size}D"), **extra}}]


LEGEND = [{"properties": {"show": yes, "position": text("Top"), "showTitle": no, "labelColor": colour(MUTED), "fontSize": lit("10D")}}]


def series(name, c):
    return {"properties": {"fill": colour(c)}, "selector": {"metadata": f"Trials.{name}"}}


def bars(page, name, box, category, metrics, title, limits=None, tooltips=(), by_value=True, points=None, inside=True, label_size=9, pair=(TEAL, RUST)):
    """Horizontal bars. category is (table, column). metrics maps each measure to its legend name."""
    first = next(iter(metrics))
    label = {"show": yes, "labelDisplayUnits": lit("1D"), "fontSize": lit(f"{label_size}D"), "color": colour("#FFFFFF" if inside else INK)}
    if inside:
        label["labelPosition"] = text("InsideBase")
    colours = [{"properties": {"defaultColor": colour(TEAL)}}] if len(metrics) == 1 else \
        [series(k, c) for k, c in zip(metrics, pair)]
    objects = {"categoryAxis": axis(9, maxMarginFactor=lit("50L"), **({"innerPadding": lit("12L")} if len(metrics) > 1 else {})), "valueAxis": axis(show=no, start=lit("0D"), gridlineShow=no),
               "labels": [{"properties": label}], "dataPoint": colours + (points or [])}
    if len(metrics) > 1:
        objects["legend"] = LEGEND
    if limits:
        objects["error"] = error_bars(first, *limits)
    visual(page, name, box, "clusteredBarChart",
           {"Category": [projection(*category)], "Y": [projection("Trials", k, True, v) for k, v in metrics.items()],
            **({"Tooltips": [m(t) for t in tooltips]} if tooltips else {})},
           objects, title, (field("Trials", first, True), "Descending") if by_value else (field(*category), "Ascending"),
           f"Bar chart of {title.lower()}", "#FFFFFF", 5)


def lines(page, name, box, category, metrics, title, tooltips=(), limits=None):
    first = next(iter(metrics))
    objects = {"dataPoint": [series(k, c) for k, c in zip(metrics, (TEAL, RUST))], "legend": LEGEND,
               "categoryAxis": axis(axisType=text("Categorical")), "valueAxis": axis(start=lit("0D"), gridlineColor=colour(GRID)),
               "lineStyles": [{"properties": {"showMarker": yes, "strokeWidth": lit("2D")}}]}
    if limits:
        objects["error"] = error_bars(first, *limits)
    visual(page, name, box, "lineChart",
           {"Category": [projection(*category)], "Y": [projection("Trials", k, True, v) for k, v in metrics.items()],
            **({"Tooltips": [m(t) for t in tooltips]} if tooltips else {})},
           objects, title, (field(*category), "Ascending"), f"Line chart of {title.lower()}", "#FFFFFF", 5)


def table(page, name, box, columns, title, sort=None, widths=None, wrap=True):
    """columns: (table, column) pairs, or (table, column, label)."""
    objects = {"columnHeaders": [{"properties": {"fontSize": lit("10D"), "fontColor": colour(INK), "backColor": colour(PALE), "wordWrap": yes}}],
               "values": [{"properties": {"fontSize": lit("10D"), "fontColorPrimary": colour(INK), "fontColorSecondary": colour(INK),
                                          "backColorPrimary": colour("#FFFFFF"), "backColorSecondary": colour("#FFFFFF"),
                                          "wordWrap": yes if wrap else no}}],
               "grid": [{"properties": {"rowPadding": lit("3D"), "gridVertical": no, "gridHorizontalColor": colour(GRID)}}],
               "total": [{"properties": {"totals": no}}]}
    if widths:
        objects["columnWidth"] = [{"properties": {"value": lit(f"{w}D")}, "selector": {"metadata": f"{c[0]}.{c[1]}"}}
                                  for c, w in zip(columns, widths)]
    visual(page, name, box, "tableEx", {"Values": [projection(c[0], c[1], label=c[2] if len(c) > 2 else None) for c in columns]},
           objects, title, (field(*sort), "Ascending") if sort else None, f"Table of {title.lower()}", "#FFFFFF", 5)


def slicer(page, name, box, table, column):
    visual(page, name, box, "slicer", {"Values": [projection(table, column)]},
           {"data": [{"properties": {"mode": text("Dropdown")}}],
            "header": [{"properties": {"show": yes, "text": text(column), "fontColor": colour(INK), "textSize": lit("11D")}}],
            "items": [{"properties": {"fontColor": colour(INK), "textSize": lit("11D")}}]}, pad=4)


def card(page, name, box, measure, title=None, size=22):
    default = {"id": "default"}
    visual(page, name, box, "cardVisual", {"Data": [projection("Trials", measure, True)]},
           {"value": [{"properties": {"fontSize": lit(f"{size}D"), "fontColor": colour(INK), "labelDisplayUnits": lit("1D")}, "selector": default}],
            "label": [{"properties": {"show": no}, "selector": default}],
            "outline": [{"properties": {"show": no}, "selector": default}],
            "fillCustom": [{"properties": {"show": yes, "fillColor": colour(PALE), "transparency": lit("0D")}, "selector": default}],
            "padding": [{"properties": {"paddingUniform": lit("0D")}, "selector": default}]}, title or measure, fill=PALE, pad=6)


def new_page(name, title, heading, subheading, charts=(), filters=None):
    """Page settings and heading. Clicking a chart filters the others.
    Power BI's default only highlights, which leaves the old labels showing."""
    page = {"$schema": DEF + "page/2.0.0/schema.json", "name": name, "displayName": title, "displayOption": "FitToPage",
            "height": 720, "width": 1280}
    if charts:
        page["visualInteractions"] = [{"source": a, "target": b, "type": "DataFilter"} for a in charts for b in charts if a != b]
    if filters:
        page["filterConfig"] = {"filters": filters}
    save(REPORT / "definition" / "pages" / name / "page.json", page)
    textbox(name, "head", (32, 10, 1216, 72), [(heading, 24, INK, True), (subheading, 11, MUTED, False)])


def only(table_name, column, values):
    """A filter that keeps the given values."""
    f = field(table_name, column)
    short = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}
    return {"name": "keep_" + column.lower().replace(" ", "_"), "field": f, "type": "Categorical", "filter": {
        "Version": 2, "From": [{"Name": "t", "Entity": table_name, "Type": 0}],
        "Where": [{"Condition": {"In": {"Expressions": [short], "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in values]}}}]}}


def footer(page, words):
    textbox(page, "foot", (32, 696, 1216, 24), [(words, 9, MUTED, False)])
