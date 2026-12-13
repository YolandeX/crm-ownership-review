# CRM Ownership Review

**Yolande Xia** · Business analytics · Python, Streamlit, SQLite, Beautiful Soup

When a facility changes hands, sales needs the new owner and billing may still need the old account. This project turns differences between a facility directory and CRM records into decisions a reviewer can inspect.

**Try it locally.** The nine fictional locations and thirteen CRM accounts are included. No API key or external CRM is needed.

## Two accounts, two different decisions

| Facility | Lifetime revenue | Open receivables | Proposed action |
| --- | ---: | ---: | --- |
| Harbor Court | $18,000 | $0 | Change the parent on the existing account |
| Pine Lodge | $18,000 | $1,200 | Create a successor and link it from the original account |

The second case preserves the original billing relationship. The reviewer can see the proposed fields before either action runs.

## Run the demo

Use Python 3.11 or 3.12. From the repository root on macOS or Linux:

```bash
bash start.sh
```

Alternatively, create and activate a virtual environment, then run:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

1. Click **Run read-only scan**, select **Northlake Senior Living** (ID N) and confirm the parent.
2. Open **Pine Lodge**. Check the two billing fields, approve the successor and inspect the current accounts in the sidebar.
3. Open **Willow House**. The mailing address is a PO box, but the name and local geography agree. Reject the new account proposal to avoid a possible duplicate.
4. Scan again and check the decision log. Identical decisions should stay out of the pending queue.

## How it works

```mermaid
flowchart TD
 A[HTML directory] --> C[Normalize and compare]
 B[Local CRM] --> C
 C --> D[Review evidence]
 D -->|Approve| E[Write and verify]
 D -->|Reject| F[SQLite decision log]
 E --> F
 E --> B
```

- **sources.py** parses the HTML fixture and simulates account creation and updates against a local JSON store.
- **matching.py** normalizes address abbreviations and compares street, city, state and ZIP. Near street matches require the same number, city, state and ZIP and a similarity ratio of at least 0.86. This is a heuristic, not a measured probability.
- **pipeline.py** checks for stale records, tracks decisions by proposal fingerprint and records the successor ID before attempting the second ownership write.
- **app.py** presents the queue, evidence, unresolved cases and decision history. **crontab.example** shows an optional daily read-only scan after initial setup.

## Scope and limitations

This is a portfolio adaptation of an analyst exercise. The original workflow used a paginated website and a CRM sandbox. This edition replaces both with fictional local fixtures and models the same review decisions. It does not demonstrate live API authentication, network reliability or production scale.

Shared addresses can represent distinct facilities. Missing directory entries are flagged for review. A rejected creation does not verify the existing mailing address. A next step would compare phone numbers and administrator records before proposing duplicate handling.

Use one reviewer at a time. Local changes persist under `local/`. To start fresh, stop the app and move that directory outside the repository. Keep it if you want to preserve your work.

I used ChatGPT for implementation, debugging and review of matching logic. I directed the workflow and reviewed proposed account changes during the original exercise.
