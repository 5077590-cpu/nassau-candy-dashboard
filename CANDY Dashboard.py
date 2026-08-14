"""
Nassau Candy Distributor - Route & Shipping Performance Dashboard

Run:
python -m streamlit run "CANDY Dashboard.py"

The app accepts:
1. nassau_candy_clean.csv.csv   <- the filename shown in your VS Code
2. nassau_candy_clean.csv
3. An uploaded CSV through the sidebar

The current cleaned file is a SUMMARY/PIVOT-style CSV, not the original
order-level transaction file. This dashboard therefore detects that format
and builds charts from the valid summary tables without pretending the
negative lead-time values are valid.
"""

from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px

# ------------------------------------------------------------
# PAGE
# ------------------------------------------------------------

st.set_page_config(
    page_title="Nassau Candy | Shipping Analytics",
    page_icon="🍫",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent

# Exact filename shown in the user's VS Code + fallback
FILE_CANDIDATES = [
    BASE_DIR / "nassau_candy_clean.csv.csv",
    BASE_DIR / "nassau_candy_clean.csv",
    BASE_DIR / "data" / "nassau_candy_clean.csv",
]

SHIP_MODES = ["First Class", "Same Day", "Second Class", "Standard Class"]

MODE_TO_CATEGORY = {
    "First Class": "Expedited",
    "Same Day": "Expedited",
    "Second Class": "Intermediate",
    "Standard Class": "Standard",
}

# ------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------

def find_local_file():
    for path in FILE_CANDIDATES:
        if path.exists():
            return path
    return None


@st.cache_data
def read_csv_from_path(path_string):
    return pd.read_csv(path_string)


def read_uploaded_file(uploaded_file):
    return pd.read_csv(uploaded_file)


def clean_columns(df):
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


def to_num(series):
    return pd.to_numeric(series, errors="coerce")


# ------------------------------------------------------------
# LOAD DATA
# ------------------------------------------------------------

st.sidebar.title("🍫 Nassau Candy")
st.sidebar.caption("Route & Shipping Performance Dashboard")
st.sidebar.markdown("---")

uploaded = st.sidebar.file_uploader(
    "nassau_candy_clean.csv",
    type=["csv"],
    help="Optional. If you do not upload a file, the app reads the CSV from the same folder as this Python file.",
)

if uploaded is not None:
    raw = read_uploaded_file(uploaded)
    source_name = uploaded.name
else:
    local_file = find_local_file()

    if local_file is None:
        st.error(
            "CSV file not found.\n\n"
            "Put your CSV beside 'CANDY Dashboard.py'.\n\n"
            "Expected filename:\n"
            "nassau_candy_clean.csv.csv\n\n"
            "or:\n"
            "nassau_candy_clean.csv"
        )
        st.stop()

    raw = read_csv_from_path(str(local_file))
    source_name = local_file.name

df = clean_columns(raw)

# ------------------------------------------------------------
# DETECT DATA TYPE
# ------------------------------------------------------------

raw_mode = (
    "Order_Date" in df.columns
    and "Ship_Date" in df.columns
)

summary_mode = (
    "State/Region" in df.columns
    and "Shipment Volume" in df.columns
    and "Average Lead Time" in df.columns
)

# ============================================================
# RAW ORDER-LEVEL DATA MODE
# ============================================================

if raw_mode:

    st.sidebar.success("Order-level shipment data detected.")

    df["Order_Date"] = pd.to_datetime(df["Order_Date"], errors="coerce")
    df["Ship_Date"] = pd.to_datetime(df["Ship_Date"], errors="coerce")

    df["Lead_Time_Days"] = (
        df["Ship_Date"] - df["Order_Date"]
    ).dt.days

    df["Lead_Time_Status"] = np.select(
        [
            df["Order_Date"].isna(),
            df["Ship_Date"].isna(),
            df["Lead_Time_Days"] < 0,
        ],
        [
            "Missing Date",
            "Missing Date",
            "Invalid - Negative",
        ],
        default="Valid",
    )

    if "Delay_Flag" not in df.columns:
        df["Delay_Flag"] = (
            df["Lead_Time_Days"] > 30
        ).astype(int)

    if "Sales" not in df.columns:
        df["Sales"] = 0
    df["Sales"] = to_num(df["Sales"]).fillna(0)

    if "Ship_Mode" not in df.columns:
        df["Ship_Mode"] = "Unknown"

    if "State" not in df.columns:
        if "State/Region" in df.columns:
            df["State"] = df["State/Region"]
        else:
            df["State"] = "Unknown"

    if "Region" not in df.columns:
        df["Region"] = "Unknown"

    df["Shipping_Category"] = df["Ship_Mode"].map(
        MODE_TO_CATEGORY
    ).fillna("Other")

    df["Route"] = (
        df["State"].fillna("Unknown").astype(str)
        + " → "
        + df["Ship_Mode"].fillna("Unknown").astype(str)
    )

    # Remove invalid negative lead times from performance calculations
    valid_df = df[
        (df["Lead_Time_Days"].notna())
        & (df["Lead_Time_Days"] >= 0)
    ].copy()

    st.title("🍫 Nassau Candy Distributor")
    st.subheader("Route & Shipping Performance Dashboard")
    st.caption(
        f"Source: {source_name} | Order-level analysis"
    )

    # Filters
    st.sidebar.header("Filters")

    valid_dates = df["Order_Date"].dropna()

    if not valid_dates.empty:
        date_range = st.sidebar.date_input(
            "Order date range",
            value=(
                valid_dates.min().date(),
                valid_dates.max().date(),
            ),
        )

        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
        else:
            start_date = valid_dates.min().date()
            end_date = valid_dates.max().date()

        valid_df = valid_df[
            valid_df["Order_Date"].dt.date.between(
                start_date, end_date
            )
        ]

    modes = sorted(
        valid_df["Ship_Mode"].dropna().unique()
    )

    selected_modes = st.sidebar.multiselect(
        "Ship Mode",
        modes,
        default=modes,
    )

    valid_df = valid_df[
        valid_df["Ship_Mode"].isin(selected_modes)
    ]

    # KPIs
    k1, k2, k3, k4, k5 = st.columns(5)

    k1.metric("📦 Shipments", f"{len(valid_df):,}")

    k2.metric(
        "⏱ Average Lead Time",
        f"{valid_df['Lead_Time_Days'].mean():.1f} days"
        if not valid_df.empty else "N/A",
    )

    k3.metric(
        "📊 Median Lead Time",
        f"{valid_df['Lead_Time_Days'].median():.1f} days"
        if not valid_df.empty else "N/A",
    )

    k4.metric(
        "⚠️ Delay Rate",
        f"{valid_df['Delay_Flag'].mean() * 100:.1f}%"
        if not valid_df.empty else "N/A",
    )

    k5.metric(
        "💰 Total Sales",
        f"${valid_df['Sales'].sum():,.0f}",
    )

    if valid_df.empty:
        st.warning("No valid shipments match the selected filters.")
        st.stop()

    tabs = st.tabs(
        [
            "📊 Route Efficiency",
            "🗺️ Geographic Analysis",
            "🚚 Ship Mode",
            "🔎 Shipment Details",
        ]
    )

    with tabs[0]:
        route = (
            valid_df.groupby(
                ["Route", "State", "Ship_Mode"]
            )
            .agg(
                Shipments=("Order_ID", "count"),
                Avg_Lead_Time=("Lead_Time_Days", "mean"),
                Lead_Time_Variability=("Lead_Time_Days", "std"),
                Delay_Rate=("Delay_Flag", "mean"),
            )
            .reset_index()
        )

        route["Lead_Time_Variability"] = (
            route["Lead_Time_Variability"].fillna(0)
        )
        route["Delay_Rate"] *= 100

        top = route.sort_values("Avg_Lead_Time").head(10)

        st.subheader("🏆 Top 10 Fastest Routes")

        fig = px.bar(
            top.sort_values("Avg_Lead_Time"),
            x="Avg_Lead_Time",
            y="Route",
            orientation="h",
            text_auto=".1f",
            title="Top 10 Fastest Routes",
            labels={
                "Avg_Lead_Time": "Average Lead Time (Days)"
            },
        )
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("🐢 Bottom 10 Slowest Routes")

        bottom = route.sort_values(
            "Avg_Lead_Time",
            ascending=False,
        ).head(10)

        fig2 = px.bar(
            bottom.sort_values("Avg_Lead_Time"),
            x="Avg_Lead_Time",
            y="Route",
            orientation="h",
            text_auto=".1f",
            title="Bottom 10 Slowest Routes",
            labels={
                "Avg_Lead_Time": "Average Lead Time (Days)"
            },
        )
        st.plotly_chart(fig2, use_container_width=True)

        st.dataframe(
            route.sort_values("Avg_Lead_Time").round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tabs[1]:
        state = (
            valid_df.groupby("State")
            .agg(
                Shipments=("Order_ID", "count"),
                Avg_Lead_Time=("Lead_Time_Days", "mean"),
                Delay_Rate=("Delay_Flag", "mean"),
            )
            .reset_index()
        )

        state["Delay_Rate"] *= 100

        st.subheader("🗺️ Average Lead Time by State")

        fig = px.bar(
            state.sort_values(
                "Avg_Lead_Time",
                ascending=False,
            ).head(15),
            x="State",
            y="Avg_Lead_Time",
            color="Delay_Rate",
            text_auto=".1f",
            title="Highest Average Lead Time States",
            labels={
                "Avg_Lead_Time": "Average Lead Time (Days)",
                "Delay_Rate": "Delay Rate (%)",
            },
        )
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            state.sort_values(
                "Avg_Lead_Time",
                ascending=False,
            ).round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tabs[2]:
        mode = (
            valid_df.groupby("Ship_Mode")
            .agg(
                Shipments=("Order_ID", "count"),
                Avg_Lead_Time=("Lead_Time_Days", "mean"),
                Delay_Rate=("Delay_Flag", "mean"),
            )
            .reset_index()
        )

        mode["Delay_Rate"] *= 100

        c1, c2 = st.columns(2)

        with c1:
            fig = px.bar(
                mode,
                x="Ship_Mode",
                y="Avg_Lead_Time",
                color="Ship_Mode",
                text_auto=".1f",
                title="Average Lead Time by Ship Mode",
            )
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            fig = px.pie(
                mode,
                names="Ship_Mode",
                values="Shipments",
                hole=0.45,
                title="Shipment Share by Ship Mode",
            )
            st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            mode.round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tabs[3]:
        st.subheader("📦 Shipment Details")

        cols = [
            c for c in [
                "Order_ID",
                "Order_Date",
                "Ship_Date",
                "Ship_Mode",
                "State",
                "Lead_Time_Days",
                "Lead_Time_Status",
                "Sales",
            ]
            if c in df.columns
        ]

        st.dataframe(
            df[cols].sort_values(
                "Order_Date",
                ascending=False,
            ),
            use_container_width=True,
            hide_index=True,
        )

# ============================================================
# CURRENT USER CSV: SUMMARY / PIVOT DATA
# ============================================================

elif summary_mode:

    st.sidebar.warning(
        "Summary/pivot CSV detected"
    )

    # --------------------------------------------------------
    # State summary: only rows having Rank
    # --------------------------------------------------------

    state_data = df[
        df["Rank"].notna()
    ][
        [
            "Rank",
            "State/Region",
            "Shipment Volume",
            "Average Lead Time",
            "Ship Mode",
            "Shipping Category",
        ]
    ].copy()

    state_data["Shipment Volume"] = to_num(
        state_data["Shipment Volume"]
    )

    state_data["Average Lead Time"] = to_num(
        state_data["Average Lead Time"]
    )

    state_data = state_data.dropna(
        subset=["State/Region", "Shipment Volume"]
    )

    # --------------------------------------------------------
    # Ship-mode pivot embedded in columns Unnamed 9-12
    # --------------------------------------------------------

    mode_data = pd.DataFrame(
        columns=[
            "Ship Mode",
            "Lead Time Variability",
            "Shipment Volume",
            "Average Lead Time",
        ]
    )

    if "Unnamed: 9" in df.columns:

        mode_data = df[
            df["Unnamed: 9"].isin(SHIP_MODES)
        ][
            [
                "Unnamed: 9",
                "Unnamed: 10",
                "Unnamed: 11",
                "Unnamed: 12",
            ]
        ].copy()

        mode_data.columns = [
            "Ship Mode",
            "Lead Time Variability",
            "Shipment Volume",
            "Average Lead Time",
        ]

        mode_data["Lead Time Variability"] = to_num(
            mode_data["Lead Time Variability"]
        )

        mode_data["Shipment Volume"] = to_num(
            mode_data["Shipment Volume"]
        )

        mode_data["Average Lead Time"] = to_num(
            mode_data["Average Lead Time"]
        )

        mode_data["Shipping Category"] = (
            mode_data["Ship Mode"].map(
                MODE_TO_CATEGORY
            )
        )

    # --------------------------------------------------------
    # Page
    # --------------------------------------------------------

    st.title("🍫 Nassau Candy Distributor")
    st.subheader("Route & Shipping Performance Dashboard")

    st.caption(
        f"Source: {source_name} | "
        "Dashboard generated from the cleaned summary CSV"
    )

    st.info(
        "Your current CSV contains summary/pivot tables rather than "
        "the original order-level dates. The dashboard uses the "
        "available shipment-volume and ship-mode summaries. "
        "The negative lead-time values in this file are flagged as "
        "invalid and are NOT treated as real delivery times."
    )

    # --------------------------------------------------------
    # KPI CARDS
    # --------------------------------------------------------

    total_shipments = (
        mode_data["Shipment Volume"].sum()
        if not mode_data.empty
        else state_data["Shipment Volume"].sum()
    )

    avg_variability = (
        mode_data["Lead Time Variability"].mean()
        if not mode_data.empty
        else np.nan
    )

    invalid_lead_count = int(
        (state_data["Average Lead Time"] < 0).sum()
    )

    k1, k2, k3, k4, k5 = st.columns(5)

    k1.metric(
        "📦 Total Shipments",
        f"{total_shipments:,.0f}",
    )

    k2.metric(
        "🗺️ States / Regions",
        f"{state_data['State/Region'].nunique():,}",
    )

    k3.metric(
        "🚚 Ship Modes",
        f"{mode_data['Ship Mode'].nunique():,}"
        if not mode_data.empty else "N/A",
    )

    k4.metric(
        "📊 Avg Lead-Time Variability",
        f"{avg_variability:,.1f}"
        if pd.notna(avg_variability)
        else "N/A",
    )

    k5.metric(
        "⚠️ Invalid Lead-Time States",
        f"{invalid_lead_count:,}",
    )

    st.markdown("---")

    # --------------------------------------------------------
    # FILTERS
    # --------------------------------------------------------

    st.sidebar.header("Dashboard Filters")

    selected_modes = st.sidebar.multiselect(
        "Ship Mode",
        sorted(mode_data["Ship Mode"].unique())
        if not mode_data.empty
        else [],
        default=sorted(mode_data["Ship Mode"].unique())
        if not mode_data.empty
        else [],
    )

    if selected_modes and not mode_data.empty:
        filtered_mode = mode_data[
            mode_data["Ship Mode"].isin(selected_modes)
        ]
    else:
        filtered_mode = mode_data.copy()

    selected_states = st.sidebar.multiselect(
        "State / Region",
        sorted(state_data["State/Region"].unique()),
        default=[],
    )

    if selected_states:
        filtered_state = state_data[
            state_data["State/Region"].isin(selected_states)
        ]
    else:
        filtered_state = state_data.copy()

    # --------------------------------------------------------
    # TABS
    # --------------------------------------------------------

    tabs = st.tabs(
        [
            "📊 Overview",
            "🗺️ Geographic Analysis",
            "🚚 Ship Mode Analysis",
            "🔎 Route Ranking",
            "🧹 Data Quality",
        ]
    )

    # ========================================================
    # OVERVIEW
    # ========================================================

    with tabs[0]:

        st.header("📊 Shipping Overview")

        c1, c2 = st.columns(2)

        with c1:

            st.subheader(
                "Shipment Volume by State / Region"
            )

            chart_state = (
                filtered_state
                .sort_values(
                    "Shipment Volume",
                    ascending=False,
                )
                .head(10)
            )

            fig = px.bar(
                chart_state,
                x="State/Region",
                y="Shipment Volume",
                text_auto=".0f",
                title="Top 10 States by Shipment Volume",
                labels={
                    "State/Region": "State / Region",
                    "Shipment Volume": "Shipment Volume",
                },
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

        with c2:

            st.subheader(
                "Shipment Mix by Ship Mode"
            )

            if not filtered_mode.empty:

                fig = px.pie(
                    filtered_mode,
                    names="Ship Mode",
                    values="Shipment Volume",
                    hole=0.45,
                    title="Shipment Distribution by Ship Mode",
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                )

        st.markdown("---")

        st.subheader(
            "Shipping Category Distribution"
        )

        if not filtered_mode.empty:

            category_data = (
                filtered_mode.groupby(
                    "Shipping Category",
                    as_index=False,
                )["Shipment Volume"]
                .sum()
            )

            fig = px.pie(
                category_data,
                names="Shipping Category",
                values="Shipment Volume",
                hole=0.4,
                title="Standard vs Intermediate vs Expedited",
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

    # ========================================================
    # GEOGRAPHIC ANALYSIS
    # ========================================================

    with tabs[1]:

        st.header("🗺️ Geographic Bottleneck Analysis")

        st.caption(
            "High shipment volume combined with poor/invalid lead-time "
            "values should be investigated in the source data."
        )

        c1, c2 = st.columns(2)

        with c1:

            fig = px.bar(
                filtered_state.sort_values(
                    "Shipment Volume",
                    ascending=False,
                ).head(10),
                x="Shipment Volume",
                y="State/Region",
                orientation="h",
                text_auto=".0f",
                title="Top 10 States by Shipment Volume",
            )

            fig.update_layout(
                yaxis={"categoryorder": "total ascending"}
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

        with c2:

            # Lead time values are negative in the supplied file.
            # Show them only as a data-quality diagnostic.
            diagnostic = (
                filtered_state
                .sort_values(
                    "Average Lead Time"
                )
                .head(10)
            )

            fig = px.bar(
                diagnostic,
                x="Average Lead Time",
                y="State/Region",
                orientation="h",
                text_auto=".1f",
                title="Lead-Time Diagnostic — Source Values",
            )

            fig.add_vline(
                x=0,
                line_dash="dash",
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

        st.subheader(
            "State / Region Performance Table"
        )

        st.dataframe(
            filtered_state[
                [
                    "Rank",
                    "State/Region",
                    "Shipment Volume",
                    "Average Lead Time",
                    "Ship Mode",
                    "Shipping Category",
                ]
            ].round(2),
            use_container_width=True,
            hide_index=True,
        )

    # ========================================================
    # SHIP MODE
    # ========================================================

    with tabs[2]:

        st.header("🚚 Ship Mode Performance")

        if filtered_mode.empty:

            st.warning("No ship modes selected.")

        else:

            c1, c2 = st.columns(2)

            with c1:

                fig = px.bar(
                    filtered_mode.sort_values(
                        "Shipment Volume",
                        ascending=False,
                    ),
                    x="Ship Mode",
                    y="Shipment Volume",
                    color="Ship Mode",
                    text_auto=".0f",
                    title="Shipment Volume by Ship Mode",
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                )

            with c2:

                fig = px.bar(
                    filtered_mode.sort_values(
                        "Lead Time Variability",
                        ascending=False,
                    ),
                    x="Ship Mode",
                    y="Lead Time Variability",
                    color="Ship Mode",
                    text_auto=".1f",
                    title="Lead-Time Variability by Ship Mode",
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                )

            st.subheader(
                "Standard vs Expedited Shipping"
            )

            category_data = (
                filtered_mode.groupby(
                    "Shipping Category",
                    as_index=False,
                )
                .agg(
                    Shipment_Volume=(
                        "Shipment Volume",
                        "sum",
                    ),
                    Avg_Variability=(
                        "Lead Time Variability",
                        "mean",
                    ),
                )
            )

            category_data["Shipping Category"] = (
                category_data["Shipping Category"]
                .fillna("Other")
            )

            st.dataframe(
                category_data.round(2),
                use_container_width=True,
                hide_index=True,
            )

            st.subheader("Ship Mode Summary")

            st.dataframe(
                filtered_mode.round(2),
                use_container_width=True,
                hide_index=True,
            )

    # ========================================================
    # ROUTE RANKING
    # ========================================================

    with tabs[3]:

        st.header("🔎 Route / State Ranking")

        ranking = filtered_state.copy()

        ranking["Rank by Shipment Volume"] = (
            ranking["Shipment Volume"]
            .rank(
                ascending=False,
                method="dense",
            )
            .astype(int)
        )

        c1, c2 = st.columns(2)

        with c1:

            st.subheader(
                "🏆 Highest Volume Routes / States"
            )

            top = ranking.sort_values(
                "Shipment Volume",
                ascending=False,
            ).head(10)

            st.dataframe(
                top[
                    [
                        "State/Region",
                        "Shipment Volume",
                        "Average Lead Time",
                    ]
                ].round(2),
                use_container_width=True,
                hide_index=True,
            )

        with c2:

            st.subheader(
                "⚠️ Source Lead-Time Ranking"
            )

            slow = ranking.sort_values(
                "Average Lead Time",
                ascending=False,
            ).head(10)

            st.dataframe(
                slow[
                    [
                        "State/Region",
                        "Shipment Volume",
                        "Average Lead Time",
                    ]
                ].round(2),
                use_container_width=True,
                hide_index=True,
            )

        st.info(
            "For a true fastest/slowest route ranking, the original "
            "order-level dataset with Order Date and Ship Date is required. "
            "The supplied cleaned CSV contains negative lead-time summary values."
        )

    # ========================================================
    # DATA QUALITY
    # ========================================================

    with tabs[4]:

        st.header("🧹 Data Cleaning & Validation")

        total_rows = len(df)
        missing_state = int(
            df["State/Region"].isna().sum()
        )
        negative_lead = int(
            (state_data["Average Lead Time"] < 0).sum()
        )

        q1, q2, q3, q4 = st.columns(4)

        q1.metric(
            "Rows in CSV",
            f"{total_rows:,}",
        )

        q2.metric(
            "Missing State/Region",
            f"{missing_state:,}",
        )

        q3.metric(
            "Negative Lead-Time States",
            f"{negative_lead:,}",
        )

        q4.metric(
            "Detected Ship Modes",
            f"{len(mode_data):,}",
        )

        st.markdown("---")

        st.subheader(
            "⚠️ Important Issue Found in Current CSV"
        )

        st.warning(
            "The Average Lead Time values in the uploaded CSV are negative "
            "(for example -4350 and -6035). A real shipping lead time should "
            "normally be zero or positive. Do NOT convert these to positive "
            "values using ABS(). The original Order Date and Ship Date should "
            "be used to recalculate Lead Time = Ship Date - Order Date."
        )

        st.subheader(
            "Recommended corrected source columns"
        )

        st.code(
            "Order_Date\n"
            "Ship_Date\n"
            "Ship_Mode\n"
            "State / Province\n"
            "Region\n"
            "Order_ID\n"
            "Sales",
            language="text",
        )

else:

    st.error(
        "This CSV format is not recognized.\n\n"
        "The current dashboard expects either an order-level dataset "
        "with Order_Date and Ship_Date, or the cleaned summary CSV "
        "containing State/Region, Shipment Volume and Average Lead Time."
    )

    st.write("Columns found in your file:")
    st.write(df.columns.tolist())

# ------------------------------------------------------------
# FOOTER
# ------------------------------------------------------------

st.markdown("---")
st.caption(
    "Nassau Candy Distributor | Route & Shipping Performance Dashboard"
)