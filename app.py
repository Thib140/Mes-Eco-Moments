"""Maquette de dashboard pour l'expérimentation effacement carbone (55 clients)."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(
    page_title="Analyse Mes Eco-Moments",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------- Charte graphique -----------------------------
BRAND_PRIMARY = "#0B6E4F"
BRAND_SECONDARY = "#2563EB"
BRAND_ACCENT = "#F59E0B"
TEXT_DARK = "#1E293B"
TEXT_MUTED = "#64748B"
GRID_COLOR = "#EEF2F6"
BORDER_COLOR = "#E2E8F0"

PERIOD_LABELS = {"avant_kwh": "Avant", "pendant_kwh": "Pendant", "apres_kwh": "Après"}
PERIOD_COLORS = {"Avant": "#94A3B8", "Pendant": BRAND_PRIMARY, "Après": BRAND_SECONDARY}
PROFILE_COLORS = {"HP/HC": BRAND_PRIMARY, "EV": BRAND_SECONDARY, "Tarif fixe": BRAND_ACCENT}

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', sans-serif;
    }}

    .block-container {{
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }}

    /* Bandeau d'en-tête */
    .dashboard-header {{
        background: linear-gradient(90deg, {BRAND_PRIMARY} 0%, #14918A 100%);
        padding: 1.6rem 2rem;
        border-radius: 14px;
        color: white;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 14px rgba(11, 110, 79, 0.18);
    }}
    .dashboard-header h1 {{
        margin: 0;
        font-size: 1.7rem;
        font-weight: 700;
        color: white;
    }}
    .dashboard-header p {{
        margin: 0.35rem 0 0 0;
        font-size: 0.95rem;
        color: rgba(255,255,255,0.88);
    }}

    /* Cartes KPI (st.metric) */
    [data-testid="stMetric"] {{
        background-color: #FFFFFF;
        border: 1px solid {BORDER_COLOR};
        border-radius: 12px;
        padding: 1rem 1.2rem;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    }}
    [data-testid="stMetricLabel"] {{
        font-weight: 600;
        color: {TEXT_MUTED};
    }}
    [data-testid="stMetricValue"] {{
        color: {TEXT_DARK};
        font-weight: 700;
    }}

    /* Titres de section */
    h2, h3 {{
        color: {TEXT_DARK};
        font-weight: 700;
    }}
    h3 {{
        margin-top: 0.5rem;
        padding-bottom: 0.4rem;
        border-bottom: 2px solid {GRID_COLOR};
    }}

    /* Barre latérale */
    [data-testid="stSidebar"] {{
        background-color: #F4F8F7;
        border-right: 1px solid {BORDER_COLOR};
    }}
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {{
        color: {BRAND_PRIMARY};
        border-bottom: none;
    }}

    /* Footer discret */
    .dashboard-footer {{
        margin-top: 2rem;
        padding-top: 0.8rem;
        border-top: 1px solid {GRID_COLOR};
        font-size: 0.8rem;
        color: {TEXT_MUTED};
        text-align: center;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


def style_fig(fig, title=None, height=380):
    """Applique une mise en forme cohérente aux graphiques Plotly."""
    fig.update_layout(
        font=dict(family="Inter, sans-serif", size=13, color=TEXT_DARK),
        plot_bgcolor="white",
        paper_bgcolor="white",
        title=dict(text=title, font=dict(size=15, family="Inter, sans-serif", color=TEXT_DARK), x=0)
        if title
        else None,
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        height=height,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None),
        hoverlabel=dict(bgcolor="white", font_size=12, font_family="Inter, sans-serif"),
    )
    fig.update_xaxes(showgrid=False, linecolor=BORDER_COLOR, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor=GRID_COLOR, zeroline=False)
    return fig


@st.cache_data
def load_data():
    clients = pd.read_csv(DATA_DIR / "clients.csv")
    slots = pd.read_csv(DATA_DIR / "slots.csv", parse_dates=["start", "end"])
    slots["date"] = pd.to_datetime(slots["date"]).dt.date
    consumption = pd.read_csv(DATA_DIR / "consumption.csv", parse_dates=["datetime"])
    slot_metrics = pd.read_csv(DATA_DIR / "slot_metrics.csv", parse_dates=["date"])

    consumption_p = consumption.merge(clients[["client_id", "profile"]], on="client_id")
    consumption_p["hour"] = consumption_p["datetime"].dt.hour
    consumption_p["date_only"] = consumption_p["datetime"].dt.date
    consumption_p["dow"] = consumption_p["datetime"].dt.dayofweek
    consumption_p["is_weekend"] = consumption_p["dow"] >= 5

    slots["start_hour"] = slots["start"].dt.hour
    slots["duration_h"] = (slots["end"] - slots["start"]).dt.total_seconds() / 3600
    slots["time_bucket"] = slots["start_hour"].apply(slot_time_bucket)
    slots["slot_label"] = slots.apply(lambda s: f"{s['date']} ({s['start']:%Hh}–{s['end']:%Hh})", axis=1)

    slot_metrics = slot_metrics.merge(
        slots[["slot_id", "time_bucket", "slot_label", "duration_h"]], on="slot_id"
    )
    slot_metrics["energie_deplacee_kwh"] = slot_metrics["delta_kwh"] * slot_metrics["duration_h"]

    return clients, slots, consumption, consumption_p, slot_metrics


def slot_time_bucket(start_hour):
    """Regroupe les créneaux selon leur horaire de démarrage."""
    if start_hour < 12:
        return "Matin (9h-12h)"
    if start_hour < 14:
        return "Mi-journée (12h-14h)"
    return "Après-midi (14h-17h)"


if not (DATA_DIR / "clients.csv").exists():
    st.error("Données introuvables. Lancez d'abord : `python data_generator.py`")
    st.stop()

clients, slots, consumption, consumption_p, slot_metrics = load_data()
all_profiles = sorted(clients.profile.unique())
slot_dates = set(slots["date"])
slot_dows = set(pd.to_datetime(list(slot_dates)).dayofweek) if slot_dates else set()

# ----------------------------- Sidebar --------------------------------------
st.sidebar.markdown("## ⚡ Mes Eco-Moments")
st.sidebar.caption("Expérimentation créneaux gratuits — 55 clients")
st.sidebar.divider()
st.sidebar.markdown("### Filtres")

view = st.sidebar.radio("Vue", ["Portefeuille", "Client"])

if view == "Portefeuille":
    profiles_sel = st.sidebar.multiselect("Profil(s)", all_profiles, default=all_profiles)
    title_suffix = f"Profils : {', '.join(profiles_sel) if profiles_sel else 'aucun'}"
else:
    client_id = st.sidebar.selectbox("ID Client", sorted(clients.client_id))
    title_suffix = f"Client {client_id}"

st.sidebar.divider()
st.sidebar.caption("Données fictives générées pour les besoins de la maquette.")

# ----------------------------- Header ----------------------------------------
st.markdown(
    f"""
    <div class="dashboard-header">
        <h1>⚡ Analyse Mes Eco-Moments</h1>
        <p>Créneaux gratuits de 4h lors des périodes de réseau peu carboné &nbsp;·&nbsp; {title_suffix}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# Vue Portefeuille
# =============================================================================
if view == "Portefeuille":
    if not profiles_sel:
        st.warning("Sélectionnez au moins un profil.")
        st.stop()

    cp = consumption_p[consumption_p.profile.isin(profiles_sel)]
    sm = slot_metrics[slot_metrics.profile.isin(profiles_sel)]

    # ----------------------------- KPIs -----------------------------------
    total_kwh = cp.conso_kwh.sum()
    n_clients = cp.client_id.nunique()
    n_slots = sm.slot_id.nunique()
    avg_delta = sm.delta_pct.mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🔌 Consommation totale", f"{total_kwh / 1000:.1f} MWh")
    c2.metric("👥 Clients", n_clients)
    c3.metric("🗓️ Créneaux analysés", n_slots)
    c4.metric("📈 Variation moyenne pendant créneau", f"{avg_delta:+.1f} %", delta=f"{avg_delta:+.1f} %")

    st.write("")

    # ----------------------------- Charge moyenne + comparaison profils ----
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Courbe de charge moyenne journalière")
        st.caption("Profil moyen sur 24h, semaine vs week-end.")
        load_curve = cp.groupby(["is_weekend", "hour"])["conso_kwh"].mean().reset_index()
        fig_load = go.Figure()
        for is_we, label, color in [(False, "Semaine", BRAND_PRIMARY), (True, "Week-end", BRAND_ACCENT)]:
            sub = load_curve[load_curve.is_weekend == is_we]
            fig_load.add_trace(go.Scatter(
                x=sub["hour"], y=sub["conso_kwh"], name=label, mode="lines+markers",
                line=dict(color=color, width=2.5), marker=dict(size=6),
            ))
        fig_load.update_layout(xaxis_title="Heure de la journée", yaxis_title="Conso moyenne (kWh/h)")
        fig_load.update_xaxes(dtick=2)
        st.plotly_chart(style_fig(fig_load), width="stretch")

    with col_right:
        st.subheader("Comparaison avant / pendant / après par profil")
        profile_df = (
            sm.groupby("profile")[list(PERIOD_LABELS.keys())]
            .mean()
            .reset_index()
            .melt(id_vars="profile", var_name="col", value_name="kWh/h")
        )
        profile_df["Période"] = profile_df["col"].map(PERIOD_LABELS)
        fig_profile = px.bar(
            profile_df, x="profile", y="kWh/h", color="Période", barmode="group",
            color_discrete_map=PERIOD_COLORS, labels={"profile": "Profil"},
        )
        st.plotly_chart(style_fig(fig_profile), width="stretch")

    # ----------------------------- Comparaison par horaire de créneau --------
    st.subheader("Avant / pendant / après selon l'horaire du créneau")
    st.caption(
        "Les créneaux durent tous 4h consécutives, avec un démarrage entre 9h et 16h. "
        "Cette vue compare la réponse selon le moment de la journée où se situe le créneau."
    )
    bucket_order = ["Matin (9h-12h)", "Mi-journée (12h-14h)", "Après-midi (14h-17h)"]
    bucket_df = (
        sm.groupby("time_bucket")[list(PERIOD_LABELS.keys())]
        .mean()
        .reset_index()
        .melt(id_vars="time_bucket", var_name="col", value_name="kWh/h")
    )
    bucket_df["Période"] = bucket_df["col"].map(PERIOD_LABELS)
    fig_bucket = px.bar(
        bucket_df, x="time_bucket", y="kWh/h", color="Période", barmode="group",
        color_discrete_map=PERIOD_COLORS, category_orders={"time_bucket": bucket_order},
        labels={"time_bucket": "Horaire du créneau"},
    )
    st.plotly_chart(style_fig(fig_bucket, height=320), width="stretch")

    # ----------------------------- Classement énergie déplacée ---------------
    st.subheader("Classement des clients par énergie déplacée")
    st.caption(
        "Énergie totale déplacée vers les créneaux gratuits sur l'ensemble de "
        "l'expérimentation (somme des écarts pendant/référence × 4h, en kWh)."
    )
    client_shift = (
        sm.groupby(["client_id", "profile"])["energie_deplacee_kwh"].sum().reset_index()
        .sort_values("energie_deplacee_kwh", ascending=False)
    )
    top_n = st.slider("Nombre de clients affichés", 5, len(client_shift), min(15, len(client_shift)))
    fig_rank = px.bar(
        client_shift.head(top_n).sort_values("energie_deplacee_kwh"),
        x="energie_deplacee_kwh", y="client_id", color="profile", orientation="h",
        color_discrete_map=PROFILE_COLORS,
        labels={"energie_deplacee_kwh": "Énergie déplacée (kWh)", "client_id": "Client", "profile": "Profil"},
    )
    fig_rank.update_layout(yaxis=dict(type="category"))
    st.plotly_chart(style_fig(fig_rank, height=max(320, top_n * 28)), width="stretch")

    # ----------------------------- Distribution -----------------------------
    st.subheader("Variation de consommation par client")
    st.caption(
        "Chaque point représente un client. La variation (%) compare la consommation "
        "pendant le créneau gratuit à la consommation habituelle (moyenne avant/après). "
        "Une valeur positive indique une hausse de consommation pendant le créneau."
    )
    client_delta = sm.groupby(["client_id", "profile"])["delta_pct"].mean().reset_index()
    fig_hist = px.box(
        client_delta, x="profile", y="delta_pct", color="profile", points="all",
        color_discrete_map=PROFILE_COLORS,
        labels={"delta_pct": "Variation pendant créneau (%)", "profile": "Profil"},
    )
    fig_hist.add_hline(y=0, line_dash="dash", line_color=TEXT_MUTED, line_width=1)
    fig_hist.update_traces(marker=dict(size=7, opacity=0.7))
    fig_hist.update_layout(showlegend=False)
    st.plotly_chart(style_fig(fig_hist, height=340), width="stretch")

    # ----------------------------- Table par client --------------------------
    st.subheader("Détail par client")
    client_means = sm.groupby("client_id")[list(PERIOD_LABELS.keys())].mean().reset_index()
    table_df = (
        client_delta
        .merge(client_means, on="client_id")
        .merge(client_shift[["client_id", "energie_deplacee_kwh"]], on="client_id")
        .sort_values("energie_deplacee_kwh", ascending=False)
    )
    table_df = table_df.rename(columns={
        "client_id": "Client", "profile": "Profil", "delta_pct": "Variation (%)",
        "avant_kwh": "Avant (kWh/h)", "pendant_kwh": "Pendant (kWh/h)", "apres_kwh": "Après (kWh/h)",
        "energie_deplacee_kwh": "Énergie déplacée (kWh)",
    })
    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Variation (%)": st.column_config.ProgressColumn(
                "Variation (%)",
                format="%.1f %%",
                min_value=float(table_df["Variation (%)"].min()),
                max_value=float(table_df["Variation (%)"].max()),
            ),
            "Avant (kWh/h)": st.column_config.NumberColumn("Avant (kWh/h)", format="%.2f"),
            "Pendant (kWh/h)": st.column_config.NumberColumn("Pendant (kWh/h)", format="%.2f"),
            "Après (kWh/h)": st.column_config.NumberColumn("Après (kWh/h)", format="%.2f"),
            "Énergie déplacée (kWh)": st.column_config.NumberColumn("Énergie déplacée (kWh)", format="%.1f"),
        },
    )

# =============================================================================
# Vue Client
# =============================================================================
else:
    c_info = clients[clients.client_id == client_id].iloc[0]
    c_consumption = consumption_p[consumption_p.client_id == client_id]
    c_metrics = slot_metrics[slot_metrics.client_id == client_id]

    daily_totals = c_consumption.groupby("date_only")["conso_kwh"].sum()
    avg_daily = daily_totals.mean()
    total_period = c_consumption["conso_kwh"].sum()
    avg_delta_client = c_metrics.delta_pct.mean()

    # ----------------------------- KPIs -------------------------------------
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🏷️ Profil", c_info.profile)
    c2.metric("🔋 Consommation journalière moyenne", f"{avg_daily:.1f} kWh/j")
    c3.metric("⚡ Consommation totale (période)", f"{total_period:.0f} kWh")
    c4.metric("📈 Variation moyenne pendant créneau", f"{avg_delta_client:+.1f} %", delta=f"{avg_delta_client:+.1f} %")

    st.write("")

    # ----------------------------- Courbe sur la période ---------------------
    st.subheader("Courbe de consommation sur la période")
    fig_ts = go.Figure()
    fig_ts.add_trace(go.Scatter(
        x=c_consumption["datetime"], y=c_consumption["conso_kwh"],
        name="Consommation horaire", line=dict(color=BRAND_SECONDARY, width=1.3),
    ))
    for _, s in slots.iterrows():
        fig_ts.add_vrect(x0=s["start"], x1=s["end"], fillcolor=BRAND_PRIMARY, opacity=0.12, line_width=0)
    fig_ts.update_layout(yaxis_title="kWh", showlegend=False)
    st.plotly_chart(
        style_fig(fig_ts, title="Consommation horaire (zones vertes = créneaux gratuits)", height=340),
        width="stretch",
    )

    # ----------------------------- Profil journalier + variation créneaux -----
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Courbe de consommation journalière")
        st.caption(
            "Jour avec créneau vs jour comparable (même jour de la semaine, sans créneau)."
        )
        slot_days_profile = (
            c_consumption[c_consumption["date_only"].isin(slot_dates)]
            .groupby("hour")["conso_kwh"].mean().reset_index()
        )
        comparable_mask = (
            (~c_consumption["date_only"].isin(slot_dates))
            & (c_consumption["dow"].isin(slot_dows))
        )
        comparable_profile = c_consumption[comparable_mask].groupby("hour")["conso_kwh"].mean().reset_index()

        fig_profile_day = go.Figure()
        fig_profile_day.add_trace(go.Scatter(
            x=comparable_profile["hour"], y=comparable_profile["conso_kwh"],
            name="Jour comparable (sans créneau)", mode="lines+markers",
            line=dict(color="#94A3B8", width=2.5),
        ))
        fig_profile_day.add_trace(go.Scatter(
            x=slot_days_profile["hour"], y=slot_days_profile["conso_kwh"],
            name="Jour avec créneau", mode="lines+markers",
            line=dict(color=BRAND_PRIMARY, width=2.5),
        ))
        fig_profile_day.update_layout(xaxis_title="Heure de la journée", yaxis_title="Conso moyenne (kWh/h)")
        fig_profile_day.update_xaxes(dtick=2)
        st.plotly_chart(style_fig(fig_profile_day), width="stretch")

    with col_right:
        st.subheader("Variation pendant les créneaux")
        st.caption("Sélectionnez un ou plusieurs créneaux pour comparer leur effet (libellé = date et horaire).")
        slot_label = dict(zip(slots["slot_id"], slots["slot_label"]))
        slot_order = slots.sort_values("start_hour")["slot_label"].tolist()
        available_slots = sorted(c_metrics.slot_id.unique())
        selected_slots = st.multiselect(
            "Créneau(x)", available_slots, default=available_slots,
            format_func=lambda sid: slot_label.get(sid, str(sid)),
        )

        if not selected_slots:
            st.info("Sélectionnez au moins un créneau.")
        else:
            cm_sel = c_metrics[c_metrics.slot_id.isin(selected_slots)]
            avg_delta_sel = cm_sel.delta_pct.mean()
            st.caption(f"Variation moyenne sur la sélection : **{avg_delta_sel:+.1f} %**")

            melt_df = cm_sel.melt(
                id_vars=["slot_id", "slot_label"],
                value_vars=list(PERIOD_LABELS.keys()),
                var_name="col", value_name="kWh/h",
            )
            melt_df["Période"] = melt_df["col"].map(PERIOD_LABELS)
            fig_client_bar = px.bar(
                melt_df, x="slot_label", y="kWh/h", color="Période", barmode="group",
                color_discrete_map=PERIOD_COLORS, category_orders={"slot_label": slot_order},
            )
            fig_client_bar.update_layout(xaxis_title="Créneau (date et horaire)")
            st.plotly_chart(style_fig(fig_client_bar), width="stretch")

# ----------------------------- Footer -------------------------------------------
st.markdown(
    '<div class="dashboard-footer">Maquette interne — données fictives — '
    'Analyse Mes Eco-Moments</div>',
    unsafe_allow_html=True,
)
