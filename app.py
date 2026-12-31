import streamlit as st
import pandas as pd
import plotly.express as px

from product_discovery import analyse_discovery, discovery_template, summarise_product_discovery
from trend_analysis import analyse_trends, trends_template, attach_trend_signals, parse_google_trends_export
from data_sources import import_products_csv
from candidate_analysis import analyse_candidates, candidate_template
from evidence_register import analyse_evidence, evidence_template, summarise_evidence
from supplier_analysis import add_supplier_comparison_context, analyse_supplier_offers, match_supplier_offers_to_candidates, supplier_template, summarise_supplier_readiness



def load_trend_observations(uploaded_file):
    """Accept either the app's normalised template or a raw Google Trends export."""
    content = uploaded_file.getvalue()
    normalised = pd.read_csv(pd.io.common.BytesIO(content))
    normalised_columns = {str(column).strip().lower() for column in normalised.columns}
    if {"keyword", "observed_at", "interest_index"}.issubset(normalised_columns):
        return normalised
    raw = pd.read_csv(pd.io.common.BytesIO(content), header=None)
    return parse_google_trends_export(raw)


st.set_page_config(
    page_title="Amazon Dropshipping Intelligence",
    page_icon="📦",
    layout="wide"
)

# -----------------------------
# NAVIGATION
# -----------------------------

st.sidebar.title("Dropshipping Intelligence")
page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Product Discovery",
        "Search Interest Trends",
        "Data Sources",
        "Candidate Analysis",
        "Evidence Register",
        "Profit Calculator",
        "Supplier Offer Review"
    ]
)
st.sidebar.caption("Dropshipping research workspace — no live marketplace or supplier connection yet.")

# -----------------------------
# DASHBOARD
# -----------------------------

if page == "Dashboard":
    st.title("Dropshipping Research Workspace")
    st.caption("A free-first workspace for checking evidence before committing money.")
    st.info(
        "No live Amazon demand feed, verified supplier feed or seller account is connected. "
        "There are currently no verified product opportunities in this workspace."
    )
    st.subheader("Research workflow")
    st.markdown(
        "- **Product evidence:** collect traceable demand, competition and price observations.\n"
        "- **Supplier offers:** compare costs, delivery, stock statements, fulfilment terms and returns.\n"
        "- **Unit economics:** calculate profit only from supplied cost and fee assumptions.\n"
        "- **Validation:** independently verify every supplier and marketplace claim before any real-world decision."
    )
    st.success(
        "Use Product Discovery to assess sourced observations, then compare supplier offers "
        "and calculate unit economics. No product is presented as a verified opportunity."
    )

# -----------------------------
# PRODUCT RESEARCH
# -----------------------------

elif page == "Product Discovery":
    st.title("Evidence-led Product Discovery")
    st.caption("Import observations from sources you are authorised to use. No demand or sales data is fetched automatically.")
    st.info(
        "This page does not discover live Amazon trends. It analyses observations you supply, "
        "requires separate source links for price, demand and competition, keeps missing evidence visible and applies a transparent triage formula. Optional search-interest summaries can be attached by exact keyword without changing scores. Estimates "
        "must be checked against their original sources."
    )
    template = discovery_template()
    st.download_button(
        "Download product discovery CSV template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="product_discovery_template.csv",
        mime="text/csv",
    )
    uploaded_discovery = st.file_uploader(
        "Upload product observations CSV", type=["csv"], key="product_discovery_csv",
        help="One row per product. Include source URL and observation date. Never upload credentials.",
    )
    if uploaded_discovery is not None:
        try:
            candidates = analyse_discovery(pd.read_csv(uploaded_discovery))
            if candidates.empty:
                st.warning("No named product candidates were found.")
            else:
                summary = summarise_product_discovery(candidates)
                metric_cols = st.columns(3)
                metric_cols[0].metric("Total candidates", summary["total_candidates"])
                metric_cols[1].metric("Assessable with complete inputs", summary["assessable_candidates"])
                metric_cols[2].metric("Blocked / needs evidence", summary["blocked_candidates"])
                st.caption("Assessable means the supplied fields passed basic completeness checks; it does not mean the product or its sources are verified.")
                demand_type_table = pd.DataFrame(
                    [{"Demand evidence type": label, "Candidates": count}
                     for label, count in summary["demand_evidence_counts"].items()]
                )
                if not demand_type_table.empty:
                    st.subheader("Demand evidence classification")
                    st.dataframe(demand_type_table, use_container_width=True, hide_index=True)
                st.caption(
                    "Demand evidence types distinguish marketplace sales data, third-party estimates, "
                    "rank proxies, search interest and supplier claims. Only unverified marketplace "
                    "or third-party sales estimates can contribute demand points; rank proxies, search "
                    "interest and supplier claims receive zero. No source is automatically verified, "
                    "and unknown demand evidence types block the triage score."
                )
                freshness_table = pd.DataFrame(
                    [{"Evidence freshness": label, "Candidates": count}
                     for label, count in summary["freshness_counts"].items()]
                )
                coverage_table = pd.DataFrame(
                    [{"Signal URL coverage": label, "Candidates": count}
                     for label, count in summary["source_coverage_counts"].items()]
                )
                host_diversity_table = pd.DataFrame(
                    [{"Distinct source hosts": label, "Candidates": count}
                     for label, count in summary["source_host_counts"].items()]
                )
                if not freshness_table.empty:
                    st.subheader("Candidate evidence freshness")
                    st.dataframe(freshness_table, use_container_width=True, hide_index=True)
                if not coverage_table.empty:
                    st.subheader("Price, demand and competition source coverage")
                    st.dataframe(coverage_table, use_container_width=True, hide_index=True)
                if not host_diversity_table.empty:
                    st.subheader("Source host diversity")
                    st.dataframe(host_diversity_table, use_container_width=True, hide_index=True)
                issue_table = pd.DataFrame(
                    [{"Information gap": issue, "Candidates affected": count}
                     for issue, count in list(summary["issue_counts"].items())[:10]]
                )
                if not issue_table.empty:
                    st.subheader("Most common candidate information gaps")
                    st.dataframe(issue_table, use_container_width=True, hide_index=True)
                st.caption("Optional: add a trend_keyword column to the candidate CSV, then upload a search-interest CSV to attach exact keyword matches.")
                trend_match_file = st.file_uploader(
                    "Optional: upload search-interest observations CSV",
                    type=["csv"],
                    key="discovery_trend_match_csv",
                    help="Uses exact normalised keyword matches only. Trend data never changes the product triage score.",
                )
                if trend_match_file is not None:
                    try:
                        trend_summary = analyse_trends(load_trend_observations(trend_match_file))
                        candidates = attach_trend_signals(candidates, trend_summary)
                        st.dataframe(
                            candidates[["product", "review_status", "trend_keyword", "trend_direction", "trend_change_points",
                                        "trend_latest_interest", "trend_observations", "trend_region",
                                        "trend_review_notes"]],
                            use_container_width=True,
                            hide_index=True,
                        )
                    except Exception as exc:
                        st.error(f"Could not attach search-interest context: {exc}")
                st.caption(
                    "Signal-source coverage counts correctly formatted price, demand and competition URLs (0–3). "
                    "The result includes the number of distinct source hosts; if all links share one host, "
                    "independent corroboration is not established. Different hosts still do not prove source independence or accuracy."
                )
                st.dataframe(candidates.sort_values("triage_score", ascending=False, na_position="last"), use_container_width=True, hide_index=True)
                st.caption("Review status gives the main next step for each candidate. A ready status means only that the supplied fields passed basic checks; verify the sources and supplier independently.")
                st.download_button(
                    "Download product triage results",
                    data=candidates.to_csv(index=False).encode("utf-8"),
                    file_name="product_discovery_results.csv",
                    mime="text/csv",
                )
                st.caption("Evidence freshness: 0–7 days = fresh; 8–30 days = ageing; over 30 days = stale. Stale observations are excluded from the triage score until refreshed.")
                st.caption(
                    "Triage score is a prioritisation heuristic. The result table exposes its four components: "
                    "profit (0–40), freshness (0–25), supplied demand (0–20) and competition (0–15). "
                    "Component values are withheld whenever required evidence or inputs are incomplete. "
                    "The score is not a sales forecast or proof of viability."
                )
        except Exception as exc:
            st.error(f"Could not analyse these product observations: {exc}")


# -----------------------------
# SEARCH INTEREST TRENDS
# -----------------------------

elif page == "Search Interest Trends":
    st.title("Search Interest Trends")
    st.caption("Analyse manually exported Google Trends data. This is a research signal, not marketplace sales evidence.")
    st.info(
        "Google Trends reports relative search interest (indexed 0–100), not absolute search counts. "
        "A rising line does not prove that a product sells on Amazon or that it is commercially viable."
    )
    st.markdown(
        "[Open Google Trends](https://trends.google.com/trends/) and export an Interest over time chart as CSV. "
        "You can upload that original export directly, or use the normalised template below."
    )
    trend_template = trends_template()
    st.download_button(
        "Download search-interest CSV template",
        data=trend_template.to_csv(index=False).encode("utf-8"),
        file_name="search_interest_template.csv",
        mime="text/csv",
    )
    trend_upload = st.file_uploader(
        "Upload Google Trends export or normalised search-interest CSV", type=["csv"], key="search_interest_csv",
        help="Accepts the original Google Trends Interest over time CSV or the app template.",
    )
    if trend_upload is not None:
        try:
            trend_results = analyse_trends(load_trend_observations(trend_upload))
            if trend_results.empty:
                st.warning("No keyword observations were found.")
            else:
                st.dataframe(trend_results, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download trend analysis",
                    data=trend_results.to_csv(index=False).encode("utf-8"),
                    file_name="search_interest_analysis.csv",
                    mime="text/csv",
                )
        except Exception as exc:
            st.error(f"Could not analyse search-interest observations: {exc}")

# -----------------------------
# DATA SOURCES
# -----------------------------

elif page == "Data Sources":
    st.title("Product Data Imports")
    st.caption("Import product catalogue information from a source you are authorised to use.")
    st.info(
        "A product catalogue is not proof of Amazon demand, sales volume, supplier availability "
        "or a valid dropshipping arrangement. Use the Supplier Offer Review page for supplier terms."
    )
    uploaded = st.file_uploader("Upload product catalogue CSV", type=["csv"], key="product_catalogue_csv")
    if uploaded is not None:
        try:
            imported = import_products_csv(uploaded)
            st.write(f"Imported {len(imported)} product rows.")
            st.dataframe(imported, use_container_width=True, hide_index=True)
            st.download_button(
                "Download standardised product CSV",
                data=imported.to_csv(index=False).encode("utf-8"),
                file_name="standardised_products.csv",
                mime="text/csv",
            )
        except Exception as exc:
            st.error(f"Could not import this CSV: {exc}")

# -----------------------------
# CANDIDATE ANALYSIS
# -----------------------------

elif page == "Candidate Analysis":
    st.title("Dropshipping Candidate Analysis")
    st.caption("Compare unit economics using figures and evidence that you supply.")

    st.info(
        "This tool calculates from your inputs; it does not verify marketplace demand, "
        "sales, competition, supplier claims or fee estimates. Missing inputs stay "
        "visible rather than being invented."
    )

    template = candidate_template()
    st.download_button(
        "Download CSV template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="dropshipping_candidate_template.csv",
        mime="text/csv",
    )

    uploaded_candidates = st.file_uploader(
        "Upload candidate products CSV",
        type=["csv"],
        key="candidate_csv",
        help="Use the template columns. Include an evidence URL for each figure where possible.",
    )

    if uploaded_candidates is not None:
        try:
            candidate_frame = pd.read_csv(uploaded_candidates)
            analysed = analyse_candidates(candidate_frame)
            if analysed.empty:
                st.warning("No product candidates were found in this file.")
            else:
                complete_count = int(analysed["inputs_complete"].sum())
                st.metric("Candidates with core cost inputs", f"{complete_count}/{len(analysed)}")


                st.subheader("Link supporting research")
                st.caption(
                    "Optionally upload the evidence CSV from the Evidence Register. "
                    "Records are matched to candidates by product name, ignoring case and surrounding spaces."
                )
                linked_evidence_file = st.file_uploader(
                    "Upload evidence register CSV",
                    type=["csv"],
                    key="candidate_linked_evidence_csv",
                )
                if linked_evidence_file is not None:
                    try:
                        linked_frame = pd.read_csv(linked_evidence_file)
                        evidence_summary = summarise_evidence(linked_frame)
                        analysed["_product_key"] = analysed["product"].str.casefold().str.strip()
                        evidence_summary["_product_key"] = evidence_summary["product"].str.casefold().str.strip()
                        analysed = analysed.merge(
                            evidence_summary.drop(columns=["product"]),
                            on="_product_key",
                            how="left",
                        ).drop(columns=["_product_key"])
                        summary_columns = [
                            "evidence_records", "complete_records",
                            "records_needing_attention", "fresh_records",
                            "ageing_records", "stale_records", "unknown_age_records",
                            "distinct_metrics", "latest_observation",
                        ]
                        for column in summary_columns:
                            default = "" if column == "latest_observation" else 0
                            analysed[column] = analysed[column].fillna(default)
                        st.caption(
                            "Freshness bands: 0–7 days fresh, 8–30 days ageing, over 30 days stale. "
                            "These counts measure recency and basic completeness, not source reliability "
                            "or whether claims are true."
                        )
                        st.dataframe(
                            analysed[["product"] + summary_columns],
                            use_container_width=True,
                            hide_index=True,
                        )
                    except Exception as exc:
                        st.error(f"Could not link the evidence register: {exc}")
                st.caption(
                    "Unit profit = selling price − supplier cost − Marketplace fees − other unit costs. "
                    "Monthly profit is shown only where a monthly unit estimate was supplied."
                )

                display_columns = [
                    "product", "selling_price", "product_cost", "amazon_fees",
                    "other_unit_costs", "unit_profit", "margin_percent",
                    "unit_profit_price_down_5pct", "unit_profit_supplier_cost_up_10pct",
                    "unit_profit_combined_downside", "downside_scenario_status",
                    "monthly_units", "monthly_profit_estimate", "break_even_selling_price",
                    "validation_notes", "evidence_status", "evidence_url",
                ]
                display = analysed[display_columns].copy()
                display.columns = [
                    "Product", "Selling Price (£)", "Supplier Cost (£)",
                    "Marketplace Fees (£)", "Other Unit Costs (£)", "Unit Profit (£)",
                    "Margin (%)", "Profit if price falls 5% (£)",
                    "Profit if supplier cost rises 10% (£)",
                    "Profit under combined scenario (£)", "Combined Scenario Result",
                    "Monthly Units (estimate)", "Monthly Profit (estimate, £)",
                    "Break-even Price (£)", "Validation Notes", "Evidence Status", "Evidence URL",
                ]
                st.caption(
                    "Sensitivity checks are arithmetic scenarios, not forecasts: one assumes "
                    "selling price falls 5%, another assumes supplier cost rises 10%, and the "
                    "combined scenario applies both. They do not model every fee, tax, refund "
                    "or operational change."
                )
                st.dataframe(display, use_container_width=True, hide_index=True)

                st.download_button(
                    "Download analysed candidates",
                    data=analysed.to_csv(index=False).encode("utf-8"),
                    file_name="analysed_dropshipping_candidates.csv",
                    mime="text/csv",
                )

                incomplete = analysed[~analysed["inputs_complete"]]
                if not incomplete.empty:
                    st.warning(
                        f"{len(incomplete)} candidate(s) have incomplete or invalid unit-cost "
                        "inputs. Check the Validation Notes column; unit profit is withheld "
                        "until the required price and cost figures pass basic checks."
                    )

                chart_data = analysed[analysed["unit_profit"].notna()]
                if not chart_data.empty:
                    chart = px.bar(
                        chart_data,
                        x="product",
                        y="unit_profit",
                        title="Calculated unit profit from supplied inputs (£)",
                    )
                    st.plotly_chart(chart, use_container_width=True)
        except Exception as exc:
            st.error(f"Could not analyse this CSV: {exc}")

# -----------------------------
# EVIDENCE REGISTER
# -----------------------------

elif page == "Evidence Register":
    st.title("Dropshipping Research Evidence Register")
    st.caption("Keep observations, source links and dates together for later review.")

    st.info(
        "This register checks whether a record has basic provenance details. "
        "It does not open links, authenticate sources or verify that a claim is true. "
        "A source link is not proof of demand or sales."
    )

    template = evidence_template()
    st.download_button(
        "Download evidence CSV template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="dropshipping_evidence_template.csv",
        mime="text/csv",
    )

    uploaded_evidence = st.file_uploader(
        "Upload product evidence CSV",
        type=["csv"],
        key="evidence_csv",
        help="Record one observation per row, with its source URL and date observed.",
    )

    if uploaded_evidence is not None:
        try:
            evidence_frame = pd.read_csv(uploaded_evidence)
            evidence = analyse_evidence(evidence_frame)
            if evidence.empty:
                st.warning("No evidence records were found. Add a product or metric to each row.")
            else:
                complete = evidence["evidence_status"].eq(
                    "Complete — source still needs independent review"
                )
                st.metric("Records with basic provenance", f"{int(complete.sum())}/{len(evidence)}")
                st.caption("Freshness: 0–7 days = fresh; 8–30 days = ageing; over 30 days = stale. Unknown or future dates are marked Unknown or flagged in Evidence Status.")
                st.dataframe(evidence, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download checked evidence register",
                    data=evidence.to_csv(index=False).encode("utf-8"),
                    file_name="checked_dropshipping_evidence.csv",
                    mime="text/csv",
                )
                if not complete.all():
                    st.warning(
                        "Some records need attention. Check the Evidence Status column "
                        "for missing fields, malformed links or future dates."
                    )
        except Exception as exc:
            st.error(f"Could not process this evidence CSV: {exc}")

# -----------------------------
# PROFIT CALCULATOR
# -----------------------------

elif page == "Profit Calculator":
    st.title("Dropshipping Profit Calculator")
    st.caption("Model supplier-direct fulfilment using your own quotes and fee estimates.")
    c1, c2 = st.columns(2)
    with c1:
        selling_price = st.number_input("Amazon selling price (£)", min_value=0.01, value=24.99, step=0.50)
        supplier_cost = st.number_input("Supplier product cost (£)", min_value=0.0, value=7.00, step=0.50)
        supplier_delivery = st.number_input("Supplier delivery / fulfilment cost (£)", min_value=0.0, value=2.50, step=0.25)
    with c2:
        marketplace_fees = st.number_input("Amazon marketplace fees (£)", min_value=0.0, value=3.75, step=0.25)
        returns_allowance = st.number_input("Returns / refund allowance per order (£)", min_value=0.0, value=1.00, step=0.25)
        other_costs = st.number_input("Other per-order costs (£)", min_value=0.0, value=0.0, step=0.25)
    monthly_orders = st.number_input("Illustrative monthly orders (not a sales forecast)", min_value=0, value=30, step=5)

    total_cost = supplier_cost + supplier_delivery + marketplace_fees + returns_allowance + other_costs
    profit = selling_price - total_cost
    margin = profit / selling_price * 100
    monthly_profit = profit * monthly_orders

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.metric("Estimated profit per order", f"£{profit:,.2f}")
    c2.metric("Estimated margin", f"{margin:.1f}%")
    c3.metric("Illustrative monthly profit", f"£{monthly_profit:,.2f}")

    st.write("**Per-order cost breakdown**")
    st.dataframe(pd.DataFrame([
        {"Cost": "Supplier product", "Amount (£)": supplier_cost},
        {"Cost": "Supplier delivery / fulfilment", "Amount (£)": supplier_delivery},
        {"Cost": "Amazon marketplace fees", "Amount (£)": marketplace_fees},
        {"Cost": "Returns / refund allowance", "Amount (£)": returns_allowance},
        {"Cost": "Other costs", "Amount (£)": other_costs},
    ]), use_container_width=True, hide_index=True)
    if profit < 0:
        st.error("These assumptions produce a loss per order.")
    elif profit == 0:
        st.warning("These assumptions break even before any unlisted overheads or taxes.")
    else:
        st.success("Positive estimated per-order profit before unlisted overheads and taxes.")
    st.caption("All figures are user-entered assumptions, not verified supplier quotes, Amazon fees or demand. Monthly orders are an illustration, not a forecast. Include VAT, refunds, chargebacks, currency conversion and other applicable costs where relevant.")

# -----------------------------
# INVENTORY SIMULATOR
# -----------------------------

elif page == "Supplier Offer Review":
    st.title("Supplier Offer Review")
    st.caption("Compare supplier offers from CSVs you are authorised to use. No supplier is contacted and stock is not checked live.")
    st.info(
        "A completed record is not an approved supplier. Independently confirm the supplier's "
        "identity, current stock and prices, delivery destination, packaging, returns process, "
        "invoices and Amazon policy compliance before any real business use."
    )
    template = supplier_template()
    st.download_button(
        "Download supplier-offer CSV template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="supplier_offer_template.csv",
        mime="text/csv",
    )
    uploaded_offers = st.file_uploader(
        "Upload supplier offers CSV", type=["csv"], key="supplier_offers_csv",
        help="Use one row per supplier and product offer. Never include passwords or API keys.",
    )
    if uploaded_offers is not None:
        try:
            supplier_frame = pd.read_csv(uploaded_offers)
            offers = analyse_supplier_offers(supplier_frame)
            if offers.empty:
                st.warning("No supplier offers were found.")
            else:
                summary = summarise_supplier_readiness(offers)
                ready = summary["ready_offers"]
                metric_a, metric_b, metric_c = st.columns(3)
                metric_a.metric("Ready for manual verification", ready)
                metric_b.metric("Needs review", summary["needs_review"])
                metric_c.metric("Total offers", summary["total_offers"])
                st.caption("Ready means required fields passed basic checks; it is not supplier approval. Stale evidence, unavailable or unconfirmed stock, unconfirmed dropshipping terms and invalid numeric values are flagged.")
                if summary["issue_counts"]:
                    st.subheader("Most common information gaps")
                    issue_table = pd.DataFrame(
                        [{"Review issue": issue, "Offers affected": count}
                         for issue, count in summary["issue_counts"].items()]
                    )
                    st.dataframe(issue_table, use_container_width=True, hide_index=True)
                freshness_table = pd.DataFrame(
                    [{"Evidence freshness": label, "Offers": count}
                     for label, count in summary["freshness_counts"].items()]
                )
                if not freshness_table.empty:
                    st.subheader("Supplier evidence freshness")
                    st.dataframe(freshness_table, use_container_width=True, hide_index=True)
                st.dataframe(offers, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download reviewed supplier offers",
                    data=offers.to_csv(index=False).encode("utf-8"),
                    file_name="reviewed_supplier_offers.csv",
                    mime="text/csv",
                )
                st.warning(
                    "Completeness check only: this does not verify suppliers, confirm blind "
                    "shipping, check live inventory or establish policy compliance."
                )

                st.divider()
                st.subheader("Match offers to product candidates")
                st.caption(
                    "Upload a candidate CSV with Product, Selling Price, Marketplace Fees and "
                    "Other Unit Costs. Matching uses exact product names (ignoring case and "
                    "surrounding spaces); unmatched or differently named items are not guessed."
                )
                candidate_match_file = st.file_uploader(
                    "Upload candidate economics CSV",
                    type=["csv"],
                    key="supplier_candidate_match_csv",
                )
                if candidate_match_file is not None:
                    try:
                        candidate_rows = pd.read_csv(candidate_match_file)
                        matched = add_supplier_comparison_context(match_supplier_offers_to_candidates(candidate_rows, supplier_frame))
                        if matched.empty:
                            st.info("No exact product-name matches were found.")
                        else:
                            st.dataframe(matched, use_container_width=True, hide_index=True)
                            st.caption(
                                "Cost comparison is limited to offers that pass basic completeness checks. "
                                "Ties are shown equally; incomplete offers are not compared. The lowest "
                                "supplied landed cost is not automatically the best supplier."
                            )
                            st.caption(
                                "Estimated unit profit uses the candidate's supplied selling price, "
                                "marketplace fees and other costs plus each supplier's stated product "
                                "and delivery costs. It is not a verified profit figure. A ready status "
                                "still requires independent manual verification."
                            )
                            st.download_button(
                                "Download matched supplier economics",
                                data=matched.to_csv(index=False).encode("utf-8"),
                                file_name="matched_supplier_economics.csv",
                                mime="text/csv",
                            )
                    except Exception as exc:
                        st.error(f"Could not match these files: {exc}")
        except Exception as exc:
            st.error(f"Could not review this supplier CSV: {exc}")


st.divider()
st.caption("Amazon Dropshipping Intelligence | Research and workflow platform")
