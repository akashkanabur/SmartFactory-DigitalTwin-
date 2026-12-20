
import math

from html import escape

import plotly.graph_objects as go


# ==========================================
# MACHINE STATUS COLORS
# ==========================================

COLORS = {
    "NORMAL": "#22c55e",
    "WARNING": "#f59e0b",
    "CRITICAL": "#ef4444",
    "OFFLINE": "#64748b"
}


# ==========================================
# MACHINE STATUS CLASSIFICATION
# ==========================================

def get_machine_status(machine):

    # Priority 1: Offline machine.

    if (
        machine.get("is_online") is False
        or machine.get("status") == "OFFLINE"
        or machine.get("temperature") is None
    ):

        return "OFFLINE"

    status = machine.get("status")

    telemetry_status = machine.get(
        "telemetry_status"
    )

    alert_severity = machine.get(
        "alert_severity"
    )

    prediction_available = machine.get(
        "prediction_available",
        True
    )

    risk_level = (
        machine.get("risk_level")
        if prediction_available
        else None
    )

    is_anomaly = (
        machine.get("is_anomaly", False)
        if prediction_available
        else False
    )

    # Priority 2: Critical condition.

    if (
        status == "CRITICAL"
        or telemetry_status == "CRITICAL"
        or alert_severity == "CRITICAL"
        or risk_level == "HIGH"
    ):

        return "CRITICAL"

    # Priority 3: Warning condition.

    if (
        status == "WARNING"
        or telemetry_status == "WARNING"
        or alert_severity == "WARNING"
        or risk_level == "MEDIUM"
        or is_anomaly
    ):

        return "WARNING"

    # Priority 4: Normal condition.

    return "NORMAL"


# ==========================================
# FORMAT TELEMETRY VALUES
# ==========================================

def format_value(value, unit="", decimals=2):

    if value is None:

        return "N/A"

    if isinstance(value, bool):

        return "Yes" if value else "No"

    if isinstance(value, (int, float)):

        if not math.isfinite(value):

            return "N/A"

        return (
            f"{value:.{decimals}f} {unit}"
        ).strip()

    return escape(str(value))


# ==========================================
# FORMAT MACHINE LEARNING INFORMATION
# ==========================================

def format_risk(machine, status):

    if status == "OFFLINE":

        return "N/A (offline)"

    if not machine.get(
        "prediction_available",
        "failure_risk" in machine
    ):

        return "Unavailable"

    if machine.get("risk_applicable") is False:

        return "Already critical"

    return format_value(
        machine.get("failure_risk"),
        "%"
    )


# ==========================================
# MACHINE HOVER INFORMATION
# ==========================================

def create_hover_text(machine):

    status = get_machine_status(machine)

    machine_name = escape(
        str(machine.get("machine_name", "Unknown"))
    )

    machine_id = escape(
        str(machine.get("machine_id", "Unknown"))
    )

    temperature = format_value(
        machine.get("temperature"),
        "°C"
    )

    vibration = format_value(
        machine.get("vibration"),
        "mm/s"
    )

    rpm = format_value(
        machine.get("rpm"),
        decimals=0
    )

    power = format_value(
        machine.get("power_kw"),
        "kW"
    )

    age = format_value(
        machine.get("telemetry_age_seconds"),
        "sec"
    )

    degradation_value = machine.get(
        "degradation"
    )

    degradation = format_value(
        degradation_value * 100
        if degradation_value is not None
        else None,
        "%"
    )

    risk = format_risk(machine, status)

    telemetry_status = escape(
        str(
            machine.get("telemetry_status")
            or "Unavailable"
        )
    )

    fault = escape(
        str(machine.get("fault") or "None")
    )

    risk_level = (
        machine.get("risk_level") or "N/A"
        if machine.get("prediction_available")
        and status != "OFFLINE"
        else "Unavailable"
    )

    hover_text = (
        f"<b>{machine_name}</b><br>"
        f"ID: {machine_id}<br>"
        f"Twin status: {status}<br>"
        f"Telemetry status: {telemetry_status}<br>"
        f"Telemetry age: {age}<br>"
    )

    if status == "OFFLINE":

        hover_text += (
            "<br><b>Last known readings — not live</b><br>"
        )

    # Sensor telemetry.

    hover_text += (
        "<br><b>Sensor Telemetry</b><br>"
        f"Temperature: {temperature}<br>"
        f"Vibration: {vibration}<br>"
        f"RPM: {rpm}<br>"
        f"Power: {power}<br>"
        f"Degradation: {degradation}<br>"
        f"Fault: {fault}<br>"
    )

    # Machine intelligence.

    hover_text += (
        "<br><b>Machine Intelligence</b><br>"
        f"Risk score: {risk}<br>"
        f"Risk level: {escape(str(risk_level))}<br>"
    )

    if (
        machine.get("prediction_available")
        and status != "OFFLINE"
    ):

        anomaly = (
            "Detected"
            if machine.get("is_anomaly")
            else "Not detected"
        )

        hover_text += (
            f"ML anomaly: {anomaly}<br>"
        )

    # Alert intelligence.

    hover_text += (
        "<br><b>Alert Intelligence</b><br>"
    )

    if machine.get("alerts_available", False):

        alert_count = machine.get(
            "active_alert_count", 0
        )

        alert_severity = escape(
            str(
                machine.get("alert_severity")
                or "NONE"
            )
        )

        hover_text += (
            f"Active alerts: {alert_count}<br>"
            f"Highest severity: {alert_severity}<br>"
        )

        if status == "OFFLINE":

            hover_text += (
                "Stored alerts may not reflect "
                "current machine condition.<br>"
            )

        alerts = machine.get(
            "active_alerts", []
        ) or []

        # Limit displayed alerts to avoid
        # excessively large hover panels.

        for alert in alerts[:3]:

            alert_type = escape(
                str(
                    alert.get(
                        "alert_type",
                        "Unknown"
                    )
                ).replace("_", " ").title()
            )

            severity = escape(
                str(alert.get("severity", ""))
            )

            hover_text += (
                f"• {alert_type} ({severity})<br>"
            )

        if len(alerts) > 3:

            hover_text += (
                f"+ {len(alerts) - 3} more alerts<br>"
            )

    else:

        hover_text += (
            "Alert information unavailable<br>"
        )

    # Maintenance recommendations.

    recommendations = machine.get(
        "maintenance_recommendations", []
    ) or []

    if recommendations:

        hover_text += (
            "<br><b>Maintenance Recommendations</b><br>"
        )

        for recommendation in recommendations[:2]:

            hover_text += (
                f"• {escape(str(recommendation))}<br>"
            )

    # Production telemetry.

    if (machine.get("planned_seconds") or 0) > 0:

        total = machine.get("total_units") or 0

        good = machine.get("good_units") or 0

        rejected = max(0, total - good)

        energy = format_value(
            machine.get("energy_kwh"),
            "kWh",
            decimals=6
        )

        hover_text += (
            "<br><b>Latest Production Interval</b><br>"
            f"Total units: {total}<br>"
            f"Good units: {good}<br>"
            f"Rejected units: {rejected}<br>"
            f"Energy: {energy}<br>"
        )

    return hover_text


# ==========================================
# CREATE 3D MACHINE GEOMETRY
# ==========================================

def create_machine_mesh(machine):

    x = machine["x"]
    y = machine["y"]
    z = machine["z"]

    length = machine["length"]
    width = machine["width"]
    height = machine["height"]

    vertices_x = [
        x,
        x + length,
        x + length,
        x,
        x,
        x + length,
        x + length,
        x
    ]

    vertices_y = [
        y,
        y,
        y + width,
        y + width,
        y,
        y,
        y + width,
        y + width
    ]

    vertices_z = [
        z,
        z,
        z,
        z,
        z + height,
        z + height,
        z + height,
        z + height
    ]

    # Twelve triangles forming six complete
    # cuboid faces with consistent orientation.

    triangles = [

        # Bottom face
        (0, 2, 1),
        (0, 3, 2),

        # Top face
        (4, 5, 6),
        (4, 6, 7),

        # Front face
        (0, 1, 5),
        (0, 5, 4),

        # Right face
        (1, 2, 6),
        (1, 6, 5),

        # Back face
        (2, 3, 7),
        (2, 7, 6),

        # Left face
        (3, 0, 4),
        (3, 4, 7)
    ]

    status = get_machine_status(machine)

    hover_text = create_hover_text(machine)

    return go.Mesh3d(

        x=vertices_x,
        y=vertices_y,
        z=vertices_z,

        i=[triangle[0] for triangle in triangles],

        j=[triangle[1] for triangle in triangles],

        k=[triangle[2] for triangle in triangles],

        color=COLORS[status],

        opacity=(
            0.55
            if status == "OFFLINE"
            else 0.95
        ),

        name=machine["machine_name"],

        uid=f"machine-{machine['machine_id']}",

        text=[hover_text] * 8,

        hovertemplate="%{text}<extra></extra>",

        showlegend=False,

        flatshading=True,

        lighting=dict(
            ambient=0.65,
            diffuse=0.8,
            specular=0.25,
            roughness=0.6,
            fresnel=0.1
        ),

        lightposition=dict(
            x=100,
            y=100,
            z=150
        )
    )


# ==========================================
# CREATE MACHINE OUTLINE
# ==========================================

def create_machine_outline(machine):

    x = machine["x"]
    y = machine["y"]
    z = machine["z"]

    length = machine["length"]
    width = machine["width"]
    height = machine["height"]

    vertices = [

        (x, y, z),

        (x + length, y, z),

        (x + length, y + width, z),

        (x, y + width, z),

        (x, y, z + height),

        (x + length, y, z + height),

        (x + length, y + width, z + height),

        (x, y + width, z + height)
    ]

    edges = [

        (0, 1), (1, 2),

        (2, 3), (3, 0),

        (4, 5), (5, 6),

        (6, 7), (7, 4),

        (0, 4), (1, 5),

        (2, 6), (3, 7)
    ]

    xs = []
    ys = []
    zs = []

    for start, end in edges:

        xs.extend([
            vertices[start][0],
            vertices[end][0],
            None
        ])

        ys.extend([
            vertices[start][1],
            vertices[end][1],
            None
        ])

        zs.extend([
            vertices[start][2],
            vertices[end][2],
            None
        ])

    return go.Scatter3d(

        x=xs,
        y=ys,
        z=zs,

        mode="lines",

        line=dict(
            color="#cbd5e1",
            width=2
        ),

        opacity=0.45,

        uid=f"outline-{machine['machine_id']}",

        hoverinfo="skip",

        showlegend=False
    )


# ==========================================
# CREATE MACHINE LABEL
# ==========================================

def create_machine_label(machine):

    status = get_machine_status(machine)

    machine_id = escape(
        str(machine["machine_id"])
    )

    machine_name = escape(
        str(machine["machine_name"])
    )

    return go.Scatter3d(

        x=[
            machine["x"]
            + machine["length"] / 2
        ],

        y=[
            machine["y"]
            + machine["width"] / 2
        ],

        z=[
            machine["z"]
            + machine["height"]
            + 0.4
        ],

        mode="text",

        text=[
            f"{machine_id}<br>"
            f"{machine_name}<br>"
            f"{status}"
        ],

        textfont=dict(
            size=11,
            color=COLORS[status]
        ),

        uid=f"label-{machine['machine_id']}",

        showlegend=False,

        hoverinfo="skip"
    )


# ==========================================
# CREATE MACHINE STATUS LEGEND
# ==========================================

def add_status_legend(fig):

    for status, color in COLORS.items():

        fig.add_trace(

            go.Scatter3d(

                x=[None],
                y=[None],
                z=[None],

                mode="markers",

                marker=dict(
                    size=9,
                    color=color,
                    symbol="square"
                ),

                name=status,

                uid=f"legend-{status}",

                showlegend=True,

                hoverinfo="skip"
            )
        )


# ==========================================
# CALCULATE FACTORY DIMENSIONS
# ==========================================

def calculate_factory_bounds(machines):

    min_x = min(
        [0] + [
            machine["x"]
            for machine in machines
        ]
    )

    min_y = min(
        [0] + [
            machine["y"]
            for machine in machines
        ]
    )

    min_z = min(
        [-0.1] + [
            machine["z"] - 0.1
            for machine in machines
        ]
    )

    max_x = max(
        [12] + [
            machine["x"]
            + machine["length"]
            + 1
            for machine in machines
        ]
    )

    max_y = max(
        [9] + [
            machine["y"]
            + machine["width"]
            + 1
            for machine in machines
        ]
    )

    max_z = max(
        [5] + [
            machine["z"]
            + machine["height"]
            + 1
            for machine in machines
        ]
    )

    return (
        min_x,
        max_x,
        min_y,
        max_y,
        min_z,
        max_z
    )


# ==========================================
# CREATE COMPLETE FACTORY FIGURE
# ==========================================

def create_factory_figure(machines):

    fig = go.Figure()

    machines = list(machines)

    (
        min_x,
        max_x,
        min_y,
        max_y,
        min_z,
        max_z
    ) = calculate_factory_bounds(machines)

    floor_z = min(
        [0] + [
            machine["z"]
            for machine in machines
        ]
    ) - 0.05

    # ======================================
    # FACTORY FLOOR
    # ======================================

    fig.add_trace(

        go.Mesh3d(

            x=[
                min_x,
                max_x,
                max_x,
                min_x
            ],

            y=[
                min_y,
                min_y,
                max_y,
                max_y
            ],

            z=[floor_z] * 4,

            i=[0, 0],

            j=[1, 2],

            k=[2, 3],

            color="#334155",

            opacity=0.8,

            hoverinfo="skip",

            showlegend=False,

            uid="factory-floor",

            name="Factory Floor"
        )
    )

    # ======================================
    # MACHINE GEOMETRY AND LABELS
    # ======================================

    for machine in machines:

        fig.add_trace(
            create_machine_mesh(machine)
        )

        fig.add_trace(
            create_machine_outline(machine)
        )

        fig.add_trace(
            create_machine_label(machine)
        )

    add_status_legend(fig)

    # ======================================
    # FACTORY STATUS SUMMARY
    # ======================================

    statuses = [
        get_machine_status(machine)
        for machine in machines
    ]

    normal_count = statuses.count("NORMAL")

    warning_count = statuses.count("WARNING")

    critical_count = statuses.count("CRITICAL")

    offline_count = statuses.count("OFFLINE")

    summary = (
        f"Normal: {normal_count} | "
        f"Warning: {warning_count} | "
        f"Critical: {critical_count} | "
        f"Offline: {offline_count}"
    )

    # ======================================
    # FACTORY LAYOUT CONFIGURATION
    # ======================================

    fig.update_layout(

        title=dict(
            text=(
                "Smart Factory — 3D Digital Twin"
                f"<br><sup>{summary}</sup>"
            ),
            x=0.5,
            xanchor="center"
        ),

        template="plotly_dark",

        height=650,

        paper_bgcolor="#0f172a",

        plot_bgcolor="#0f172a",

        margin=dict(
            l=0,
            r=0,
            b=0,
            t=100
        ),

        uirevision="factory-view",

        hoverlabel=dict(
            bgcolor="#1e293b",
            bordercolor="#475569",
            font=dict(
                size=12,
                color="#f8fafc"
            ),
            align="left"
        ),

        legend=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=1.02,
            yanchor="bottom",
            itemclick=False,
            itemdoubleclick=False
        ),

        scene=dict(

            uirevision="factory-camera",

            bgcolor="#0f172a",

            xaxis=dict(
                title="X (m)",
                range=[min_x, max_x],
                backgroundcolor="#0f172a",
                gridcolor="#334155",
                showbackground=True
            ),

            yaxis=dict(
                title="Y (m)",
                range=[min_y, max_y],
                backgroundcolor="#0f172a",
                gridcolor="#334155",
                showbackground=True
            ),

            zaxis=dict(
                title="Z (m)",
                range=[min_z, max_z],
                backgroundcolor="#0f172a",
                gridcolor="#334155",
                showbackground=True
            ),

            aspectmode="data",

            dragmode="orbit",

            camera=dict(
                eye=dict(
                    x=1.6,
                    y=1.6,
                    z=1.3
                )
            )
        )
    )

    return fig
