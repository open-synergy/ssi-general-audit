# Verify — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** user who may upload documents of the client, or validator or reviewer of a current
> engagement of the client\
> **Inline Actions:** `action_download`

## Pre-Condition

- **Record:** The document is a **Draft**.
- **Access:** User may access the Permanent File repository of the client (team of a
  current engagement, or a data ownership group of Data Collection) and is a member of
  group _Data Collection (f5a3cee) — User_ or _Validator_, so may upload documents. The
  reviewer of a current engagement or Data Collection of the client may verify without
  these groups. The **Permanent File Repositories** menu also needs the group _Permanent
  File Repository_.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open a Data Collection of the client and open the **Permanent/Current** tab.
3. Click the **Permanent File** line to open it. **Files** lists the documents that
   apply over the audit period. A document outside that period is reached through
   **Configuration > Standard & Regulation > Data Collections > Permanent File
   Repositories**, which has the same buttons on every document of a client.
4. Download the document with the **Download** button and check it.
5. Click the **Verify** button of the document.

## Post-Condition

- The document is **Verified**; **Verified By** and **Verified On** are filled.
- A user may verify the own upload; the document is then marked **Self Verified**.
- Verifying gives no right to **Retire**, **Cancel Retirement**, **Replace** or
  **Void**; these stay with a validator, the responsible user or a reviewer.
- The file, its name and **Valid From** of the document can no longer be changed.
- Running Data Collection documents whose line shows only verified documents mark the
  line **Completed**.
- **Date** of those lines shows the day of the latest verification among the verified
  documents that apply, in the time zone of the verifier. Data Collection documents of
  later periods show the same original day. Confirmed Data Collection documents keep
  their **Date**.
