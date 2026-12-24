# Operations User Guide

This guide explains how ATM operations staff use the **ATM Cash Intelligence Console** day to day. No machine learning or technical knowledge is needed.

---

## 1. Getting Started (Mount Road Demo)

When you open the app for the first time, **Mount Road ATM** is pre-loaded with 35 days of real historical withdrawals (`2015-08-12` to `2015-09-15`) so you can immediately see how forecasts and refill decisions work.

- Click **Open Daily Forecast** on the Mount Road ATM card.
- Click **Predict Cash & Refill Plan**.
- Review the predicted demand, recommended refill amount, vault gauge, and 14-day withdrawal trend.

---

## 2. Mounting (Registering) a New ATM

1. Open **Mount / Edit ATM** from the left menu (or click **+ Mount ATM** in the top-right bar).
2. Fill in the ATM details:
   - **ATM Name** — e.g., `Anna Nagar Branch ATM`
   - **ATM ID / Code** — e.g., `ATM-CHN-002`
   - **Location / Branch** — Street or branch identifier
   - **Cash Capacity (₹)** — Maximum cash the vault can physically hold
   - **Current Cash Inside (₹)** — Cash currently available in the ATM
   - **Safety Cash Buffer (₹)** — Minimum reserve kept to avoid running dry (default `₹2,00,000`)
   - **Refill Coverage (Days)** — Target number of days of demand covered before refilling (default `2` days)
3. Choose **Starting Withdrawal History**:
   - **Start fresh** — Best for a real live ATM. You get immediate baseline estimates on Day 1, and accuracy automatically improves as you log daily totals.
   - **Load Mount Road sample data** — Useful for training or exploring the dashboard with 35 days of real history.
4. Click **Mount ATM**.

To update vault limits or remove an ATM later, go back to **Mount / Edit ATM** and click **Edit** next to the ATM.

---

## 3. Running Daily Predictions

Open **Daily Prediction** and make sure the right ATM is selected in the **Active ATM** dropdown at the top.

1. **Forecast Date** — Defaults to the day after your latest logged withdrawal.
2. **Cash Currently Inside ATM (₹)** — Pre-filled from the ATM's last known balance; update it if needed.
3. **Previous Day Total Withdrawal (₹)** *(optional quick entry)* — If yesterday's total hasn't been logged yet, enter it here and it will automatically be saved into the ATM's Withdrawal Log.
4. **Refill Policy Settings** *(optional)* — Expand this section only if you want to adjust the Safety Cash Buffer or Coverage Days.
5. Click **Predict Cash & Refill Plan**.

### Understanding the Result Card

- **Refill Needed / Cash Level Healthy** — Clear action banner comparing your current cash against the target (`predicted demand × coverage days + safety buffer`).
- **Predicted Cash Needed** — Expected total withdrawals for the selected date.
- **Recommended Refill** — Amount needed to top up the vault back to capacity when below the target.
- **Cash After Refill & Expected End-of-Day Balance** — Helps you verify there is no vault overflow and enough cushion for the next day.
- **Confirm & Record Refill** — Click after dispatching cash to automatically update the ATM's stored balance.

### History Accuracy Indicator

- **Starter mode** (0–4 days logged): Uses a baseline estimate while the ATM builds history.
- **Good accuracy** (5–19 recent days logged): Forecasts reflect the ATM's recent weekly pattern.
- **Full history ready** (20+ days from the last month logged): Full forecasting accuracy enabled.

---

## 4. Logging Daily Withdrawals (Everyday Routine)

Go to **Withdrawal Log** to keep each ATM's history up to date:

- Select the **Date**.
- Enter **Total Amount Withdrawn (₹)**, or check **ATM closed / no record** if the ATM was down or no cash report exists.
- Click **Save Entry**.

### Importing Historical Data via CSV

Click **Import CSV** to load many days at once. Use a simple two-column CSV file:

```csv
date,amount
2026-12-01,615000
2026-12-02,542000
2026-12-03,
2026-12-04,703500
```

Blank amounts are treated as **"ATM closed / no record"**.

---

## 5. Backing Up & Restoring Your Data

All mounted ATMs and daily logs are stored securely in your browser (`localStorage`), so no external database account is required.

- Click **Export Backup** at the bottom of the left sidebar to download a `.json` file containing all ATMs and their histories.
- Click **Import Backup** on another browser or device to restore everything instantly.
- Use **Export CSV** inside **Withdrawal Log** to export a single ATM's daily history for Excel or reporting.

---

## 6. Frequently Asked Questions

**Do I need to enter technical terms or averages?**  
No. You only record the date and total cash withdrawn each day. All averages, weekday patterns, and comparisons are calculated automatically behind the scenes.

**What if I miss logging a day?**  
No problem — you can either leave it blank or mark it as *"ATM closed / no record"*. The forecasting engine handles gaps gracefully.

**Can I manage multiple ATMs?**  
Yes. Mount as many ATMs as you need and switch between them using the **Active ATM** selector or the **Fleet Overview** cards.
