# Replace — Permanent File Document

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `client_permanent_file_item`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or responsible user or reviewer of a current engagement of the\
> client

## Pre-Condition

- **Record:** The document is **Verified** and no newer version replaces it.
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
4. Click the **Replace** button of the document.
5. Upload **New File** _(required)_.
6. Optionally fill in **Document Name**; the file name is used when empty.
7. Fill in **Valid From** _(required)_, a day after **Valid From** of the replaced
   document.
8. Click **Submit**.

## Post-Condition

- A new **Draft** document is added, valid from the chosen day. The line lists it when
  that day falls inside the audit period.
- The replaced document ends the day before it. A document that already ends earlier,
  for instance a retired one, keeps its **Valid Until** and its retirement data.
- Data Collection documents whose audit period covers both days of the change show both
  versions.
- The archive of confirmed Data Collection documents does not change.
- **Date** of running Data Collection documents follows the verified documents that
  apply to their period; uploading the new version, which is a draft, adds no
  verification day.
