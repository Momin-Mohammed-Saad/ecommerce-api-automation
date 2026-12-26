"""Simple, beginner-friendly e-commerce analysis with Pandas."""

from pathlib import Path
import pandas as pd


def generate_reports(customers: pd.DataFrame, orders: pd.DataFrame,
                     order_items: pd.DataFrame, products: pd.DataFrame,
                     output_dir: str = "outputs") -> dict:
    """Create summary CSVs and a Markdown report; return headline metrics."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    # Check necessary fields so missing columns produce a useful error.
    required = {
        "customers": (customers, ["customer_id", "customer_unique_id", "customer_state"]),
        "orders": (orders, ["order_id", "customer_id", "order_status"]),
        "order_items": (order_items, ["order_id", "product_id", "price"]),
        "products": (products, ["product_id", "product_category_name"]),
    }
    for name, (df, columns) in required.items():
        missing = [column for column in columns if column not in df.columns]
        if missing:
            raise ValueError(f"{name} is missing expected columns: {missing}")

    # One row per order and customer; one row per order item.
    customer_details = customers[
        ["customer_id", "customer_unique_id", "customer_state"]
    ].rename(columns={"customer_state": "customer_state_from_customers"})
    orders_customers = orders.merge(
        customer_details,
        on="customer_id", how="left", validate="many_to_one",
    )
    items_products = order_items.merge(
        products[["product_id", "product_category_name"]],
        on="product_id", how="left", validate="many_to_one",
    )
    item_details = items_products.merge(
        orders[["order_id", "order_status"]],
        on="order_id", how="left", validate="many_to_one",
    )
    if len(item_details) != len(order_items):
        raise ValueError("Merge changed the number of order-item rows.")

    # Keep counts at the correct level (orders rather than item rows).
    total_orders = orders["order_id"].nunique()
    purchasing_customers = orders_customers["customer_unique_id"].nunique()
    status_counts = orders["order_status"].value_counts(dropna=False).rename_axis(
        "order_status"
    ).reset_index(name="order_count")

    state_order_counts = orders_customers.groupby(
        "customer_state_from_customers", dropna=False
    )["order_id"].nunique().reset_index(name="order_count").sort_values(
        "order_count", ascending=False
    ).rename(
        columns={"customer_state_from_customers": "customer_state"}
    )
    top_customer_states = orders_customers.groupby(
        "customer_state_from_customers"
    )["customer_unique_id"].nunique().sort_values(
        ascending=False
    ).head(5).rename_axis("customer_state").reset_index(
        name="unique_customers"
    )

    # Delivered order-item prices only. Excludes freight, taxes and refunds.
    delivered = item_details.loc[item_details["order_status"] == "delivered"].copy()
    delivered["price"] = pd.to_numeric(delivered["price"], errors="coerce")
    delivered_value = float(delivered["price"].sum())
    category_sales = delivered.groupby(
        "product_category_name", dropna=False
    )["price"].sum().reset_index(name="item_sales_value").sort_values(
        "item_sales_value", ascending=False
    )
    category_sales["product_category_name"] = category_sales[
        "product_category_name"
    ].fillna("Unknown")

    status_counts.to_csv(output / "order_status_summary.csv", index=False)
    state_order_counts.to_csv(output / "orders_by_customer_state.csv", index=False)
    category_sales.to_csv(output / "product_category_sales.csv", index=False)

    top_categories = category_sales.head(5)
    status_rows = "\n".join(
        f"| {row.order_status if pd.notna(row.order_status) else 'Unknown'} "
        f"| {row.order_count:,} |"
        for row in status_counts.itertuples(index=False)
    ) or "| No order records available | — |"
    customer_state_rows = "\n".join(
        f"| {row.customer_state} | {row.unique_customers:,} |"
        for row in top_customer_states.itertuples(index=False)
    ) or "| No customer state data available | — |"
    category_rows = "\n".join(
        f"| {row.product_category_name} | {row.item_sales_value:,.2f} |"
        for row in top_categories.itertuples(index=False)
    ) or "| No delivered order items were found | — |"
    report = f"""# AlmaBetter E-Commerce API — Analysis Report

This report summarizes the customer, order, order-item, and product data available when the analysis ran.

## Executive Summary

The analysis covers **{total_orders:,} unique orders** and **{purchasing_customers:,} unique purchasing customers**. The **delivered-order item sales value** was **{delivered_value:,.2f}** in the source dataset's monetary units. This is item price value, not revenue or profit.

## Key Business Metrics

| Metric | Result | Definition |
| --- | ---: | --- |
| Unique orders | {total_orders:,} | Distinct order IDs in the orders data |
| Unique purchasing customers | {purchasing_customers:,} | Distinct `customer_unique_id` values linked to orders |
| Delivered-order item sales value | {delivered_value:,.2f} | Sum of item prices for items in delivered orders; not revenue or profit |

## Order Performance

Order records by status:

| Order status | Count |
| --- | ---: |
{status_rows}

## Customer Insights

The table ranks states by distinct purchasing customers (`customer_unique_id`):

| Customer state | Unique purchasing customers |
| --- | ---: |
{customer_state_rows}

## Product Category Performance

Top five categories by **delivered-order item sales value** (sum of item `price`):

| Product category | Delivered-order item sales value |
| --- | ---: |
{category_rows}

## Business Recommendations

- Use the delivered-order category ranking to inform category-level merchandising and availability reviews; treat it as item sales value, not profit.
- Review the order-status breakdown to decide whether any non-delivered orders need operational follow-up.
- Use the customer-state ranking to guide where to focus customer communications and retention efforts.

## Metric Definitions and Data Notes

- Values reflect the data available when the program ran; no estimates or external data are added.
- This report does not specify a reporting date range.
- Delivered-order item sales value sums `price` only. It excludes freight, taxes, refunds, and accounting adjustments, so it is not payment revenue or profit.
- Monetary units follow the source dataset; no currency conversion is applied.
- Product categories with missing names are labeled `Unknown`.

## Generated CSV files

- `order_status_summary.csv`
- `orders_by_customer_state.csv`
- `product_category_sales.csv`
"""
    (output / "analysis_report.md").write_text(report, encoding="utf-8")
    return {"total_orders": total_orders,
            "purchasing_customers": purchasing_customers,
            "delivered_item_value": delivered_value,
            "top_customer_states": top_customer_states.to_dict(orient="records")}
