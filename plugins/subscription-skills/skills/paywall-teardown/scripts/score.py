#!/usr/bin/env python3
"""Add up a paywall score from the checks in references/scoring.md.

You mark each check full, half or zero; the script does the arithmetic,
applies the Pricing cap and refuses anything the rubric doesn't allow.

Usage:
  python3 score.py --data teardown.json [--previous old-teardown.json]

teardown.json needs:
  "score": {
    "checks": {"headline": "full", "results": "half", ...all 23...},
    "price_conflict": false
  }
price_conflict is false, or a short string saying what contradicts what.
"""

import argparse
import json
import sys

# (dimension key, label, [(check id, points, what it checks)])
RUBRIC = [
    ("value", "Value clarity", [
        ("headline", 5, "Headline states an outcome"),
        ("results", 5, "Value points describe results"),
        ("scannable", 4, "Value block is scannable"),
        ("hero", 3, "Hero is relevant"),
        ("contrast", 3, "Free vs paid or before/after"),
    ]),
    ("pricing", "Pricing clarity", [
        ("period", 6, "Billing period next to every price"),
        ("equivalent", 5, "Longer plan compared per month/week"),
        ("savings", 5, "Savings visible and legible"),
        ("terms", 4, "Trial terms, or the charge today"),
    ]),
    ("hierarchy", "Visual hierarchy", [
        ("dominant_plan", 6, "One plan is dominant"),
        ("scan_path", 5, "Clear scan path to the CTA"),
        ("legibility", 5, "Key text is legible"),
        ("decision_zone", 4, "Plans to CTA is uncluttered"),
    ]),
    ("trust", "Trust & proof", [
        ("social_proof", 6, "Social proof on screen"),
        ("reassurance", 5, "Reassurance next to the CTA"),
        ("trust_axis", 4, "Category trust axis addressed"),
    ]),
    ("cta", "CTA", [
        ("cta_contrast", 5, "CTA has the highest contrast"),
        ("cta_text", 4, "CTA names the outcome"),
        ("cta_width", 3, "CTA is full width"),
        ("cta_position", 3, "CTA visible, in the thumb zone"),
    ]),
    ("offer", "Offer & nudges", [
        ("badge", 5, "Badge on the target plan"),
        ("anchor", 3, "Price anchoring"),
        ("urgency", 2, "Urgency matches the offer"),
    ]),
]
NO_HALF = {"urgency"}      # the rubric gives this check full or zero only
PRICING_CAP = 5
GRADES = [(85, "Strong"), (70, "Solid"), (50, "Leaking"), (0, "Needs work")]  # as in scoring.md


def points(check, mark, worth):
    """Points for one mark: full, half (rounded down) or zero."""
    if mark == "half" and check in NO_HALF:
        raise ValueError('"%s" is full or zero only' % check)
    try:
        return {"full": worth, "half": worth // 2, "zero": 0}[mark]
    except (KeyError, TypeError):
        raise ValueError('"%s" must be full, half or zero, not %r' % (check, mark))


def compute(score):
    """Return {"dimensions", "rows", "total", "capped"} or raise ValueError."""
    score = score or {}
    checks = score.get("checks")
    if not isinstance(checks, dict):
        raise ValueError("score.checks is missing: mark every check, don't pass dimension totals")
    known = {c for _, _, cs in RUBRIC for c, _, _ in cs}
    missing, extra = sorted(known - set(checks)), sorted(set(checks) - known)
    if missing or extra:
        raise ValueError("score.checks: missing %s; unknown %s" % (missing or "none", extra or "none"))
    conflict = score.get("price_conflict")
    if conflict is not False and not (isinstance(conflict, str) and conflict.strip()):
        raise ValueError("score.price_conflict must be false or say what contradicts what")

    dims, rows, capped = [], [], False
    for key, label, cs in RUBRIC:
        got = 0
        for check, worth, text in cs:
            p = points(check, checks[check], worth)
            got += p
            rows.append({"dimension": label, "check": check, "text": text,
                         "mark": checks[check], "points": p, "max": worth})
        if key == "pricing" and conflict and got > PRICING_CAP:
            got, capped = PRICING_CAP, True
        dims.append({"key": key, "label": label, "score": got, "max": sum(w for _, w, _ in cs)})
    return {"dimensions": dims, "rows": rows, "total": sum(d["score"] for d in dims), "capped": capped}


def report(data, previous=None):
    score = data.get("score")
    r = compute(score)
    grade = next(g for floor, g in GRADES if r["total"] >= floor)
    out = ["Total: %d/100 · %s" % (r["total"], grade),
           " · ".join("%s %d/%d" % (d["label"], d["score"], d["max"]) for d in r["dimensions"]), "",
           "| Dimension | Check | Mark | Points |", "|---|---|---|---|"]
    out += ["| %(dimension)s | %(text)s | %(mark)s | %(points)d/%(max)d |" % x for x in r["rows"]]
    if score.get("price_conflict"):
        out += ["", "Prices contradict (%s): Pricing clarity can't go above %d%s." % (
            score["price_conflict"], PRICING_CAP, "" if r["capped"] else " (already at or below)")]
        if not any(str(i.get("priority", "")).lower() == "fix first" for i in data.get("items") or []):
            out.append('Missing: a "Fix first" row for the price conflict.')
    if previous:
        old = compute(previous.get("score"))
        out += ["", "Change: %d -> %d" % (old["total"], r["total"])]
        moved = ["- %s: %s -> %s (%+d)" % (n["text"], o["mark"], n["mark"], n["points"] - o["points"])
                 for o, n in zip(old["rows"], r["rows"]) if o["mark"] != n["mark"]]
        if bool(previous["score"].get("price_conflict")) != bool(score.get("price_conflict")):
            moved.append("- Price conflict: %s" % ("now present" if score.get("price_conflict") else "resolved"))
        out += moved or ["- no check changed"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--previous", help="teardown.json of the earlier version, to list what changed")
    a = ap.parse_args()

    def load(p):
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    try:
        print(report(load(a.data), load(a.previous) if a.previous else None))
    except ValueError as e:
        sys.exit("score error: %s" % e)


if __name__ == "__main__":
    main()
