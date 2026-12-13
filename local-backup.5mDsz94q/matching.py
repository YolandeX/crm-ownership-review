"""Deterministic evidence and proposals. All decisions belong to the reviewer."""
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher

ALIASES = {
    "id": ("id", "account_id"), "name": ("name", "account_name"),
    "street": ("street", "address", "street_address", "address_line1", "billing_street"),
    "city": ("city", "billing_city"), "state": ("state", "billing_state"),
    "zip": ("zip", "zip_code", "postal_code", "billing_zip"),
    "care": ("care_offerings", "care_types", "services", "care_type"),
}
EXTRA = ("parent_id", "status", "note", "duplicate_of_account", "chow_current_account",
         "lifetime_revenue", "outstanding_ar")
SHORT = dict(street="st", road="rd", avenue="ave", boulevard="blvd", lane="ln",
             drive="dr", court="ct", way="way", highway="hwy", circle="cir",
             parkway="pkwy", north="n", south="s", east="e", west="w",
             northeast="ne", northwest="nw", southeast="se", southwest="sw",
             place="pl", terrace="ter", route="rte", center="ctr", centre="ctr")
THRESHOLD = 0.86


def norm(val):
    return " ".join(re.findall(r"[a-z0-9]+", str(val or "").lower().replace("&", " and ")))


def street(val):
    return " ".join(SHORT.get(w, w) for w in norm(val).split())


def schema(rows):
    keys = set().union(*(r.keys() for r in rows))
    mapping = {k: next((v for v in choices if v in keys), None) for k, choices in ALIASES.items()}
    missing = [k for k, v in mapping.items() if not v and k != "care"]
    missing += [k for k in ("parent_id", "status") if k not in keys]
    if missing:
        raise ValueError("Unmapped CRM fields: " + ", ".join(missing) +
                         ". Available fields: " + ", ".join(sorted(keys)))
    return {k: v for k, v in mapping.items() if v}


def canonical(r, m):
    return {**{k: r.get(v) for k, v in m.items()}, **{k: r.get(k) for k in EXTRA}}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def protected(r):
    try:
        numbers = [Decimal(str(r[k]).replace(",", "").replace("$", ""))
                   for k in ("lifetime_revenue", "outstanding_ar")]
        if not all(x.is_finite() for x in numbers) or numbers[0] < 0:
            return None
        return all(x > 0 for x in numbers)
    except (KeyError, InvalidOperation, TypeError):
        return None


def compare(w, a):
    s, t = street(w["street"]), street(a["street"])
    same_city = norm(w["city"]) == norm(a["city"])
    same_zip = w["zip"][:5] == str(a["zip"])[:5]
    same_state = norm(w["state"]) == norm(a["state"])
    name_match = norm(w["name"]) == norm(a["name"])
    same_number = bool(s and t and s.split()[0].isdigit() and s.split()[0] == t.split()[0])
    similarity = SequenceMatcher(None, s, t).ratio()
    if same_state and s == t and (same_city or same_zip):
        return 3, "Same normalized street and state; city or ZIP agrees."
    if same_state and same_number and same_city and same_zip and similarity >= THRESHOLD:
        return 2, f"Same street number, city, state and ZIP. Street similarity {similarity:.0%}. Check manually."
    if name_match or (same_state and (s == t or same_city or same_zip)):
        return 1, "Name or local geography overlaps. Verify the street and ownership."
    return 0, ""


def build(web, rows):
    m = schema(rows)
    crm = [canonical(r, m) for r in rows]
    parents = [r for r in crm if norm(r["name"]) == "bellhaven senior living"
               and not r["duplicate_of_account"] and r["status"] != "Inactive"]
    if len(parents) != 1:
        raise ValueError("Expected one active Bellhaven Senior Living parent. Check the CRM account name.")
    parent = parents[0]["id"]
    under = lambda r: str(r["parent_id"]) == str(parent)
    eligible = [r for r in crm if r["id"] != parent and not r["chow_current_account"]
                and not r["duplicate_of_account"] and r["status"] != "Inactive"]
    types = {str(r.get("type") or r.get("account_type") or "").lower() for r in rows}
    care_sample = next((a.get("care") for a in crm if a.get("care")), None)
    matches = {w["source"]: sorted([(rank, why, a) for a in eligible
                for rank, why in [compare(w, a)] if rank], key=lambda x: -x[0]) for w in web}
    owners = {}
    for url, candidates in matches.items():
        for rank, _, a in candidates:
            if rank >= 2:
                owners.setdefault(a["id"], set()).add(url)
    held, items = set(), []

    def add(kind, reason, w=None, a=None, payload=None, refs=None):
        refs = refs or []
        identity = [kind, w, a, payload, sorted(str(ref["id"]) for ref in refs), parent]
        items.append(dict(key=digest(identity), kind=kind, reason=reason, site=w, old=a,
                          payload=payload or {}, related=refs, title=(w or a)["name"]))

    for w in web:
        candidates = matches[w["source"]]
        high = [a for rank, _, a in candidates if rank >= 2]
        held.update(a["id"] for a in high)
        new = {m[k]: w[k] for k in ("name", "street", "city", "state", "zip")}
        new.update(parent_id=parent, status="Active")
        if isinstance(care_sample, list):
            new[m["care"]] = w["care"]
        elif isinstance(care_sample, str) and "care" in m:
            new[m["care"]] = ", ".join(w["care"])
        if "facility" in types:
            type_key = next(k for k in ("type","account_type")
                            if any(str(r.get(k,"")).lower()=="facility" for r in rows))
            new[type_key] = next(r[type_key] for r in rows if str(r.get(type_key,"")).lower()=="facility")
        if not high:
            near = [a for _, _, a in candidates if not owners.get(a["id"])]
            inactive = [a for a in crm if a["status"] == "Inactive" and not a["duplicate_of_account"]
                        and not a["chow_current_account"] and compare(w,a)[0] >= 2]
            near.extend(inactive)
            held.update(a["id"] for a in near)
            add("Check creation" if near else "Create",
                "No strong address match. Reject creation if a candidate is the same facility."
                if near else "No active account with matching address or local evidence.",
                w, payload=new, refs=near)
            continue
        if any(len(owners[a["id"]]) > 1 for a in high):
            add("Investigate", "More than one site competes for this account. Resolve before writing.",
                w, refs=high)
            continue
        high.sort(key=lambda a: (compare(w,a)[0], under(a), norm(w["name"]) == norm(a["name"]),
                                 protected(a) is True, str(a["id"])), reverse=True)
        a = high[0]
        level, reason = compare(w,a)
        if len(high) > 1:
            reason += " Multiple candidates. Verify the proposed survivor before any update."
        changes = {}
        for k in ("name", "city", "state", "zip", "street"):
            normalize = street if k == "street" else norm
            if normalize(w[k]) != normalize(a[k]):
                changes[m[k]] = w[k]
        if not under(a):
            lock = protected(a)
            if lock is None:
                add("Investigate", "Cannot establish billing history. No ownership change allowed.", w,a,refs=high[1:])
                continue
            if lock:
                add("CHOW", reason + " Revenue and open AR are positive. Create a new facility and only link the old account.",
                    w,a,new,high[1:])
                continue
            changes["parent_id"] = parent
        if changes:
            add("Reparent" if "parent_id" in changes else "Update", reason, w,a,changes,high[1:])
        else:
            add("Matched", reason, w,a,refs=high[1:])
        for other in high[1:]:
            if (level == compare(w,other)[0] == 3 and under(a) and under(other)
                    and protected(other) is False):
                add("Duplicate", "Same normalized address and parent. Reject if these are distinct facilities at one address. Check names and billing.",
                    w,other,{"duplicate_of_account":a["id"], "status":"Inactive"},[a])
            else:
                add("Investigate", "Possible duplicate or shared address. No automatic deactivation.", w,other,refs=[a])
    for a in eligible:
        if under(a) and a["id"] not in held:
            note = "Not found in current Bellhaven listings. Verify ownership before reassignment."
            if a["status"] == "Needs Review" or note in (a["note"] or ""):
                add("Flagged", "Already flagged for investigation.", a=a)
            else:
                add("Flag for review", "Directory absence alone cannot establish a sale.", a=a,
                    payload={"status":"Needs Review", "note":((a["note"] or "") + "\n" + note).strip()})
    return dict(mapping=m, parent=parent, accounts=len(crm), locations=len(web), items=items)
