# Populate Details — Data Collection

> **Module:** `ssi_general_audit_worksheet_client_package`\
> **Model:** `general_audit_ws_f5a3cee`\
> **Menu:** Risk Assessment > Client Assistance Package > Data Collection\
> **Actor:** user in group _Data Collection (f5a3cee) — User_

## Pre-Condition

- **Record:** Status is **On Progress** (`open`). In any other status the button is
  hidden and Populate is refused.
- **Data:** The client of the General Audit has an account mapping with account types.
  Data Collection master items exist (Configuration > Standard & Regulation > Data
  Collections > Data Collections), each with type **Account Type**, **Permanent File**,
  **Current File** or **Primary**.
- **Access:** User is in group _Data Collection (f5a3cee) — User_ (or higher).

## Flow

1. Open the **Risk Assessment > Client Assistance Package > Data Collection** menu.
2. Open the worksheet to work on.
3. Click the **Populate** button above the tabs. The button is shown only while the
   status is **On Progress**.
4. Open the **Details** tab. The tabs of the worksheet are **Primary**,
   **Permanent/Current** and **Details**, in that order.
5. Click a line in **Details** to open it and review the data requested for that account
   type.
6. To attach files to a data line, click the **Upload Attachment** button at the end of
   the line, choose the files and click **Submit**. The files are added to the line and
   kept as attachments of the worksheet. The button is shown for saved lines while the
   status is **On Progress**.
7. Open the **Permanent/Current** tab to review the data that is not tied to an account
   type, listed under **Permanent File** and **Current File**.
8. Open the **Primary** tab to review **Client Assistance Package**. For each line, fill
   in **Date**, attach files with the **Upload Attachment** button and switch
   **Completed** on once the item has been received.

## Post-Condition

- The **Details** tab has one line for every account type in the client's account
  mapping; existing lines are kept and lines whose account type is no longer mapped are
  removed. The list shows the account type only.
- Opening a **Details** line shows one data line for every active master item of type
  **Account Type** with that account type. The name is filled from the master item;
  Date, attachments and completion are filled in on these data lines. You can also add a
  line yourself by typing its name. Data lines without a master item are kept.
- A **Details** line is marked **Completed** automatically once all of its data lines
  are completed.
- The **Primary** tab holds **Client Assistance Package** above **Reporting Timetable to
  be Followed by the Entity**.
- **Client Assistance Package** has the columns **Code**, **Name**, **Date**,
  **Attachments** and **Completed**, one line for every active master item of type
  **Primary**. An empty **Name** is filled from the master item. Lines you added
  yourself are kept. The list can be edited while the status is **On Progress**.
- **Reporting Timetable to be Followed by the Entity** is a list with **Description**
  and **Date** that you fill in yourself while the status is **On Progress**. Populate
  does not change it.
- The **Permanent/Current** tab holds the **Permanent File** list above the **Current
  File** list. Both have the same columns as the data lines. **Current File** has one
  line for every active master item of its own type. **Permanent File** has one line for
  every active master item of its own type whose validity period (**Valid From** to
  **Valid Until**, limits included, empty meaning unlimited) overlaps the audit period.
  Items of type **Primary** are not added to them. Lines you added yourself are kept.
- Lines you already filled in (date, attachments, completion) are not changed.
- Data lines, **Current File** lines and **Client Assistance Package** lines whose
  master item was deactivated or changed to a type that no longer belongs there are
  removed.
- A **Permanent File** line whose master item was deactivated, changed to another type
  or is not valid for the audit period is removed only when it is empty. A line that is
  **Completed** or has attachments is always kept.
- Clicking **Populate** again does not duplicate lines.
