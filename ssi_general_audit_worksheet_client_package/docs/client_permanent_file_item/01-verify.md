# Verify — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or reviewer of a current engagement of the client\
> **Inline Actions:** `action_open_permanent_file`, `action_download`

## Pre-Condition

- **Record:** The document is a **Draft**.
- **Access:** User may access the Permanent File repository of the client (team of a
  current engagement, or a data ownership group of Data Collection) and is a member of
  group _Data Collection (f5a3cee) — Validator_ or the reviewer of a current engagement
  or worksheet of the client.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open a worksheet of the client and open the **Permanent/Current** tab.
3. Click the **Permanent File** line to open it. **Files** lists the documents that
   apply over the audit period. For a document outside that period, click **Show All
   Versions**; the repository has the same buttons.
4. Download the document with the **Download** button and check it.
5. Click the **Verify** button of the document.

## Post-Condition

- The document is **Verified**; **Verified By** and **Verified On** are filled.
- The user who uploaded a document may verify it only when no other verifier of the
  client is available; the document is then marked **Self Verified**.
- The file, its name and **Valid From** of the document can no longer be changed.
- Running worksheets whose line shows only verified documents mark the line
  **Completed**.
