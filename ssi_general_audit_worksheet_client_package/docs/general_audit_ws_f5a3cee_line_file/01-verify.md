# Verify — Data Collection Line File

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `general_audit_ws_f5a3cee.line_file`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** user who may upload files to the Data Collection, or validator or reviewer of
> the Data Collection or of its General Audit\
> **Inline Actions:** `action_download`

## Pre-Condition

- **Record:** The file is a **Draft** and the Data Collection is **On Progress**.
- **Access:** User may change the Data Collection, or is in the audit team of its
  General Audit, and is a member of group _Data Collection (f5a3cee) — User_ or
  _Validator_, so may upload files. The reviewer of the Data Collection or of its
  General Audit may verify without these groups.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open the Data Collection to work on.
3. Open the line that holds the file: a **Client Assistance Package** line in the
   **Primary** tab, a **Current File** line in the **Permanent/Current** tab, or, in the
   **Details** tab, open the account type and then click its data line. **Files** lists
   the files of the line.
4. Check the document with the **Download** button of the file.
5. Click the **Verify** button of the file.

## Post-Condition

- The file is **Verified**; **Verified By** and **Verified On** are filled.
- A user may verify the own upload; the file is then marked **Self Verified**.
- Verifying gives no right to **Cancel Verification**; this stays with a validator or
  the reviewer.
- The file, its attachment and its line can no longer be deleted, and the attachment
  cannot be overwritten.
- The line is **Completed** once all of its files are verified. A **Details** line is
  **Completed** once all of its data lines are completed.
- The state belongs to the file of that line: another line that holds the same
  attachment keeps its own state.
- **Date** of the line shows the day of the latest verification among its files, in the
  time zone of the user who verified that file. It cannot be changed by hand while the
  line has files.
