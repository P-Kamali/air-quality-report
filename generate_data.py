import os
import random

import pandas as pd

random.seed(42)
CITIES = {"Bengaluru": 45, "Chennai": 85, "Pune": 160, "Kolkata": 250, "Delhi": 340}
rows = []
for date in pd.date_range("2026-09-07", periods=42):  # 6 weeks, starts on Monday
    day = f"{date:%Y-%m-%d}"
    for city, base in CITIES.items():
        if city == "Chennai" and day in ("2026-09-22", "2026-09-23", "2026-09-25", "2026-09-27"):
            continue  # week with missing days
        if city == "Kolkata" and "2026-10-05" <= day <= "2026-10-11":
            continue  # no data for a comparison week
        if city == "Pune" and day > "2026-10-12":
            continue  # week with only one day
        aqi = max(10, round(random.gauss(base, base * 0.12)))
        if city == "Delhi" and day == "2026-09-30":
            aqi = 537  # above 500
        rows.append({
            "date": day, "city": city,
            "pm25": round(aqi * random.uniform(0.4, 0.6), 1),
            "pm10": round(aqi * random.uniform(0.7, 1.0), 1),
            "no2": round(random.uniform(10, 25) + aqi * 0.1, 1),
            "aqi": aqi,
        })

os.makedirs("data", exist_ok=True)
pd.DataFrame(rows).to_csv("data/air_quality.csv", index=False)
print(f"Saved {len(rows)} rows to data/air_quality.csv")
