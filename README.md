# Amazon FBA Intelligence

A research and unit-economics workspace for learning how to assess product candidates.

## Current features

- **Candidate Analysis:** imports a CSV of candidate products and calculates unit profit, margin, break-even selling price and optional monthly profit estimates from supplied inputs.
- **Evidence Register:** records product observations with source URLs and observation dates, then flags missing or malformed provenance.
- **Evidence coverage:** optionally links an evidence-register CSV to candidate products by product name and summarises observation counts, metric coverage and latest observation date.
- **Data Sources:** searches the community-contributed Open Food Facts catalogue and imports product CSV files.
- **Profit Calculator and Inventory Simulator:** simplified educational calculations using user-supplied assumptions.

## Important data limitations

This project does not currently connect to Amazon marketplace sales data. Sample dashboard and product-research values are illustrative, not real sales, demand, competition or fee measurements. Open Food Facts is a food catalogue, not an Amazon marketplace data source.

Evidence completeness is not evidence verification. The app does not authenticate source publishers or prove that a recorded claim is accurate. Candidate calculations are only as reliable as the supplied inputs.

## Run locally

Install dependencies and start Streamlit:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

The GitHub Actions workflow runs syntax checks, import checks and unit tests on pushes to `main` and pull requests.
