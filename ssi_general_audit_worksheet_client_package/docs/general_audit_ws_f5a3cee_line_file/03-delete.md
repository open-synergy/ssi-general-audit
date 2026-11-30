# Delete — Data Collection Line File

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `general_audit_ws_f5a3cee.line_file`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** user in group _Data Collection (f5a3cee) — User_

## Pre-Condition

- **Record:** The file is a **Draft** and the Data Collection is **On Progress**. A
  **Verified** file cannot be deleted; cancel its verification first.
- **Access:** User may change the Data Collection and is in group _Data Collection
  (f5a3cee) — User_ (or higher).

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open the Data Collection to work on.
3. Open the line that holds the file: a **Client Assistance Package** line in the
   **Primary** tab, a **Current File** line in the **Permanent/Current** tab, or, in the
   **Details** tab, open the account type and then click its data line. **Files** lists
   the files of the line.
4. Click the **Delete** button of the file.
5. Click **Ok** on the confirmation dialog.

## Post-Condition

- The file leaves **Files** of the line. Its attachment is deleted when no other file,
  line, Permanent File document or message uses it.
- A line that keeps only verified files is **Completed**; a line without files is not
  **Completed** and can be marked by hand again.
