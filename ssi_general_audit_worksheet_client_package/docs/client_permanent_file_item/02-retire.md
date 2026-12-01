# Retire — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or responsible user or reviewer of a current engagement of the\
> client

## Pre-Condition

- **Record:** The document is **Verified** and not retired.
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
4. Click the **Retire** button of the document.
5. Fill in **Valid Until** _(required)_, the last day the document applies. When a newer
   version replaces the document, choose a day before the **Valid From** of that
   version. A day after the current **Valid Until** is refused: retiring never extends a
   document.
6. Fill in **Reason** _(required)_.
7. Click **Submit**.
8. To cancel a retirement made by mistake, click the **Cancel Retirement** button of the
   document and click **Ok**.

## Post-Condition

- After step 7 the document stays **Verified** and has the chosen **Valid Until**. Data
  Collection documents whose audit period starts after that day no longer show it.
- After step 8 the document gets back the **Valid Until** it had before it was retired.
  It applies without end date only when it had none.
- Voiding a newer version of a retired document never extends it beyond this **Valid
  Until**.
- The archive of confirmed Data Collection documents does not change.
- **Date** of running Data Collection documents follows the verified documents that
  still apply to their period, and is empty when none applies. Confirmed Data Collection
  documents keep their **Date**.
