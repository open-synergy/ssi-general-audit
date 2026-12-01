# Populate Details — Data Collection

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `general_audit_ws_f5a3cee`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** user in group _Data Collection (f5a3cee) — User_

## Pre-Condition

- **Record:** Status is **On Progress** (`open`). In any other status the button is
  hidden and Populate is refused.
- **Lines:** Lines are added, changed and deleted only while the status is **On
  Progress**, by users who may change the Data Collection. A line cannot be moved to
  another Data Collection or detail. The audit team only reads the lines, but may upload
  and verify their files.
- **Data:** The General Audit of the Data Collection has a Client Account Mapping with
  account types; mappings of other General Audits are not used. Data Collection master
  items exist (Configuration > Standard & Regulation > Data Collections > Data
  Collections), each with type **Account Type**, **Permanent File**, **Current File** or
  **Primary**. An item is used only when its **Valid From** and **Valid Until** overlap
  the audit period; lines that are completed or have files are kept.
- **Access:** User is in group _Data Collection (f5a3cee) — User_ (or higher) and may
  change the Data Collection (responsible or reviewer of the Data Collection or of its
  General Audit, or a company-level data group). Being in the audit team only is not
  enough. No Client Account Mapping group is needed.

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open the Data Collection to work on.
3. Click the **Populate** button above the tabs. The button is shown only while the
   status is **On Progress**.
4. Open the **Details** tab. The tabs of the Data Collection are **Primary**,
   **Permanent/Current** and **Details**, in that order.
5. Click a line in **Details** to open it and review the data requested for that account
   type.
6. To add files to a data line, click the **Upload Attachment** button at the end of the
   line, choose the files and click **Submit**. Each file is added to the line as a
   **Draft** file and kept as an attachment of the Data Collection. The button is shown
   for saved lines while the status is **On Progress**. When **Submit** is refused, for
   example because the line already holds one of the files, remove that file from the
   list, choose other files and click **Submit** again. Click the data line to open it:
   **Files** lists its files, each with **Download**, **Verify**, **Cancel
   Verification** and **Delete**. **Verify** is shown to users who may upload or review
   the files of the Data Collection, **Cancel Verification** to a validator or the
   reviewer.
7. Open the **Permanent/Current** tab to review the data that is not tied to an account
   type, listed under **Permanent File** and **Current File**. A **Permanent File** line
   shows the documents of the client in **Files**. To add a **Permanent File** line
   yourself, click **Add a line** and fill in:
   - **Code** _(required)_: a Data Collection item of type **Permanent File**.
     **Description** and **Category** are taken from it.
8. On each **Permanent File** line:
   - Click **Upload Attachment** at the end of the line.
   - Fill in **Valid From** _(required)_, the first day the documents apply. It is
     filled with the first day of the audit period; an earlier day is allowed, a day
     after the last day of the period is refused.
   - Choose the files and click **Submit**. Each file is added to the Permanent File
     repository of the client as a draft document valid from **Valid From**.
   - Click the line to open it. **Files** lists its documents with their validity
     period. Click a document to read its details, such as the verifier and the reasons.
   - Use **Download** on a document. Users who may upload or review the documents of the
     client also get **Verify**. A validator, the responsible user or a reviewer also
     gets **Retire**, **Cancel Retirement**, **Replace** and **Void**. The text below
     the list explains **Retire**, **Replace** and **Void**.
   - Documents of other periods are listed in the **Permanent File Repositories** menu
     (Configuration, Standard & Regulation, Data Collections), for users of the group
     _Permanent File Repository_.
9. Open the **Primary** tab to review **Client Assistance Package**. For each line,
   click it and add files with the **Upload Attachment** button. **Current File** lines
   work the same way. A line with files is completed and dated by verifying them; fill
   in **Date** and switch **Completed** on by hand only for an item received without a
   file.

## Post-Condition

- The **Details** tab has one line for every account type in the account mapping of the
  General Audit; existing lines are kept. A line whose account type is no longer mapped
  is removed, unless it holds a completed data line, a data line with files or a data
  line without master item. The list shows the account type only.
- Opening a **Details** line shows one data line for every active master item of type
  **Account Type** with that account type. The name is filled from the master item;
  Date, files and completion are filled in on these data lines. You can also add a line
  yourself by typing its name. Data lines without a master item are kept. A master item
  is not added when a kept data line of the Data Collection already uses it, or when the
  **Details** line already has a data line with the same name. The items left out for
  either reason are listed in a log note of the Data Collection.
- A **Details** line is marked **Completed** automatically once all of its data lines
  are completed.
- A data line, a **Current File** line and a **Client Assistance Package** line with
  files is **Completed** automatically once all of its files are verified, and
  **Completed** cannot be changed by hand. A line without files is marked by hand.
  Deleting the last file of a line switches **Completed** off.
- **Date** of a data line, a **Current File** line, a **Client Assistance Package** line
  and a **Permanent File** line with files is the day of the latest verification among
  its verified files (for **Permanent File**: the verified documents that apply), in the
  time zone of the verifier. It is empty when no file is verified any more, and cannot
  be changed by hand. Uploading a draft file does not change it. A line without files is
  dated by hand. A confirmed Data Collection keeps its **Date**.
- Confirming the Data Collection is refused while it has no line at all, or while a file
  of one of these lines is a **Draft**; the message names the files. A line with a
  verified file cannot be deleted.
- The **Primary** tab holds **Client Assistance Package** above **Reporting Timetable to
  be Followed by the Entity**.
- **Client Assistance Package** has the columns **Code**, **Name**, **Date**, **Files**
  and **Completed**, one line for every active master item of type **Primary**. An empty
  **Name** is filled from the master item. Lines you added yourself are kept. While the
  status is **On Progress**, click a line to open and edit it.
- **Reporting Timetable to be Followed by the Entity** is a list with **Description**
  and **Date** that you fill in yourself while the status is **On Progress**. Populate
  does not change it.
- The **Permanent/Current** tab holds the **Permanent File** list above the **Current
  File** list. **Current File** has the same columns as the data lines. **Files** of a
  **Permanent File** line lists the repository documents of the client. **Current File**
  has one line for every active master item of its own type. **Permanent File** has one
  line for every active master item of its own type whose validity period (**Valid
  From** to **Valid Until**, limits included, empty meaning unlimited) overlaps the
  audit period. Items of type **Primary** are not added to them. **Current File** lines
  you added without a Data Collection item are kept.
- A **Primary** or **Current File** line accepts only a Data Collection item of its own
  type.
- Every **Permanent File** line requires a Data Collection item of type **Permanent
  File** and has no attachments of its own. **Files** lists the documents of the client
  that are not void and whose validity period overlaps the audit period, so documents
  received in earlier engagements are shown without uploading them again.
- A **Permanent File** line is **Completed** automatically when it has at least one
  document and all of them are verified; **Completed** cannot be changed by hand.
- Confirming the Data Collection is refused while one of the shown documents is a draft.
  When the Data Collection is confirmed, the documents and the completion of these lines
  are kept as an archive that later changes of the repository do not affect. Rejecting
  or restarting the Data Collection removes the archive and records the removed list in
  the chatter; cancelling keeps it. Cancelling a Data Collection that was not confirmed
  archives the verified documents of that moment. A document voided later stays listed
  with the mark **(Void)**, and approving the Data Collection is refused until it is
  rejected, restarted and confirmed again.
- A draft file or draft document is renamed or its content changed only by its uploader,
  a validator or the reviewer. A file of a line cannot take an attachment that belongs
  to another record, and a line cannot hold two files with the same content. The rule
  applies per line: the same file may be added to several lines, and each line verifies
  it separately.
- **Completed** can be switched only by users who may change the Data Collection.
- Lines you already filled in (date, files, completion) are not changed.
- Data lines, **Current File** lines and **Client Assistance Package** lines whose
  master item was deactivated or changed to a type that no longer belongs there are
  removed. A line that has files is always kept.
- A **Permanent File** line whose master item was deactivated, changed to another type
  or is not valid for the audit period is removed only when it is empty. A line that is
  **Completed**, has attachments or shows documents is always kept.
- Clicking **Populate** again does not duplicate lines.
