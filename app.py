import json
from urllib.parse import urlencode

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from src.digital_twin.digital_twin import DigitalTwin

from src.digital_twin.visualization import (
    create_factory_figure,
    get_machine_status
)


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Smart Factory Digital Twin",
    page_icon="🏭",
    layout="wide"
)

st.title("🏭 Smart Factory Intelligence System")

st.caption(
    "Industrial IoT | Predictive Maintenance | "
    "Digital Twin | Industrial Analytics"
)


# ==========================================
# INITIALIZE DIGITAL TWIN
# ==========================================

def get_twin():
    if "factory_twin_instance" not in st.session_state:
        st.session_state.factory_twin_instance = DigitalTwin()
    return st.session_state.factory_twin_instance


try:
    twin = get_twin()
except (OSError, ValueError, KeyError) as error:
    st.error(f"Digital twin initialization failed: {error}")
    st.stop()


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def format_percentage(value):

    if value is None or pd.isna(value):

        return "N/A"

    return f"{value:.1f}%"


def format_number(value, decimals=2):

    if value is None or pd.isna(value):

        return "N/A"

    return f"{value:.{decimals}f}"



def fetch_section(endpoint):
    try:
        return twin.fetch(endpoint)
    except (requests.RequestException, ValueError) as error:
        st.error(f"Data unavailable: {error}")
        return None


def export_reports(data, name):
    df = pd.DataFrame(data)
    left, right = st.columns(2)
    left.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"),
                         f"{name}.csv", "text/csv", key=f"{name}_csv")
    right.download_button("Download JSON", json.dumps(data, indent=2, default=str),
                          f"{name}.json", "application/json", key=f"{name}_json")


def show_performance_chart(records, key):
    frame = pd.DataFrame(records).reindex(
        columns=["machine_id", "health_score", "oee"]
    )
    frame = frame.rename(columns={
        "health_score": "Health score", "oee": "OEE"
    })
    for column in ["Health score", "OEE"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    long = frame.melt(id_vars="machine_id", var_name="Metric",
                      value_name="Percentage").dropna(subset=["Percentage"])
    if long.empty:
        st.info("No performance metrics available yet.")
        return
    fig = px.bar(long, x="machine_id", y="Percentage", color="Metric",
                 barmode="group", labels={"machine_id": "Machine",
                 "Percentage": "Percentage (%)"})
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    fig.update_layout(legend_title_text="", uirevision=key)
    st.plotly_chart(fig, use_container_width=True, key=key)


def show_alert_summary(summary):
    cols = st.columns(4)
    for col, label, field in zip(cols,
        ["Active alerts", "Critical alerts", "Warnings", "Resolved alerts"],
        ["active_alerts", "critical_alerts", "warning_alerts", "resolved_alerts"]):
        col.metric(label, summary.get(field, "N/A"))


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.title("Factory Control Panel")

section = st.sidebar.radio(
    "Operations navigation",
    ["Overview", "Digital Twin", "Live Telemetry", "Industrial Analytics",
     "Machine History", "Alert Centre", "Maintenance"]
)


st.sidebar.caption(
    "Smart Factory Monitoring System"
)

st.sidebar.markdown("### System Configuration")

st.sidebar.write("Machines:", len(twin.layout))

st.sidebar.write("Refresh interval: 2 seconds")

st.sidebar.write("Communication: MQTT")

st.sidebar.write("Backend: FastAPI")

st.sidebar.write("Database: SQLite")

st.sidebar.divider()

st.sidebar.markdown("### Machine Status")

st.sidebar.markdown("🟢 Normal")

st.sidebar.markdown("🟠 Warning")

st.sidebar.markdown("🔴 Critical")

st.sidebar.markdown("⚪ Offline")

st.sidebar.divider()

st.sidebar.caption(
    "Research prototype using simulated "
    "industrial telemetry."
)


# ==========================================
# LIVE FACTORY DASHBOARD
# ==========================================

@st.fragment(run_every="2s")
def live_factory():

    # ======================================
    # FETCH LIVE MACHINE DATA
    # ======================================

    try:

        machines = twin.synchronize()

    except (requests.RequestException, ValueError) as error:

        st.error(
            f"Backend connection failed: {error}"
        )

        st.info(
            "Ensure the FastAPI backend is running "
            "and the simulator is publishing telemetry."
        )

        return

    st.success("Backend API connected")

    if twin.prediction_error:

        st.warning(
            "ML predictions are temporarily unavailable. "
            "Sensor monitoring remains active."
        )

    if not machines:
        st.info("Waiting for machine configuration or telemetry.")
        return

    statuses = [
        get_machine_status(machine)
        for machine in machines
    ]

    # ======================================
    # MACHINE STATUS OVERVIEW
    # ======================================

    cols = st.columns(5)

    cols[0].metric(
        "Total Machines",
        len(machines)
    )

    cols[1].metric(
        "🟢 Normal",
        statuses.count("NORMAL")
    )

    cols[2].metric(
        "🟠 Warning",
        statuses.count("WARNING")
    )

    cols[3].metric(
        "🔴 Critical",
        statuses.count("CRITICAL")
    )

    cols[4].metric(
        "⚪ Offline",
        statuses.count("OFFLINE")
    )

    if statuses.count("OFFLINE") > 0:

        st.warning(
            "One or more machines are not "
            "reporting recent telemetry."
        )

    # ======================================
    # DASHBOARD TABS
    # ======================================

    # ======================================
    # TAB 1: DIGITAL TWIN
    # ======================================

    if section == "Digital Twin":

        st.plotly_chart(

            create_factory_figure(machines),

            use_container_width=True,

            key="factory_twin"
        )

        st.caption(
            "Rotate, zoom or hover over machines "
            "to inspect their current condition."
        )

    # ======================================
    # TAB 2: LIVE TELEMETRY
    # ======================================

    if section == "Live Telemetry":

        st.subheader("Live Machine Telemetry")

        rows = []

        for machine in machines:

            status = get_machine_status(machine)

            risk = machine.get("failure_risk")

            if (
                status == "OFFLINE"
                or not machine.get(
                    "prediction_available", False
                )
            ):

                risk = None

            rows.append({

                "Machine":
                    machine["machine_id"],

                "Name":
                    machine["machine_name"],

                "Temperature (°C)":
                    machine.get("temperature"),

                "Vibration (mm/s)":
                    machine.get("vibration"),

                "RPM":
                    machine.get("rpm"),

                "Power (kW)":
                    machine.get("power_kw"),

                "Degradation (%)":
                    round(
                        machine["degradation"] * 100,
                        2
                    )
                    if machine.get("degradation")
                    is not None else None,

                "Risk Score (%)":
                    risk,

                "Fault":
                    machine.get("fault"),

                "Telemetry Age (s)":
                    machine.get(
                        "telemetry_age_seconds"
                    ),

                "Status":
                    status
            })

        telemetry_df = pd.DataFrame(rows)

        st.dataframe(

            telemetry_df,

            use_container_width=True,

            hide_index=True
        )

        st.caption(
            "Offline machines may display their "
            "last recorded sensor values."
        )

        st.download_button(

            label="Download Telemetry CSV",

            data=telemetry_df.to_csv(
                index=False
            ).encode("utf-8"),

            file_name="factory_telemetry.csv",

            mime="text/csv",

            key="telemetry_download"
        )

        st.download_button("Download Telemetry JSON", telemetry_df.to_json(orient="records", date_format="iso"), "factory_telemetry.json", "application/json", key="telemetry_json")

        # ==================================
        # INDIVIDUAL MACHINE MONITORING
        # ==================================

        st.divider()

        st.subheader("Individual Machine Monitoring")

        machine_map = {
            machine["machine_id"]: machine
            for machine in machines
        }

        selected_id = st.selectbox(

            "Select Machine",

            options=list(machine_map),

            format_func=lambda mid: (
                f"{mid} — "
                f"{machine_map[mid]['machine_name']}"
            ),

            key="selected_live_machine"
        )

        selected = machine_map[selected_id]

        selected_status = get_machine_status(
            selected
        )

        st.markdown(
            f"### {selected['machine_name']}"
        )

        st.write(
            "Machine status:",
            selected_status
        )

        if selected_status == "OFFLINE":

            st.warning(
                "Displaying last known readings."
            )

        sensor_cols = st.columns(4)

        sensor_cols[0].metric(

            "Temperature (°C)",

            format_number(
                selected.get("temperature")
            )
        )

        sensor_cols[1].metric(

            "Vibration (mm/s)",

            format_number(
                selected.get("vibration")
            )
        )

        sensor_cols[2].metric(

            "RPM",

            format_number(
                selected.get("rpm"), 0
            )
        )

        sensor_cols[3].metric(

            "Power (kW)",

            format_number(
                selected.get("power_kw")
            )
        )

        ml_cols = st.columns(3)

        selected_risk = selected.get(
            "failure_risk"
        )

        prediction_available = (
            selected_status != "OFFLINE"
            and selected.get(
                "prediction_available", False
            )
        )

        ml_cols[0].metric(

            "Future Risk Score",

            format_percentage(selected_risk)
            if prediction_available else "N/A"
        )

        ml_cols[1].metric(

            "Risk Level",

            selected.get("risk_level", "N/A")
            if prediction_available else "N/A"
        )

        anomaly = selected.get("is_anomaly")

        ml_cols[2].metric(

            "Anomaly Detection",

            (
                "Detected"
                if anomaly else "Not Detected"
            )
            if prediction_available
            and anomaly is not None
            else "N/A"
        )

        if (
            prediction_available
            and selected.get("risk_applicable")
            is False
        ):

            st.info(
                "Machine is already critical. "
                "Future-risk prediction is not applicable."
            )

        st.caption(
            "ML risk scores are derived from "
            "synthetic training data."
        )

    # ======================================
    # TAB 3: INDUSTRIAL ANALYTICS
    # ======================================

    if section == "Industrial Analytics":

        st.subheader("Industrial Analytics")

        try:

            analytics = twin.fetch(
                "/analytics/factory"
            )

        except (requests.RequestException, ValueError) as error:

            st.error(
                f"Analytics unavailable: {error}"
            )

            analytics = None

        if analytics and analytics.get("machines"):

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(

                "Average Machine Health",

                format_percentage(
                    analytics.get("average_health")
                )
            )

            c2.metric(

                "Average OEE",

                format_percentage(
                    analytics.get("average_oee")
                )
            )

            c3.metric(

                "Energy Consumption",

                f"{analytics['total_energy_kwh']:.4f} kWh"
            )

            c4.metric(

                "Simulated Work Units",

                analytics["total_work_units"]
            )

            st.caption(
                "Historical analytics: up to the latest "
                "1,800 production readings per machine. "
                "Average OEE is the mean of available machine OEE values."
            )

            analytics_df = pd.DataFrame(
                analytics["machines"]
            )

            st.subheader("Machine Performance")

            show_performance_chart(analytics["machines"], "analytics_performance")

            st.subheader("Production Analytics")

            st.dataframe(

                analytics_df,

                use_container_width=True,

                hide_index=True
            )

            st.download_button(

                label="Download Analytics CSV",

                data=analytics_df.to_csv(
                    index=False
                ).encode("utf-8"),

                file_name="factory_analytics.csv",

                mime="text/csv",

                key="analytics_download"
            )

            st.download_button("Download Analytics JSON", analytics_df.to_json(orient="records", date_format="iso"), "factory_analytics.json", "application/json", key="analytics_json")

        elif analytics is not None:

            st.info(
                "Waiting for production data."
            )

    # ======================================
    # TAB 4: MACHINE HISTORY
    # ======================================

    if section == "Machine History":

        st.subheader("Historical Sensor Monitoring")

        machine_names = {

            machine["machine_id"]:
                machine["machine_name"]

            for machine in machines
        }

        history_machine = st.selectbox(

            "Select Machine",

            options=list(machine_names),

            format_func=lambda mid: (
                f"{mid} — {machine_names[mid]}"
            ),

            key="history_machine"
        )

        history_limit = st.select_slider(

            "Number of historical readings",

            options=[50, 100, 200, 500, 1000],

            value=100,

            key="history_limit"
        )

        try:

            history = twin.fetch(

                f"/machines/{history_machine}/history"
                f"?limit={history_limit}"
            )

        except (requests.RequestException, ValueError) as error:

            st.error(
                f"History unavailable: {error}"
            )

            history = []

        if history:

            history_df = pd.DataFrame(history)

            history_df["timestamp"] = pd.to_datetime(

                history_df["timestamp"],

                errors="coerce",

                utc=True
            )

            history_df = history_df.dropna(
                subset=["timestamp"]
            ).sort_values("timestamp")

            if history_df.empty:
                st.info("No valid historical timestamps available.")
                return

            chart_df = history_df.set_index(
                "timestamp"
            )

            chart_col1, chart_col2 = st.columns(2)

            with chart_col1:

                st.markdown("#### Temperature (°C)")

                st.line_chart(
                    chart_df["temperature"]
                )

                st.markdown("#### RPM")

                st.line_chart(
                    chart_df["rpm"]
                )

            with chart_col2:

                st.markdown("#### Vibration (mm/s)")

                st.line_chart(
                    chart_df["vibration"]
                )

                st.markdown("#### Power (kW)")

                st.line_chart(
                    chart_df["power_kw"]
                )

            st.download_button(

                label="Download Machine History",

                data=history_df.to_csv(
                    index=False
                ).encode("utf-8"),

                file_name=(
                    f"{history_machine}_history.csv"
                ),

                mime="text/csv",

                key="history_download"
            )

            st.download_button("Download History JSON", history_df.to_json(orient="records", date_format="iso"), f"{history_machine}_history.json", "application/json", key="history_json")

        else:

            st.info(
                "No historical readings available."
            )


    # ======================================
    # FACTORY OPERATIONS OVERVIEW
    # ======================================
    if section == "Overview":
        st.subheader("Factory Operations Centre")
        analytics = fetch_section("/analytics/factory")
        summary = fetch_section("/alerts/summary")
        if analytics is not None:
            cols = st.columns(4)
            cols[0].metric("Average health", format_percentage(analytics.get("average_health")))
            cols[1].metric("Average OEE", format_percentage(analytics.get("average_oee")))
            cols[2].metric("Energy (kWh)", format_number(analytics.get("total_energy_kwh"), 4))
            cols[3].metric("Simulated work units", analytics.get("total_work_units", 0))
            st.caption("Analytics cover up to 1,800 production readings per machine; OEE is the mean of machine OEE values.")
        left, right = st.columns([2, 1])
        with left:
            st.plotly_chart(create_factory_figure(machines), use_container_width=True, key="overview_twin")
        with right:
            st.markdown("#### Active alert overview")
            if summary is not None:
                st.metric("Active", summary.get("active_alerts", 0))
                st.metric("Critical", summary.get("critical_alerts", 0))
                st.metric("Affected machines", summary.get("affected_machines", 0))
            active = fetch_section("/alerts?status=ACTIVE&limit=1000")
            if active is not None:
                active.sort(key=lambda a: (a.get("severity") != "CRITICAL", -a.get("id", 0)))
                if not active:
                    st.info("No active alerts recorded.")
                for alert in active[:4]:
                    message = f"{alert['machine_id']} | {alert['message']}"
                    if alert["severity"] == "CRITICAL":
                        st.error(message)
                    else:
                        st.warning(message)
        if analytics and analytics.get("machines"):
            st.subheader("Machine health and OEE")
            show_performance_chart(analytics["machines"], "overview_performance")

    # ======================================
    # INTELLIGENT ALERT CENTRE
    # ======================================
    if section == "Alert Centre":
        st.subheader("Intelligent Alert Centre")
        summary = fetch_section("/alerts/summary")
        if summary is not None:
            show_alert_summary(summary)
        c1, c2, c3 = st.columns(3)
        status = c1.selectbox("Alert status", ["ACTIVE", "RESOLVED", "ALL"], key="alert_status")
        severity = c2.selectbox("Severity", ["ALL", "CRITICAL", "WARNING"], key="alert_severity")
        machine_id = c3.selectbox("Machine", ["ALL"] + [m["machine_id"] for m in machines], key="alert_machine")
        params = {"limit": 1000}
        for field, value in [("status", status), ("severity", severity), ("machine_id", machine_id)]:
            if value != "ALL":
                params[field] = value
        alerts = fetch_section("/alerts?" + urlencode(params))
        if alerts is not None:
            st.caption("Showing up to 1,000 matching records. Active alerts require fresh telemetry to resolve. Severity reflects the last recorded alert state.")
            if not alerts:
                st.info("No alerts match these filters.")
            else:
                alerts.sort(key=lambda a: (a.get("status") != "ACTIVE", a.get("severity") != "CRITICAL", -a.get("id", 0)))
                columns = ["machine_id", "machine_name", "severity", "alert_type", "status", "message", "recommendation", "source", "occurrences", "created_at", "last_seen", "resolved_at"]
                st.dataframe(pd.DataFrame(alerts).reindex(columns=columns), use_container_width=True, hide_index=True)
                export_reports(alerts, "factory_alerts")

    # ======================================
    # MAINTENANCE RECOMMENDATIONS
    # ======================================
    if section == "Maintenance":
        st.subheader("Prioritized Maintenance Recommendations")
        st.caption("Recommendations are generated from simulated faults, sensor thresholds and ML predictions; they are not validated industrial diagnoses.")
        recommendations = fetch_section("/maintenance/recommendations")
        if recommendations is not None:
            if not recommendations:
                st.info("No active maintenance recommendations recorded.")
            else:
                offline = {m["machine_id"] for m in machines if get_machine_status(m) == "OFFLINE"}
                for machine in recommendations:
                    with st.container(border=True):
                        st.markdown(f"**{machine['machine_id']} — {machine['machine_name']}**")
                        priority = f"{machine['priority']} priority | {machine['active_alerts']} active alerts"
                        if machine["priority"] == "CRITICAL":
                            st.error(priority)
                        else:
                            st.warning(priority)
                        if machine["machine_id"] in offline:
                            st.caption("Machine offline — recommendations may reflect earlier readings.")
                        for recommendation in machine["recommendations"]:
                            st.write("• " + recommendation)
                export_reports(recommendations, "maintenance_recommendations")


# ==========================================
# START LIVE DASHBOARD
# ==========================================

live_factory()
