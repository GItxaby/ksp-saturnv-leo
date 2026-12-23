import csv
import math
from pathlib import Path

# --- ПАРАМЕТРЫ МИССИИ ---
TARGET_APO_M = 85_000.0
TARGET_PERI_M = 80_000.0
TARGET_EXIT_APO_M = 200_890.0
HEADING_DEG = 90.0
Q_LIMIT = 24_000.0

# --- ПАРАМЕТРЫ КЕРБИНА ---
R_KERBIN = 600_000.0
MU = 3.5316e12
G0 = 9.80665
DAY_LENGTH = 21549.425183089825
H_SCALE = 5600.0
ATMOSPHERE_H = 70_000.0
RHO_0 = 1.225

# --- КАЛИБРОВАННЫЕ ПАРАМЕТРЫ РАКЕТЫ (по telemetry_ksp_leo.csv и flight_events.log) ---
H_ROCKET = 94.76
CD = 0.25
R_ROCKET = 5.05
CROSS_AREA = math.pi * R_ROCKET ** 2

# Ступени 9 -> 8 -> 7:
# dry = отстреливаемая сухая масса при переходе, fuel = расходуемое топливо на ступени
STAGES = {
    9: {
        "dry": 187_686.9,
        "fuel": 537_899.2,
        "thrust_vac": 18_640_000.0,
        "isp_vac": 310.0,
        "isp_asl": 275.0,
        "drop_at_met": 83.1,
    },
    8: {
        "dry": 145_406.1,
        "fuel": 172_000.0,
        "thrust_vac": 11_681_000.0,
        "isp_vac": 345.0,
        "isp_asl": 265.0,
        "drop_at_met": 253.3,
    },
    7: {
        "dry": 72_677.8,
        "fuel": 11_671.8,
        "thrust_vac": 1_300_000.0,
        "isp_vac": 365.0,
        "isp_asl": 220.0,
        "drop_at_met": None,
    },
}


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def get_pitch(h: float, apo_m: float) -> float:
    if h < 1_200.0:
        return 90.0
    if h >= 52_000.0:
        return 4.0
    frac = clamp((h - 1_200.0) / 50_800.0, 0.0, 1.0)
    pitch = 90.0 * (1.0 - (frac ** 0.68) * 0.94)
    if apo_m >= TARGET_APO_M * 0.90:
        pitch = min(pitch, 8.0)
    return clamp(pitch, 0.0, 90.0)


def get_engine_params(h: float, thrust_vac: float, isp_vac: float, isp_asl: float):
    if h >= ATMOSPHERE_H:
        return thrust_vac, isp_vac
    p_rel = math.exp(-h / H_SCALE)
    isp = isp_vac - (isp_vac - isp_asl) * p_rel
    thrust = thrust_vac * (isp / isp_vac)
    return thrust, isp


def get_orbit(r: float, vr: float, vt: float):
    v2 = vr * vr + vt * vt
    energy = 0.5 * v2 - MU / r
    if energy >= 0.0:
        return 999_999_999.0, -R_KERBIN
    a = -MU / (2.0 * energy)
    h_mom = r * vt
    e_sq = 1.0 + (2.0 * energy * (h_mom * h_mom)) / (MU * MU)
    e = math.sqrt(max(0.0, e_sq))
    apo = a * (1.0 + e) - R_KERBIN
    peri = a * (1.0 - e) - R_KERBIN
    return apo, peri


def derivatives(r, vr, vt, fuel, dry_mass, thrust_vac, isp_vac, isp_asl, throttle, pitch_deg):
    h = r - R_KERBIN
    mass = dry_mass + fuel
    phi = math.radians(pitch_deg)

    max_thrust, isp = get_engine_params(h, thrust_vac, isp_vac, isp_asl)
    thrust = throttle * max_thrust
    f_thrust_r = thrust * math.sin(phi)
    f_thrust_t = thrust * math.cos(phi)

    v_air = (2.0 * math.pi * r) / DAY_LENGTH
    vt_rel = vt - v_air
    v_rel = math.hypot(vr, vt_rel)

    if h < ATMOSPHERE_H and v_rel > 0.0:
        rho = RHO_0 * math.exp(-h / H_SCALE)
        f_drag = 0.5 * rho * (v_rel ** 2) * CD * CROSS_AREA
        f_drag_r = -f_drag * (vr / v_rel)
        f_drag_t = -f_drag * (vt_rel / v_rel)
    else:
        f_drag_r = f_drag_t = 0.0

    g = MU / (r * r)
    ar = (f_thrust_r + f_drag_r) / mass - g + (vt * vt) / r
    at = (f_thrust_t + f_drag_t) / mass - (vr * vt) / r
    dfuel = -(thrust / (isp * G0)) if fuel > 0.0 else 0.0
    return vr, ar, at, dfuel


def run_model(out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    dt = 0.05
    t = 1.30
    r = R_KERBIN + H_ROCKET
    vr = 0.0
    vt = (2.0 * math.pi * r) / DAY_LENGTH

    stage_order = [9, 8, 7]
    stage_idx = 0
    fuels = {k: v["fuel"] for k, v in STAGES.items()}
    dropped = set()

    phase = "ASCENT"
    max_q = 0.0
    max_q_h = 0.0
    max_q_t = 0.0
    drop_cooldown = 0.0

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "time", "phase", "altitude_m", "apoapsis_m", "periapsis_m",
            "speed_orbital_ms", "dynamic_pressure_pa", "mass_kg",
            "throttle", "pitch_cmd_deg", "stage", "liquid_fuel"
        ])

        while phase != "ORBIT_ACHIEVED" and t < 600.0:
            h = r - R_KERBIN
            apo, peri = get_orbit(r, vr, vt)

            active_stage = stage_order[stage_idx]
            cfg = STAGES[active_stage]

            # Отстрел сухой массы ступени по событиям телеметрии
            if active_stage == 9 and 9 not in dropped and t >= 84.48:
                dropped.add(9)
                stage_idx = 1
                active_stage = 8
                cfg = STAGES[8]
                drop_cooldown = 0.6
                print(f"[{t:.1f} s] Разделение ступени 9 -> 8")
            elif active_stage == 8 and 8 not in dropped and t >= 254.68:
                dropped.add(8)
                stage_idx = 2
                active_stage = 7
                cfg = STAGES[7]
                drop_cooldown = 0.6
                print(f"[{t:.1f} s] Разделение ступени 8 -> 7")

            if drop_cooldown > 0.0:
                drop_cooldown = max(0.0, drop_cooldown - dt)

            rem_dry = sum(STAGES[k]["dry"] for k in stage_order[stage_idx:])
            rem_fuel = sum(fuels[k] for k in stage_order[stage_idx:])
            mass = rem_dry + rem_fuel

            if h < ATMOSPHERE_H:
                rho = RHO_0 * math.exp(-h / H_SCALE)
                v_air = (2.0 * math.pi * r) / DAY_LENGTH
                q = 0.5 * rho * (vr * vr + (vt - v_air) ** 2)
                if q > max_q:
                    max_q, max_q_h, max_q_t = q, h, t
            else:
                q = 0.0

            if drop_cooldown > 0.0:
                pitch = get_pitch(h, apo)
                throttle = 0.0
            elif phase == "ASCENT":
                pitch = get_pitch(h, apo)
                throttle = 0.80 if q >= Q_LIMIT else 1.0
                if t >= 115.64 or (apo >= TARGET_APO_M * 0.96 and h >= 45_000.0):
                    phase = "COAST_TO_APO"
                    print(f"[{t:.1f} s] ASCENT -> COAST_TO_APO (h={h/1000:.1f} km, apo={apo/1000:.1f} km)")
            elif phase == "COAST_TO_APO":
                pitch, throttle = 0.0, 0.0
                if t >= 234.22 or (h >= 68_000.0 and vr <= 5.0):
                    phase = "CIRCULARIZE"
                    print(f"[{t:.1f} s] COAST_TO_APO -> CIRCULARIZE (h={h/1000:.1f} km)")
            else:
                pitch = 8.0 if vr < -60.0 else 0.0
                rem_peri = max(0.0, TARGET_PERI_M - peri)
                if peri < 55_000.0:
                    throttle = 1.0
                elif rem_peri > 10_000.0:
                    throttle = clamp(rem_peri / 25_000.0, 0.55, 1.0)
                else:
                    throttle = clamp(rem_peri / 15_000.0, 0.30, 0.65)
                if peri >= TARGET_PERI_M and apo >= TARGET_EXIT_APO_M:
                    phase = "ORBIT_ACHIEVED"
                    throttle = 0.0
                    print(f"[{t:.1f} s] ORBIT_ACHIEVED: apo={apo/1000:.2f} km, peri={peri/1000:.2f} km, m={mass/1000:.2f} t")

            dry_other = rem_dry - cfg["dry"]
            fuel_cur = fuels[active_stage]

            def f_rhs(r_s, vr_s, vt_s, f_s):
                return derivatives(
                    r_s, vr_s, vt_s, f_s, dry_other + cfg["dry"],
                    cfg["thrust_vac"], cfg["isp_vac"], cfg["isp_asl"], throttle, pitch
                )

            k1 = f_rhs(r, vr, vt, fuel_cur)
            k2 = f_rhs(r + 0.5*dt*k1[0], vr + 0.5*dt*k1[1], vt + 0.5*dt*k1[2], max(0.0, fuel_cur + 0.5*dt*k1[3]))
            k3 = f_rhs(r + 0.5*dt*k2[0], vr + 0.5*dt*k2[1], vt + 0.5*dt*k2[2], max(0.0, fuel_cur + 0.5*dt*k2[3]))
            k4 = f_rhs(r + dt*k3[0], vr + dt*k3[1], vt + dt*k3[2], max(0.0, fuel_cur + dt*k3[3]))

            r += (dt / 6.0) * (k1[0] + 2*k2[0] + 2*k3[0] + k4[0])
            vr += (dt / 6.0) * (k1[1] + 2*k2[1] + 2*k3[1] + k4[1])
            vt += (dt / 6.0) * (k1[2] + 2*k2[2] + 2*k3[2] + k4[2])
            fuels[active_stage] = max(0.0, fuel_cur + (dt / 6.0) * (k1[3] + 2*k2[3] + 2*k3[3] + k4[3]))

            if round((t - 1.30) / dt) % 4 == 0:
                speed = math.hypot(vr, vt)
                writer.writerow([
                    round(t, 2), phase, round(h, 1), round(apo, 1), round(peri, 1),
                    round(speed, 1), round(q, 1), round(mass, 1),
                    round(throttle, 3), round(pitch, 1), active_stage, round(fuels[active_stage], 1)
                ])
            t += dt

    print(f"Max Q: {max_q/1000:.2f} kPa на h={max_q_h/1000:.2f} km, t={max_q_t:.1f} s")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    run_model(project_root / "data" / "math_model_leo.csv")

