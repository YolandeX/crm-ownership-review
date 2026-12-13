# Bellhaven | Ownership review

This local app compares public Bellhaven locations with one sandbox. A scan only reads remote data. The reviewer decides which changes to apply. The program stores the scan and decisions in a separate SQLite database per token under `local/`.

## Run

Use Python 3.11 or 3.12. On macOS open Terminal in this directory and run `bash start.sh`. On other platforms create a virtual environment, install `pip install -r requirements.txt` and run `python -m streamlit run app.py --server.address 127.0.0.1`. Enter the sandbox token in the sidebar or supply BELLHAVEN_TOKEN through the environment. It belongs outside the code and recordings.

1. Choose **Run read-only scan**. Check the count, parent ID and field mapping under **All findings**. Confirm that the directory and homepage agree with the total found. Check the raw CRM browser for a few sample accounts, including a parent and a facility. Confirm that the parent ID identifies Bellhaven Senior Living.
2. Examine evidence for each proposal. Compare street number, street name, city, state, postal code, ownership and billing. The **CRM at scan** column records the prior snapshot. Review **Investigate** separately. An unresolved row has no write button.
3. Start the recording before making the decisions you plan to show. Reject an unsupported proposal. Approve a supported change only after reading the payload. Refresh the separate CRM browser to show the change.
4. Scan again after related changes or a new account, and before final delivery. Review the decision log and all residual flags. Export a private snapshot if needed. Do not put local data or tokens in the submitted source archive.

## Design and limits

- **sources.py** discovers detail URLs on the homepage and follows the paginated directory. It deduplicates URLs, compares the count with the homepage, and captures all care badges. It stops on incomplete pages. A static HTML redesign may need a parser change. CRM GET requests page through all accounts in groups of 50, with detail lookups when billing fields are missing.
- **matching.py** compares every eligible account across parents, including unbranded facilities. It normalizes address abbreviations and punctuation. A strong match requires street and state agreement plus city or ZIP. A fuzzy candidate requires the same street number, city, state and ZIP with a street similarity of at least 0.86. This heuristic requires human judgment. A name or city alone cannot establish identity. A weak candidate is shown alongside proposed creation. Reject creation if it would duplicate a facility.
- The parent is resolved by normalized full name. A shared candidate across locations requires investigation. Among comparable candidates, the existing Bellhaven relationship, current name and protected billing history inform the suggested survivor. IDs break remaining ties deterministically. Same-address services may be separate businesses. Check both before deactivating a copy. Only the losing account gets duplicate_of_account and Inactive. Ambiguous cases remain open for investigation.
- A missing website entry is grounds for Needs Review with an appended note. It does not establish a transfer. Website care offerings are evidence and may populate new records when the CRM exposes a recognizable care format. Existing care fields are left for review because the CRM vocabulary may differ.
- **pipeline.py** checks live account values against the reviewed snapshot. A direct reparent is allowed only if the billing rule permits it. Positive lifetime revenue together with positive outstanding AR triggers CHOW. Create under the correct parent, verify the returned account, then update only chow_current_account on the old record. Missing or invalid billing values block reassignment. No balances are transferred.
- The proposal fingerprint includes source evidence, old account, action, proposed payload, related IDs and parent. SQLite records both approvals and rejections. An identical decision stays off the queue across restarts. Material changes can generate a new proposal. Keep the same local directory and token. Do not run multiple reviewers concurrently.
- A failed or uncertain write is held in **Decision log**. Inspect the CRM before reconciling the log. If a CHOW successor has a known ID, verify and finish the link without another POST. Never retry creation blindly. Without a confirmed new ID, identify any created account in the CRM first. Multi-request writes are not atomic.
- **crontab.example** supplies an optional daily schedule. Run the app once before scheduling and set the absolute paths. Store the environment file outside the project with owner-only permissions. The job saves a fresh scan, never a CRM change. Scheduling does not need to be enabled for this exercise.
- **app.py** renders the queue, evidence, scan findings, and audit trail. All writes require a specific button action. The app is designed for one reviewer on localhost.

## Before submitting

The public API docs do not specify complete request or response schemas. The code recognizes common field names and stops on missing required mappings. Confirm the actual mapping, accepted create fields, successful readbacks and unresolved cases in your own sandbox. Report only observed outcomes, including failures and actual time. This source package contains no completed run or CRM results.
