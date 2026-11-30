# Cancel Verification — Data Collection Line File

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `general_audit_ws_f5a3cee.line_file`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** validator, or reviewer of the Data Collection or of its General Audit

## Pre-Condition

- **Record:** The file is **Verified** and the Data Collection is **On Progress**.
- **Access:** User may change the Data Collection and is a member of group _Data
  Collection (f5a3cee) — Validator_ or the reviewer of the Data Collection or of its
  General Audit.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open the Data Collection to work on.
3. Open the line that holds the file: a **Client Assistance Package** line in the
   **Primary** tab, a **Current File** line in the **Permanent/Current** tab, or, in the
   **Details** tab, open the account type and then click its data line. **Files** lists
   the files of the line.
4. Click the **Cancel Verification** button of the file.
5. Click **Ok** on the confirmation dialog.

## Post-Condition

- The file is a **Draft** again; **Verified By**, **Verified On** and **Self Verified**
  are cleared.
- The line is no longer **Completed**.
- Confirming the Data Collection is refused until the file is verified again or deleted.
- **Date** of the line follows the files that stay verified, and is empty when none is
  left. It is kept when the remaining verified files were verified before the module
  recorded the verification date.
