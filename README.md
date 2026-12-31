# Amazon Dropshipping Intelligence

A research and workflow workspace for evaluating supplier-direct Amazon dropshipping opportunities. The project is being pivoted away from FBA inventory planning.

## Direction

The intended workflow is to discover products with independently evidenced demand, compare competition and prices, assess compliant supplier options, calculate per-order economics, and eventually automate permitted monitoring and fulfilment tasks.

## Current features

- **Dropshipping candidate analysis:** imports candidate CSVs and calculates unit profit, margin and break-even selling price from supplied inputs. Evidence links are checked for basic HTTP/HTTPS URL format, but are never opened or verified automatically.
- **Dropshipping profit calculator:** separates supplier product cost, supplier delivery/fulfilment, marketplace fees, returns/refund allowance and other per-order costs.
- **Evidence Register:** records observations with source URLs and dates, flags missing or malformed provenance, classifies evidence as fresh (0–7 days), ageing (8–30 days), stale (over 30 days) or unknown, and summarises coverage by recency. These checks do not establish source reliability or truth.
- **Search-interest trends:** accepts original Google Trends Interest over time CSV exports or the app's normalised template, then reports changes in relative search interest. It does not convert search interest into Amazon demand or sales.
- **Evidence-led product discovery:** analyses user-supplied price, cost, demand and competition observations, checks separate source URLs for price, demand and competition, rejects reused URLs across those three signal types (including trivial trailing-slash or host-case variants), reports how many signal URLs have valid HTTP/HTTPS formats, how many are distinct and how many distinct hosts they use; it flags when all three links share one host because independent corroboration is not established, while noting that different hosts still do not prove independence or accuracy; classifies demand evidence as marketplace sales data (unverified), third-party sales estimate, marketplace rank proxy, search interest, supplier claim or other/unknown; flags unknown classifications and withholds the score until the demand evidence type is identified, while explicitly warning that no source is automatically verified and that search interest, rank proxies and supplier claims are not marketplace sales data; validates observation dates, flags evidence as fresh/ageing/stale, detects duplicate product names (including case/spacing variants) and withholds scores until duplicates are consolidated or distinguished, withholds scores for observations over 30 days old, calculates unit economics and gives a transparent triage score with an exposed four-part breakdown (profit, freshness, supplied demand and competition). The component formulas are: profit = margin percentage × 0.8, capped at 40; freshness = 25 − 0.5 × evidence age in days, floored at 0; supplied demand = monthly unit estimate ÷ 10, capped at 20, but only for categories labelled marketplace sales data (unverified) or third-party sales estimate; marketplace rank proxies, search interest and supplier claims receive 0 demand points because they are not sales observations. Even the two score-eligible categories remain unverified user-supplied estimates, not verified marketplace sales. Competition = 15 − 0.3 × competitor count, floored at 0. Component values and the total score are withheld when required inputs or evidence are incomplete. The score is a heuristic, so its weights are not validated predictors of sales. The discovery page also summarises assessable versus blocked candidates, evidence freshness, signal-URL coverage, source-host diversity and the most common information gaps; these are quality-control counts, not product recommendations. Each candidate also receives a plain-language review status indicating whether it needs duplicate resolution, fresher evidence, source links or corrected inputs before manual verification. Distinct URL checks only prevent the same URL being reused for multiple signal types; they do not establish that different pages are genuinely independent, authoritative or accurate. An optional `trend_keyword` can attach exact-keyword Google Trends context to candidates without changing their score. It does not fetch live marketplace data or forecast sales.
- **Supplier offer review:** imports supplier-offer CSVs, checks required fields and URL formats, rejects non-finite costs, flags unavailable or unconfirmed stock statements, unconfirmed dropshipping terms and stale evidence over 30 days, and calculates landed supplier cost. The review page summarises ready/needs-review counts, recurring information gaps and evidence freshness to make missing details easier to spot. It is a completeness check, not supplier verification. It can also match offers to candidate economics by exact product name and calculate supplier-specific estimated unit profit from supplied inputs, while exposing dispatch estimates, destination, stock statements, neutral-packaging confirmation, returns-policy link and supplier evidence freshness side by side.
- **Supplier/product CSV import:** standardises user-provided catalogue records.
- **Research workflow dashboard:** explains the evidence-first process and makes clear that no live marketplace or supplier feed is connected.

## Automation roadmap

1. Supplier feed ingestion and scheduled stock/price checks using authorised supplier APIs or feeds, after the CSV review workflow is validated.
2. Marketplace research integrations using authorised data providers or Amazon-approved APIs.
3. Alerts for supplier price changes, stock changes, listing changes and margin deterioration.
4. Order and tracking synchronisation through permitted supplier and marketplace integrations.
5. Human approval gates for listing changes, customer-impacting actions, purchases and order placement until integrations, permissions and policy compliance are verified.

No supplier, Amazon seller, payment or order-processing account is connected. The app does not currently place orders, publish listings, change prices or fulfil customer orders. Product discovery is based only on user-supplied observations; its triage score is a prioritisation heuristic, not a sales forecast. Supplier offer review does not establish that a supplier is genuine, that stock is available, or that packaging and returns meet Amazon's requirements. Do not enter credentials into CSV files or the app.

## Important compliance and data limitations

Amazon dropshipping requires the seller to remain the seller of record and comply with Amazon's dropshipping policy, including packaging, invoices and returns requirements. Retailer-to-customer forwarding that identifies another seller is not a compliant shortcut. Any real business account, contracts, tax obligations and customer-facing operations must be handled by an eligible adult who genuinely owns and operates the business.

This project does not currently connect to live Amazon marketplace sales data or supplier APIs. The dashboard does not display sample sales or revenue figures. Imported values are not independently verified. Evidence completeness is not evidence verification.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs syntax checks, import checks and unit tests on pushes to `main` and pull requests. A separate scheduled workflow runs the test suite daily at 06:15 UTC and creates a research-health report as a 30-day workflow artifact. You can also start it manually from the Actions tab. The report inventories CSV files placed in `data/inbox`; it does not fetch live Amazon or supplier data, and it does not claim that supplied observations are verified.

Candidate Analysis also shows deterministic downside sensitivity scenarios: a 5% lower selling price, a 10% higher supplier cost, and both changes together. It labels whether the combined scenario remains positive, reaches break-even or turns negative, while marking incomplete inputs as not assessed. These are arithmetic stress tests, not forecasts, and do not capture every possible fee, tax, refund or operational change.
