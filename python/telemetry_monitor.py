import csv
import os
import time
import sys


def main(csv_path: str = "telemetry_kerbin_orbit.csv", interval: float = 0.5) -> None:
    print(f"Ожидание файла телеметрии: {csv_path} ...", flush=True)
    while not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
        time.sleep(0.3)

    last_row_count = 0
    last_phase = None

    try:
        while True:
            try:
                with open(csv_path, "r", encoding="utf-8", newline="") as f:
                    rows = list(csv.DictReader(f))
            except PermissionError:
                time.sleep(0.2)
                continue

            if rows:
                r = rows[-1]
                phase = r.get("phase", "")
                if len(rows) != last_row_count or phase != last_phase:
                    last_row_count = len(rows)
                    last_phase = phase

                    alt_km = float(r["altitude_m"]) / 1000.0
                    apo_km = float(r["apoapsis_m"]) / 1000.0
                    peri_km = float(r["periapsis_m"]) / 1000.0
                    v_orb = float(r["speed_orbital_ms"])
                    q_kpa = float(r["dynamic_pressure_pa"]) / 1000.0
                    mass_t = float(r["mass_kg"]) / 1000.0
                    thr = float(r["throttle"])
                    pitch = float(r["pitch_cmd_deg"])
                    stg = r["stage"]
                    met = float(r["met"])
                    lf = float(r["liquid_fuel"])
                    ox = float(r["oxidizer"])

                    print(
                        f"MET {met:6.1f}s | {phase:14s} | stg={stg:>2s} | "
                        f"h={alt_km:5.1f}km | apo={apo_km:5.1f}km | peri={peri_km:6.1f}km | "
                        f"v={v_orb:6.0f}m/s | q={q_kpa:4.1f}kPa | m={mass_t:6.1f}t | "
                        f"thr={thr:4.2f} | pitch={pitch:4.1f}° | LF={lf:7.0f} OX={ox:7.0f}",
                        flush=True,
                    )

                    if phase == "ORBIT_ACHIEVED":
                        print("Телеметрия: целевая орбита достигнута.", flush=True)
                        break

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nМонитор телеметрии остановлен.", flush=True)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "telemetry_kerbin_orbit.csv"
    main(path)
