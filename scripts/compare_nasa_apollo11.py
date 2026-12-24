import argparse
import csv
import math
from pathlib import Path

NASA_APOLLO11 = {
    "liftoff_mass_t": 2902.0,
    "max_q_time_s": 83.0,
    "max_q_alt_km": 13.6,
    "max_q_kpa": 35.2,
    "sep1_time_s": 162.3,
    "sep1_alt_km": 66.7,
    "sep1_vel_ms": 2774.0,
    "sep2_time_s": 549.0,
    "sep2_alt_km": 187.4,
    "sep2_vel_ms": 6919.0,
    "leo_time_s": 709.3,
    "leo_alt_km": 191.1,
    "leo_vel_ms": 7793.0,
    "apo_km": 185.9,
    "peri_km": 183.2,
}

MODEL_FALLBACK = {
    "liftoff_mass_t": 1127.3,
    "max_q_time_s": 34.0,
    "max_q_alt_km": 5.0,
    "max_q_kpa": 24.55,
    "sep1_time_s": 84.5,
    "sep1_alt_km": 36.3,
    "sep1_vel_ms": 1475.0,
    "sep2_time_s": 254.7,
    "sep2_alt_km": 115.8,
    "sep2_vel_ms": 2113.0,
    "leo_time_s": 274.2,
    "leo_alt_km": 118.2,
    "leo_vel_ms": 2264.0,
    "apo_km": 201.1,
    "peri_km": 98.8,
}


def extract_ksp_metrics(ksp_csv: Path) -> dict:
    with ksp_csv.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {}

    def fval(row, key, default=0.0):
        v = row.get(key)
        return float(v) if v not in (None, "") else default

    max_q_row = max(rows, key=lambda r: fval(r, "dynamic_pressure_pa"))

    sep_rows = []
    prev_mass = fval(rows[0], "mass_kg")
    for r in rows[1:]:
        m = fval(r, "mass_kg")
        if m - prev_mass < -50_000.0:
            sep_rows.append(r)
        prev_mass = m

    sep1_row = sep_rows[0] if len(sep_rows) >= 1 else rows[-1]
    sep2_row = sep_rows[1] if len(sep_rows) >= 2 else rows[-1]

    leo_row = next((r for r in rows if fval(r, "periapsis_m", -1e18) >= 70_000.0), rows[-1])

    return {
        "liftoff_mass_t": fval(rows[0], "mass_kg") / 1000.0,
        "max_q_time_s": fval(max_q_row, "met"),
        "max_q_alt_km": fval(max_q_row, "altitude_m") / 1000.0,
        "max_q_kpa": fval(max_q_row, "dynamic_pressure_pa") / 1000.0,
        "sep1_time_s": fval(sep1_row, "met"),
        "sep1_alt_km": fval(sep1_row, "altitude_m") / 1000.0,
        "sep1_vel_ms": fval(sep1_row, "speed_orbital_ms"),
        "sep2_time_s": fval(sep2_row, "met"),
        "sep2_alt_km": fval(sep2_row, "altitude_m") / 1000.0,
        "sep2_vel_ms": fval(sep2_row, "speed_orbital_ms"),
        "leo_time_s": fval(leo_row, "met"),
        "leo_alt_km": fval(leo_row, "altitude_m") / 1000.0,
        "leo_vel_ms": fval(leo_row, "speed_orbital_ms"),
        "apo_km": fval(leo_row, "apoapsis_m") / 1000.0,
        "peri_km": fval(leo_row, "periapsis_m") / 1000.0,
    }


def build_comparison_table(ksp: dict, model: dict) -> list[dict]:
    rows_spec = [
        ("Стартовая масса, т", "liftoff_mass_t"),
        ("Время max q, с", "max_q_time_s"),
        ("Высота max q, км", "max_q_alt_km"),
        ("Макс. скоростной напор, кПа", "max_q_kpa"),
        ("Отделение 1-й ступени: время, с", "sep1_time_s"),
        ("Отделение 1-й ступени: высота, км", "sep1_alt_km"),
        ("Отделение 1-й ступени: скорость, м/с", "sep1_vel_ms"),
        ("Отделение 2-й ступени: время, с", "sep2_time_s"),
        ("Отделение 2-й ступени: высота, км", "sep2_alt_km"),
        ("Отделение 2-й ступени: скорость, м/с", "sep2_vel_ms"),
        ("Выход на орбиту: время, с", "leo_time_s"),
        ("Выход на орбиту: высота, км", "leo_alt_km"),
        ("Выход на орбиту: скорость, м/с", "leo_vel_ms"),
        ("Апоцентр, км", "apo_km"),
        ("Перицентр, км", "peri_km"),
    ]

    table = []
    for label, key in rows_spec:
        nasa_v = NASA_APOLLO11[key]
        ksp_v = ksp.get(key, math.nan)
        mod_v = model[key]
        ratio_ksp = ksp_v / nasa_v if nasa_v and not math.isnan(ksp_v) else math.nan
        rel_diff_ksp_pct = (ksp_v - nasa_v) / nasa_v * 100.0 if nasa_v and not math.isnan(ksp_v) else math.nan
        table.append({
            "parameter": label,
            "nasa": round(nasa_v, 2),
            "ksp": round(ksp_v, 2) if not math.isnan(ksp_v) else "",
            "model": round(mod_v, 2),
            "ksp_to_nasa_ratio": round(ratio_ksp, 3) if not math.isnan(ratio_ksp) else "",
            "rel_diff_ksp_pct": round(rel_diff_ksp_pct, 1) if not math.isnan(rel_diff_ksp_pct) else "",
        })
    return table


def main():
    parser = argparse.ArgumentParser(description="Сравнение KSP и модели RK4 с данными NASA Apollo 11")
    parser.add_argument("--ksp-csv", type=Path, default=Path("telemetry_ksp_leo.csv"))
    parser.add_argument("--out-csv", type=Path, default=Path("results/comparison_nasa_apollo11.csv"))
    args = parser.parse_args()

    ksp_metrics = extract_ksp_metrics(args.ksp_csv) if args.ksp_csv.exists() else {}
    table = build_comparison_table(ksp_metrics, MODEL_FALLBACK)

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0].keys()))
        writer.writeheader()
        writer.writerows(table)
    print(f"Сохранено в {args.out_csv}")


if __name__ == "__main__":
    main()
