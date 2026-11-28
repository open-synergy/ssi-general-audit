# Void — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or reviewer of a current engagement of the client

## Pre-Condition

- **Record:** The document is not **Void**.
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
4. Click the **Void** button of a document entered by mistake.
5. Fill in **Reason** _(required)_.
6. Click **Submit**.
7. To check the voided document, click **Show All Versions** in the line.

## Post-Condition

- The document is **Void**, leaves **Files** of the line and is no longer shown by
  running worksheets.
- Voiding a newer version gives the validity back to the document it replaced.
- Confirmed worksheets that archived the document still list it with the mark
  **(Void)**. The document is never deleted.
