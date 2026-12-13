import json
import os
import streamlit as st
from pipeline import db_for, latest, history, approve, reject, resume_link, read_inputs, remembered, save_scan
from matching import digest

st.set_page_config(page_title="Bellhaven | Ownership review", page_icon="🏡", layout="wide")
st.caption("BELLHAVEN SENIOR LIVING   /   SALES OPERATIONS")
st.title("Ownership review")
token = os.getenv("BELLHAVEN_TOKEN", "").strip()
if not token:
    token = st.sidebar.text_input("Personal CRM token", type="password",
                                  help="Paste the token only, without the Bearer prefix.").strip()
if not token:
    st.info("Paste your personal CRM token in the sidebar, then select Run read-only scan.")
    st.stop()
db = db_for(token)
scope = digest(token)[:20]
if st.session_state.get("active_workspace") != scope:
    st.session_state.pop("parent_review",None)
    st.session_state["active_workspace"] = scope
run_scan = st.sidebar.button("Run read-only scan", type="primary", use_container_width=True)
change_parent = latest(db) is not None and st.sidebar.button("Review parent again")
if run_scan or change_parent:
    st.session_state.pop("parent_review",None)
    try:
        with st.spinner("Reading the directory, community pages and all CRM pages…"):
            inputs = read_inputs(token)
            known = remembered(db,inputs)
            if known is None or change_parent:
                st.session_state["parent_review"] = inputs
            else:
                save_scan(db,inputs,known)
                st.sidebar.success("Snapshot saved. No CRM writes.")
        st.session_state.pop("selection",None)
        st.session_state["group"] = "All"
    except Exception as exc:
        st.error("Scan stopped. " + str(exc))
        st.stop()
if "parent_review" in st.session_state:
    inputs = st.session_state["parent_review"]
    opts = inputs["options"]
    st.subheader("Confirm Bellhaven parent")
    st.caption(f'{len(inputs["web"])} website locations · {len(inputs["rows"])} CRM accounts · Read only')
    st.write("Compare the company name and ID with the CRM browser. Linked counts all child accounts. "
             "Site matches counts distinct website locations with a matching street, state and city or ZIP. "
             "A former owner can also have matching locations.")
    if inputs["unresolved"]:
        st.warning("Some referenced parent IDs were unavailable: " + ", ".join(inputs["unresolved"]))
    candidates = {str(o["id"]):o for o in opts if o["eligible"]}
    if candidates:
        st.dataframe([{"Company":str(o["name"]), "ID":str(o["id"]), "Status":str(o["status"]),
                       "Type":o["role"],"Linked":o["children"],"Site matches":o["hits"]}
                      for o in candidates.values()],hide_index=True,use_container_width=True)
    else:
        st.warning("No eligible corporate record found. Check these names, record types and parent IDs in the CRM browser.")
    with st.expander("Parent diagnostics",expanded=not bool(candidates)):
        st.write("CRM fields",sorted(set().union(*(a.keys() for a in inputs["rows"]))))
        st.dataframe([{"Name":str(o["name"]),"ID":str(o["id"]),"Status":str(o["status"]),
                       "Type":o["role"],"Linked":o["children"],"Site matches":o["hits"],
                       "Eligible":o["eligible"],"Address":o["address"]} for o in opts],hide_index=True)
    if candidates:
        selected = st.selectbox("Bellhaven corporate account",list(candidates),index=None,
                                placeholder="Select a verified company ID",
                                format_func=lambda k: f'{candidates[k]["name"]} · {k}',
                                key="parent_"+scope)
        if selected:
            opt = candidates[selected]
            st.write("CRM address", opt["address"] or "Not listed")
            st.write("Matching locations", ", ".join(opt["examples"]) or "None found")
            if not opt["brand"] or not opt["hits"]:
                st.warning("Limited supporting evidence. Confirm the account independently before proceeding.")
            if st.button("Confirm parent & build queue",type="primary"):
                try:
                    save_scan(db,inputs,opt["id"])
                except Exception as exc:
                    st.error("Queue not built. " + str(exc))
                    st.stop()
                st.session_state.pop("parent_review")
                st.session_state["result"]="Parent saved locally. No CRM changes."
                st.rerun()
    st.stop()
r = latest(db)
if not r:
    st.info("Run the first scan from the sidebar. You will see proposed changes before any writes.")
    st.stop()
st.sidebar.caption("Last scan in UTC  ·  " + r["stamp"])
st.sidebar.write(r.get("parent_name","Bellhaven parent ID"))
st.sidebar.code(str(r["parent"]))
st.sidebar.caption("Only Approve & write and the explicit CHOW recovery button can change CRM data.")
if msg := st.session_state.pop("result",None):
    st.success(msg)
journal = history(db)
pending = [p for p in r["items"] if p["payload"] and p["key"] not in journal]
manual = [p for p in r["items"] if p["kind"] == "Investigate"]
issues = [j for j in journal.values() if j["state"] in ("Applying","Created","Check CRM")]
if issues:
    st.warning("Unverified writes in Decision log. Inspect the CRM before continuing.")
for col, label, num in zip(st.columns(4),["Public locations","CRM accounts at scan","Awaiting decision","Investigate"],
                           [r["locations"],r["accounts"],len(pending),len(manual)]):
    col.metric(label,num)
queue, audit, log = st.tabs(["Review queue","All findings","Decision log"])


def evidence(p):
    site, old = p["site"], p["old"]
    st.subheader(p["title"])
    st.write(p["reason"])
    if site:
        st.link_button("View website evidence",site["source"])
    else:
        st.link_button("View directory","https://analyst-assessment-production.up.railway.app/communities")
    def show(v):
        return "—" if v is None else ", ".join(map(str,v)) if isinstance(v,list) else str(v)
    fields = ("name","street","city","state","zip","care","parent_id","id","status",
              "lifetime_revenue","outstanding_ar","note")
    web = {**site,"parent_id":r["parent"]} if site else {}
    st.table([{"Field":k,"Website / target":show(web.get(k)),"CRM at scan":show((old or {}).get(k))}
              for k in fields if k in web or k in (old or {})])
    if p["related"]:
        st.warning("Check related accounts before approving.")
        st.dataframe([{k:show(a.get(k)) for k in fields} for a in p["related"]],hide_index=True)
    if p["payload"]:
        st.markdown("**Proposed API changes**")
        st.json(p["payload"])
        if p["kind"]=="CHOW":
            st.write("After creation, set only chow_current_account on the old account to the returned ID.")


with queue:
    if not pending:
        st.info("No pending proposals. Check All findings and the Decision log before submitting.")
    else:
        options = ["All"] + sorted(set(p["kind"] for p in pending))
        if st.session_state.get("group") not in options:
            st.session_state["group"]="All"
        group = st.selectbox("Change type",options,key="group")
        selection = {p["key"]:p for p in pending if group in ("All",p["kind"])}
        def label(key):
            item = selection[key]
            ident = (item["old"] or {}).get("id","new")
            return f'{item["kind"]}  ·  {item["title"]}  ·  {ident}'
        key = st.selectbox("Proposal",list(selection),format_func=label,key="selection")
        p = selection[key]
        evidence(p)
        note = st.text_input("Decision note (local only)",key="note"+key)
        yes = st.checkbox("I checked the evidence, billing and proposed fields.",key="yes"+key)
        left,right = st.columns(2)
        accept = left.button("Approve & write",type="primary",disabled=not yes or bool(issues),key="a"+key)
        decline = right.button("Reject · no CRM write",key="r"+key)
        if accept or decline:
            try:
                if accept:
                    approve(db,token,r,p,note)
                    st.session_state["result"]="Verified in CRM · " + p["title"]
                else:
                    reject(db,p,note)
                    st.session_state["result"]="Rejected locally · " + p["title"]
                st.rerun()
            except Exception as exc:
                st.error(str(exc) + " Check the account in the CRM browser and reload the app before continuing.")
with audit:
    st.caption("Snapshot at scan time. Rescan after approvals to refresh these rows.")
    st.json(r["mapping"],expanded=False)
    st.dataframe([{"Finding":p["kind"],"Facility":p["title"],"CRM ID":str((p["old"] or {}).get("id","")),
                   "Decision":journal.get(p["key"],{}).get("state","—")} for p in r["items"]],hide_index=True)
    for i,item in enumerate(r["items"]):
        with st.expander(f'{i+1}. {item["kind"]} · {item["title"]}'):
            evidence(item)
    st.download_button("Export snapshot",json.dumps(r,indent=2),"snapshot.json","application/json")
with log:
    if not journal:
        st.info("No decisions yet.")
    for item in journal.values():
        with st.expander(f'{item["state"]} · {item["title"]} · {item["stamp"]}',expanded=item in issues):
            st.write(item["detail"] or "No note")
            if item["new_id"]:
                st.write("Created account",item["new_id"])
            st.json(json.loads(item["proposal"]),expanded=False)
            if item in issues:
                if item["kind"]=="CHOW" and item["new_id"]:
                    if st.button("Verify new account & approve link only",key="resume"+item["key"]):
                        try:
                            resume_link(db,token,item,r["mapping"])
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                confirm = st.checkbox("I checked both the CRM and the request outcome.",key="check"+item["key"])
                outcome=st.radio("Verified outcome",["Already applied","No change occurred"],key="out"+item["key"])
                if st.button("Reconcile local log only", disabled=not confirm,key="fix"+item["key"]):
                    with db:
                        if outcome=="Already applied":
                            db.execute("UPDATE decisions SET state='Applied' WHERE key=?",(item["key"],))
                        else:
                            db.execute("UPDATE decisions SET state='Not applied',key=key||stamp WHERE key=?",(item["key"],))
                            db.execute("DELETE FROM scans")
                    st.rerun()
