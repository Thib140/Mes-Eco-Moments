"""Génère des données synthétiques pour la maquette du dashboard.

Simule 55 clients (profils HP/HC, EV, Tarif fixe) sur 6 semaines, avec des
créneaux gratuits de 4h placés deux fois par semaine. Produit des CSV dans
./data/ utilisés par app.py :
  - clients.csv       : client_id, profile, responsiveness
  - slots.csv         : slot_id, start, end, date
  - consumption.csv   : client_id, datetime, conso_kwh
  - slot_metrics.csv  : agrégats avant/pendant/après par client et créneau
"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

RNG_SEED = 42
N_CLIENTS = 55
START_DATE = datetime(2026, 1, 5)  # un lundi
N_WEEKS = 6
N_DAYS = N_WEEKS * 7
SLOTS_PER_WEEK = 2
SLOT_DURATION_H = 4

PROFILES = ["HP/HC", "EV", "Tarif fixe"]
PROFILE_WEIGHTS = [0.40, 0.25, 0.35]

OUT_DIR = Path(__file__).parent / "data"

# Courbes de charge horaires de référence (kWh/h), une valeur par heure 0-23
BASE_CURVES = {
    "Tarif fixe": np.array([
        0.4, 0.35, 0.35, 0.35, 0.35, 0.4,
        0.7, 0.9, 0.8, 0.6, 0.6, 0.6,
        0.7, 0.6, 0.5, 0.5, 0.5, 0.6,
        0.9, 1.1, 1.0, 0.9, 0.7, 0.5,
    ]),
    # Heures creuses 0-5h et 22-23h : ballon d'eau chaude programmé
    "HP/HC": np.array([
        1.6, 1.6, 1.6, 1.6, 1.6, 1.6,
        0.9, 0.9, 0.7, 0.5, 0.5, 0.5,
        0.6, 0.5, 0.4, 0.4, 0.4, 0.5,
        0.8, 1.0, 0.9, 0.8, 0.6, 1.6,
    ]),
    # Comme HP/HC + recharge VE en heures creuses (0-2h)
    "EV": np.array([
        2.8, 2.8, 2.8, 1.6, 1.6, 1.6,
        0.9, 0.9, 0.7, 0.5, 0.5, 0.5,
        0.6, 0.5, 0.4, 0.4, 0.4, 0.5,
        0.8, 1.0, 0.9, 0.8, 0.6, 1.6,
    ]),
}

# Charge "effaçable" (kWh) qu'un client peut déplacer vers un créneau gratuit
SHIFTABLE_LOAD_KWH = {"HP/HC": 2.0, "EV": 6.0, "Tarif fixe": 1.2}


def responsiveness_for_profile(profile, rng, n=1):
    """Tire un coefficient de réactivité [0,1] selon le profil du client."""
    if profile == "EV":
        return rng.beta(4, 2, size=n)
    if profile == "HP/HC":
        return rng.beta(2, 3, size=n)
    return rng.beta(2, 4, size=n)


def generate_clients(rng):
    profiles = rng.choice(PROFILES, size=N_CLIENTS, p=PROFILE_WEIGHTS)
    responsiveness = np.array([responsiveness_for_profile(p, rng)[0] for p in profiles])
    client_ids = [f"CL-{i + 1:03d}" for i in range(N_CLIENTS)]
    return pd.DataFrame({
        "client_id": client_ids,
        "profile": profiles,
        "responsiveness": responsiveness.round(2),
    })


def generate_slots(rng):
    rows = []
    slot_id = 0
    for week in range(N_WEEKS):
        days = rng.choice(np.arange(7), size=SLOTS_PER_WEEK, replace=False)
        for d in sorted(days):
            day_offset = week * 7 + int(d)
            start_hour = int(rng.integers(9, 17))
            start = START_DATE + timedelta(days=day_offset, hours=start_hour)
            end = start + timedelta(hours=SLOT_DURATION_H)
            rows.append({"slot_id": slot_id, "start": start, "end": end, "date": start.date()})
            slot_id += 1
    return pd.DataFrame(rows)


def build_slot_hour_set(slots_df):
    hours = set()
    for _, s in slots_df.iterrows():
        for h in pd.date_range(s["start"], s["end"], freq="h", inclusive="left"):
            hours.add(h)
    return hours


def generate_consumption(clients_df, slots_df, rng):
    slot_hours = build_slot_hour_set(slots_df)
    records = []
    for _, c in clients_df.iterrows():
        curve = BASE_CURVES[c["profile"]]
        shiftable = SHIFTABLE_LOAD_KWH[c["profile"]]
        resp = c["responsiveness"]
        for day in range(N_DAYS):
            day_factor = rng.normal(1.0, 0.08)
            for h in range(24):
                ts = START_DATE + timedelta(days=day, hours=h)
                value = curve[h] * day_factor + rng.normal(0, 0.07)
                if ts in slot_hours:
                    extra = (resp * shiftable / SLOT_DURATION_H) * rng.normal(1.0, 0.1)
                    value += max(0.0, extra)
                records.append((c["client_id"], ts, round(max(0.05, value), 3)))
    return pd.DataFrame(records, columns=["client_id", "datetime", "conso_kwh"])


def compute_slot_metrics(clients_df, slots_df, consumption_df):
    metrics = []
    for _, c in clients_df.iterrows():
        cdata = consumption_df[consumption_df.client_id == c["client_id"]].set_index("datetime")
        for _, s in slots_df.iterrows():
            before = (s["start"] - timedelta(hours=SLOT_DURATION_H), s["start"])
            after = (s["end"], s["end"] + timedelta(hours=SLOT_DURATION_H))
            avant = cdata.loc[before[0]:before[1] - timedelta(hours=1), "conso_kwh"].mean()
            pendant = cdata.loc[s["start"]:s["end"] - timedelta(hours=1), "conso_kwh"].mean()
            apres = cdata.loc[after[0]:after[1] - timedelta(hours=1), "conso_kwh"].mean()
            ref = (avant + apres) / 2
            delta = pendant - ref
            delta_pct = (delta / ref * 100) if ref > 0 else 0.0
            metrics.append({
                "client_id": c["client_id"],
                "profile": c["profile"],
                "slot_id": s["slot_id"],
                "date": s["date"],
                "avant_kwh": avant,
                "pendant_kwh": pendant,
                "apres_kwh": apres,
                "delta_kwh": delta,
                "delta_pct": delta_pct,
            })
    return pd.DataFrame(metrics)


def main():
    rng = np.random.default_rng(RNG_SEED)

    clients_df = generate_clients(rng)
    slots_df = generate_slots(rng)
    consumption_df = generate_consumption(clients_df, slots_df, rng)
    slot_metrics_df = compute_slot_metrics(clients_df, slots_df, consumption_df)

    OUT_DIR.mkdir(exist_ok=True)
    clients_df.to_csv(OUT_DIR / "clients.csv", index=False)
    slots_df.to_csv(OUT_DIR / "slots.csv", index=False)
    consumption_df.to_csv(OUT_DIR / "consumption.csv", index=False)
    slot_metrics_df.to_csv(OUT_DIR / "slot_metrics.csv", index=False)

    print(f"Clients      : {len(clients_df)}")
    print(f"Créneaux     : {len(slots_df)}")
    print(f"Conso (lignes): {len(consumption_df)}")
    print(f"Métriques    : {len(slot_metrics_df)}")


if __name__ == "__main__":
    main()
