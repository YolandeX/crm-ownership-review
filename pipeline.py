"""Daily read-only scan, durable local journal, and the explicit approval path."""
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sources import accounts, account, request, scrape, unwrap
from matching import build, canonical, digest, protected, compare, parent_options, norm

DATA = Path(__file__).resolve().parent / "local"
DATA.mkdir(exist_ok=True, mode=0o700)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db_for(token):
    db = sqlite3.connect(DATA / (digest(token)[:20] + ".sqlite"), timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS scans (stamp TEXT, report TEXT);
        CREATE TABLE IF NOT EXISTS decisions
        (key TEXT PRIMARY KEY, stamp TEXT, state TEXT, title TEXT, kind TEXT,
         detail TEXT, new_id TEXT, proposal TEXT);
    """)
    return db


def read_inputs(token):
    locations = scrape()
    rows = accounts(token)
    ids = {str(a.get("id") or a.get("account_id")) for a in rows}
    missing = {str(a["parent_id"]) for a in rows if a.get("parent_id") not in (None, "")} - ids
    unresolved = []
    for ident in sorted(missing):
        try:
            extra = account(token,ident)
        except ValueError as exc:
            if "HTTP 404" not in str(exc):
                raise
            unresolved.append(ident)
            continue
        if isinstance(extra,dict) and str(extra.get("id") or extra.get("account_id")) == ident:
            rows.append(extra)
        else:
            unresolved.append(ident)
    return dict(web=locations,rows=rows,options=parent_options(locations,rows),unresolved=unresolved)


def remembered(db, inputs):
    prior = latest(db)
    if prior and prior.get("parent_name"):
        for option in inputs["options"]:
            if (option["eligible"] and str(option["id"]) == str(prior["parent"])
                    and norm(option["name"]) == norm(prior["parent_name"])):
                return option["id"]
    return None


def save_scan(db, inputs, chosen):
    result = build(inputs["web"], inputs["rows"], chosen)
    result["stamp"] = now()
    with db:
        db.execute("INSERT INTO scans VALUES (?,?)", (result["stamp"], json.dumps(result)))
    return result


def scan(token, db):
    inputs = read_inputs(token)
    chosen = remembered(db,inputs)
    if chosen is None:
        raise ValueError("Confirm the parent once in the review app before scheduling scans.")
    return save_scan(db,inputs,chosen)


def latest(db):
    row = db.execute("SELECT report FROM scans ORDER BY rowid DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None


def history(db):
    return {r["key"]: dict(r) for r in db.execute("SELECT * FROM decisions ORDER BY rowid DESC")}


def record(db, p, state, detail="", new_id=None):
    with db:
        db.execute("UPDATE decisions SET state=?, stamp=?, detail=?, new_id=? WHERE key=?",
                   (state, now(), detail, json.dumps(new_id) if new_id is not None else None, p["key"]))


def reserve(db, p, state, detail):
    with db:
        db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?)",
                   (p["key"],now(),state,p["title"],p["kind"],detail,None,json.dumps(p)))


def reject(db, p, reason):
    reserve(db, p, "Rejected", reason)


def verify(token, ident, payload):
    live = account(token, ident)
    errors = [k for k, v in payload.items() if live.get(k) != v and str(live.get(k)) != str(v)]
    if errors:
        raise ValueError("Recheck CRM fields: " + ", ".join(errors))


def unchanged(token, row, mapping):
    live = canonical(account(token, row["id"]), mapping)
    if live != row:
        raise ValueError("Record changed since scan. Refresh before deciding.")
    return live


def patch(token, ident, payload):
    request(token, "/" + str(ident), "PATCH", json=payload)
    verify(token, ident, payload)


def approve(db, token, report, p, comment):
    """Called only by the approval button. Never automatically retry a POST."""
    if not p["payload"] or p not in report["items"]:
        raise ValueError("No actionable proposal.")
    m, old, kind, payload = report["mapping"], p["old"], p["kind"], p["payload"]
    if report["stamp"] != latest(db)["stamp"]:
        raise ValueError("Scan has changed. Reload before deciding.")
    if "parent_id" in payload:
        target = canonical(account(token, report["parent"]), m)
        if (str(target["id"]) != str(report["parent"]) or norm(target["name"]) != norm(report.get("parent_name"))
                or norm(target["status"]) == "inactive" or target["duplicate_of_account"] or target["chow_current_account"]):
            raise ValueError("Parent identity changed. Run a new scan.")
    if old:
        unchanged(token, old, m)
    if kind in ("Reparent","CHOW") and protected(old) is not (kind == "CHOW"):
        raise ValueError("Billing rule changed. Refresh.")
    if kind == "Duplicate":
        unchanged(token, p["related"][0], m)
    creating = kind in ("Create","Check creation","CHOW")
    if creating:
        current = [canonical(r,m) for r in accounts(token)]
        known = {a["id"] for a in p["related"] + ([old] if old else [])}
        if any(a["id"] not in known and a["status"] != "Inactive" and not a["chow_current_account"]
               and compare(p["site"],a)[0] >= 2 for a in current):
            raise ValueError("New candidate found. Refresh before creating.")
    reserve(db, p, "Applying", comment)
    created = None
    try:
        if creating:
            result = unwrap(request(token, method="POST", json=payload))
            created = result.get(m["id"]) or result.get("id") or result.get("account_id")
            if not created:
                raise ValueError("Create response has no ID. Inspect CRM before any retry.")
            record(db,p,"Created",comment,created)
            verify(token, created, payload)
            if kind == "CHOW":
                unchanged(token, old, m)
                patch(token,old["id"],{"chow_current_account":created})
        else:
            patch(token,old["id"],payload)
        record(db,p,"Applied",comment,created)
    except Exception as error:
        record(db,p,"Check CRM",comment + " | " + str(error),created)
        raise


def resume_link(db, token, item, m):
    """Explicit recovery if creation succeeded but linking was interrupted."""
    p = json.loads(item["proposal"])
    old, created = p["old"], json.loads(item["new_id"])
    if item["kind"] != "CHOW" or not created or item["state"] not in ("Created","Check CRM"):
        raise ValueError("Check the journal before recovery.")
    verify(token,created,p["payload"])
    live = canonical(account(token,old["id"]),m)
    if str(live["chow_current_account"]) != str(created):
        unchanged(token,old,m)
        if protected(old) is not True:
            raise ValueError("Billing has changed.")
        patch(token,old["id"],{"chow_current_account":created})
    record(db,p,"Applied","Verified CHOW link",created)


if __name__ == "__main__":
    token = os.environ["BELLHAVEN_TOKEN"].strip()
    result = scan(token, db_for(token))
    print(result["stamp"], result["locations"], "locations,",result["accounts"],"accounts")
