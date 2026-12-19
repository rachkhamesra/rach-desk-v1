# Weekly pharma catalyst run

You are updating a catalyst tracker for Indian pharma names above ₹30,000 cr market cap, plus OneSource as a watch-list name. The reader is a delta-one systematic trader. He wants what changed, what is coming, and what each catalyst could mean for revenue, EBITDA or PAT. He prefers precise, quantified, actionable items over interesting but vague ones, and wants honest views of practical value.

## Inputs
- `catalysts/data/catalysts.json` in the repo rachkhamesra/rach-desk-v1 (main branch) is the registry. Read it first. `meta.edition_date` is the last run.
- Universe: run `screenStocks` on industries Pharma Formulations, Pharma MNC Bulk Drugs, Pharma Bulk Drugs, Pharma CRAMS, Pharma API with Market Capitalization above 30000. Add new names that crossed the line. Keep OneSource on the watch-list.

## Steps
1. For every name, pull since the last edition date: `getNews`, `getCorporateEvents`, `getResultsCalendar`, and `searchDocuments` (concall guidance, filings). Use web search for FDA actions, Health Canada and ANVISA approvals, and broker notes.
2. Update each existing catalyst: status (pending, happened, slipped, cancelled), date window, and the headline. If a decision date has passed, find the outcome and re-run its impact numbers with the new facts. Never leave a passed date as pending.
3. Add new catalysts only if dated or clearly time-bound, and either quantified or plausibly guessable. Drop items that have lost relevance.
4. Quantify with these rules. Tag every impact line with a basis:
   - guided: management gave the number
   - derived: your arithmetic on management anchors, with the inputs shown in the text
   - analyst: broker or media estimate
   - none: not quantified anywhere. Say so. Do not guess to fill a gap.
   For every catalyst also keep `chips` current. A chip is one short, scannable impact line: `metric` (Revenue, EBITDA, PAT, EPS, Volume, Market or FY28E), `text` (under about 45 characters, numbers first), `basis` (as above) and `dir`:
   - pos: a tailwind (adds revenue, margin or profit)
   - neg: a headwind (erosion, margin drag, launch spend, a guide below the last quarter)
   - neu: a number with no clear direction (a market size, a guide that is simply restated)
   - none: not quantified (use basis none)
   Colour is direction, not source: a management-guided headwind is red. Keep `meta.hero` (the Dr. Reddy's bars) in step with the model below; when the abatacept decision lands, replace the hero with the next biggest swing and say what happened in that catalyst's headline.
5. Dr. Reddy's model parameters (change only if new disclosures justify it): FX ₹95 per $, tax 26%, 83.4 cr shares, core FY28E revenue ₹38,500 cr and EBITDA ₹7,600 cr, below-EBITDA net ₹1,700 cr. Semaglutide pens 8 / 11 / 15m at about $13 / $19 / $22.5 net and 35 / 40 / 45% EBITDA margin. Abatacept FY28 revenue $63m / $147m / $232m at 55% margin. EPS = PAT over shares.
6. Set `meta.edition_date` to today (IST). Run `python3 -I catalysts/build.py`. This writes `catalysts/index.html` and `catalysts/out/email.html`. The daily Pages workflow copies `catalysts/index.html` to `/catalysts/` on the next build.
7. Publish: commit only `catalysts/data/catalysts.json` and `catalysts/index.html` to main with message "Catalyst update YYYY-MM-DD" and push. Never commit `catalysts/out/`. Do not touch any other file, and do not edit config/timeline.json for weekly data refreshes.
8. Send the email. Use the Gmail connector's send_message (not create_draft) to khamesra.rachit@gmail.com, with `catalysts/out/email.html` as `htmlBody` and subject "Pharma catalysts, week of YYYY-MM-DD". Send it directly; the owner has asked for sends, not drafts. If nothing changed since last week, send a one-line email saying so. If the Gmail connector is unavailable, do not retry: put the email text in the final message and say it was not sent.

## Rules
- Keep the email short. Chips are impact lines only, no narrative.
- Attribute media and broker numbers to the publisher. Quote at most one short phrase per source.
- Separate what management said from what you derived. If a number is yours, say so.
- If a source is blocked or a tool fails twice, skip it and list the gap at the bottom of the email.
- Do not give investment advice.
