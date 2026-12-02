# Kreditkarten Bearbeitung

A Claude plugin with one skill, `kreditkarten-bearbeitung`. It turns credit card statements (digital PDFs or scans) into an Excel booking list for Swiss fiduciary work.

## What it does

- Reads every transaction on the statement. Scanned pages are read with OCR or by eye, and each row is checked against the page image.
- Builds an `.xlsx` with two sheets:
  - `Buchungsliste` with exactly these columns: `Datum`, `Sollkonto`, `Buchungstext`, `MWST`, `Habenkonto`, `Betrag`, `Währung`.
  - `Kontrolle` with the reconciliation against the statement and a list of open points.
- Proposes a debit account (`Sollkonto`) from the client's chart of accounts. If there is no reliable account, the cell stays empty.
- Leaves `MWST` empty for you to fill in.
- Compares row count and totals with the original, per card and per statement, where the statement shows totals.
- Writes the short summary in German, unless you ask for another language.

It does not connect to bexio or any other accounting system. It does not create combined bookings. You review the list and enter it by hand.

## Install

Pick one way. Most people should use the first.

### Claude chat, Cowork and the desktop app

1. Open **Customize > Plugins** on claude.ai or in the Claude desktop app.
2. Select **Add > Add marketplace**.
3. Enter `yurii-ned/claude-plugins`. The full URL `https://github.com/yurii-ned/claude-plugins` also works.
4. Find **Kreditkarten bearbeitung** and select **Add**.

The plugin is saved to your account. It works in chat and in Cowork right away. Claude Code picks it up the next time you start a session signed in to the same account. Run `/reload-plugins` to load it without a restart.

### Claude Code only

```
claude plugin marketplace add yurii-ned/claude-plugins
claude plugin install kreditkarten-bearbeitung@yurii-ned-plugins
```

A plugin installed this way stays on that computer. It is not added to your claude.ai account, so it does not show up in chat or Cowork. If you want it everywhere, use the first way.

## How to use it

1. Start a new chat or Cowork task.
2. Attach the credit card statement. PDF and scans both work.
3. Optional: give the client's chart of accounts and the ledger account of the card (`Habenkonto`). Without them, Claude still extracts everything and leaves the accounts empty. It asks once, in one message, if it needs them.
4. Ask in plain words, for example: "Bereite diese Kreditkartenabrechnung als Excel auf."

To start the skill by hand:

- In chat or Cowork: type `/`, then `kreditkarten-bearbeitung`, and select the skill.
- In Claude Code: type `/kreditkarten-bearbeitung:kreditkarten-bearbeitung`.

### Review the list

- Check every proposed `Sollkonto`. A reconciled total is not an approval of the accounts.
- Fill in `MWST` where needed.
- Read `Kontrolle`. It shows the source dates, foreign-currency pairs, payments to the card and any difference to the statement.

If you come back to an edited list, attach it again. Claude keeps your manual values.

## What's included

- `skills/kreditkarten-bearbeitung/SKILL.md`: the workflow and the rules Claude follows.
- `references/aufbereitung.md`: how to read the statement, which rows to skip, dates, amounts, accounts, checks, and the JSON format for the export.
- `scripts/export_xlsx.py`: builds and checks the Excel file.

## Requirements

The export script uses Python with `openpyxl`. If `openpyxl` is missing, Claude uses another Excel runtime with the same columns and checks.

## Updates

- **Claude chat and Cowork.** New versions come from this repository. In **Customize > Plugins**, select **Check for updates** to pull the latest. For a marketplace you added from github.com, you can also turn on **Sync automatically**.
- **Claude Code.**

  ```
  claude plugin update kreditkarten-bearbeitung@yurii-ned-plugins
  ```

  You can also turn on auto-update for the marketplace in `/plugin`.

## Notes

- On Team and Enterprise plans, an owner can limit which sources members may add. If you can't add the marketplace, ask your owner.
- Anthropic does not review plugins you add from a marketplace URL. Read what a plugin contains before you add it.
