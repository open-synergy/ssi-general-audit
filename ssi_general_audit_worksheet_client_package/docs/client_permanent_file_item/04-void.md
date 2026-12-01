# Void — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or responsible user or reviewer of a current engagement of the\
> client

## Pre-Condition

- **Record:** The document is not **Void**.
- **Access:** User may access the Permanent File repository of the client (team of a
  current engagement, or a data ownership group of Data Collection) and is a member of
  group _Data Collection (f5a3cee) — Validator_, or the responsible user or reviewer of
  a current engagement or Data Collection of the client. The **Permanent File
  Repositories** menu also needs the group _Permanent File Repository_.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open a Data Collection of the client and open the **Permanent/Current** tab.
3. Click the **Permanent File** line to open it. **Files** lists the documents that
   apply over the audit period. A document outside that period is reached through
   **Configuration > Standard & Regulation > Data Collections > Permanent File
   Repositories**, which has the same buttons on every document of a client.
4. Click the **Void** button of a document entered by mistake.
5. Fill in **Reason** _(required)_.
6. Click **Submit**.
7. To check the voided document, close the line and open the **Configuration > Standard
   & Regulation > Data Collections > Permanent File Repositories** menu.
8. Search the client and open its repository of the Data Collection item.

## Post-Condition

- The document is **Void**, leaves **Files** of the line and is no longer shown by
  running Data Collection documents.
- Voiding a newer version gives the validity back to the document it replaced. That
  document is never extended beyond the **Valid Until** set with **Retire**.
- Confirmed Data Collection documents that archived the document still list it with the
  mark **(Void)**. The document is never deleted.
- **Date** of running Data Collection documents follows the verified documents that
  still apply, and is empty when none is left. Confirmed Data Collection documents keep
  their **Date**.
