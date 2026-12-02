# R06 · SEC Earnings Event Study

Can a four-issuer sample distinguish the first daily market-adjusted response from any continuation afterward? Use `python run.py` to render the aggregate dashboard offline and `python -m unittest -v` for event timing and output tests. Regenerate from permitted inputs via `SEC_USER_AGENT` and `python run.py --refresh` or provide saved official responses with `--source-dir`. The README deliberately distinguishes research output from a trading strategy.

## Design

- Four purposefully selected issuers: Apple, Microsoft, Amazon and IBM, 2021–25. Retain SEC Form 8-K Item 2.02 observations; these need not all be ordinary quarterly reports. Take the first full exchange session after a post-close acceptance; for pre-open observations use that day's session. Exclude filings within regular market hours. Source: [SEC EDGAR API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces).
- Compare the stock's close-to-close log return with SPY. Compare absolute excess returns with two fixed, pre-event one-session windows 7 and 14 market sessions earlier. Compute a separate subsequent four-session response and report 2024–25 continuation as a limited robustness split. Quarter-cluster bootstrapping gives descriptive uncertainty; there are only 20 quarter clusters.
- Daily close data via [Nasdaq Home Page](https://www.nasdaq.com). This uses close-price changes, not total returns. Known Amazon split and IBM spin-off dates are excluded if crossed by a study window. Dividends and other market news can confound the results. No intraday inference, causal event isolation, guaranteed publication-time priority, investability or tradable P&L claim.
- The public bundle includes aggregate outputs and a replay adapter, not a raw quote file or a row-level series derived from those quotes. Check provider permissions before downloading and reusing source inputs.

## Evidence

81 filings. The median absolute first-session market-adjusted response was 441.8 bp. The average absolute response exceeded the simple pre-event control by 373.17 bp (descriptive 95% quarter-cluster interval 327.58 to 420.47 bp). In the later 2024–25 slice, signs agreed in 53.1% of events. Neither comparison establishes a persistent tradable edge. Open `index.html` for the aggregate view.

Independent SEC filing-detail reconciliation: 81 of 81 acceptance timestamps agreed exactly. Unavailable or differing records are listed in audit.json; the event study uses the original catalogue times.
