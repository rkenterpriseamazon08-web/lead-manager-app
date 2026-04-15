# Lead Ledger

Lead Ledger is a browser-based lead management app built from the provided `Lead Management Database.xlsx` workbook. It starts with the imported lead data, keeps everything in a local SQLite database, and can mirror every browser update to Google Sheets through an Apps Script webhook.

## What it includes

- The original workbook structure imported into the app as seed data
- A browser UI for adding, editing, deleting, searching, and filtering leads
- A summary dashboard for total leads, pipeline value, due follow-ups, and incomplete records
- Google Sheets sync settings directly in the UI
- An Apps Script file to mirror the lead table and summary block into your Google Sheet

## Run locally

1. Open a terminal in `/Users/nilabhroroychowdhury/Documents/lead-management-app`
2. Create a virtual environment if you want one:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the app:

   ```bash
   python3 app.py
   ```

5. Open [http://127.0.0.1:5050](http://127.0.0.1:5050)

The app binds to `0.0.0.0` by default, so you can also open it from another browser on your local network if your firewall allows it.

## Google Sheets sync setup

1. Create or open the Google Sheet you want to keep in sync.
2. Open `Extensions -> Apps Script` in that spreadsheet.
3. Paste the contents of `scripts/google_apps_script.gs` into the Apps Script editor.
4. In Apps Script, open `Project Settings -> Script Properties` and optionally add `LEAD_SYNC_SECRET` if you want the webhook protected.
5. Deploy the script as a web app:
   - Execute as: `Me`
   - Who has access: `Anyone with the link` or the access level you prefer
6. Copy the deployed web app URL.
7. Copy the Google Sheet ID from the sheet URL.
8. Open the Lead Ledger app in your browser and paste:
   - Apps Script URL
   - Spreadsheet ID
   - Sheet name
   - Shared secret if you configured one
9. Click `Save Sync Settings`, then click `Sync Now`.

After that, every create, edit, or delete from the browser will post the current lead snapshot to Google Sheets.

## Notes about the workbook import

- The imported seed data comes from `/Users/nilabhroroychowdhury/Downloads/Lead Management Database.xlsx`
- The app preserves the workbook’s 14-column structure
- A few workbook statuses were normalized during import so the app stays consistent:
  - `Quotated` became `Quoted`
  - `Negotiating` maps to `Negotiation`
- The Excel sheet mixed text dates and true Excel dates, so the imported dates were normalized to ISO format inside the app before rendering and syncing
