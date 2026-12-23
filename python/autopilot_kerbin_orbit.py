import csv
import math
import time
import krpc

MU_KERBIN = 3.5316e12
R_KERBIN = 600_000.0

TARGET_APO_M = 85_000.0
TARGET_PERI_M = 80_000.0
HEADING_DEG = 90.0

# Белый список разделения ступеней (по 1 разу на ступень)
STAGES_TO_DROP = {9, 8, 7}

CSV_PATH = "telemetry_kerbin_orbit.csv"
LOG_PATH = "flight_events.log"


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def safe_tta(orb) -> float | None:
    tta = orb.time_to_apoapsis
    if tta is None or not math.isfinite(tta) or tta < 0.0 or tta > 1e6:
        return None
    return tta


def pitch_program(alt_m: float, apo_m: float, target_apo_m: float) -> float:
    if alt_m < 1_200.0:
        return 90.0
    if alt_m >= 52_000.0:
        return 4.0
    frac = clamp((alt_m - 1_200.0) / 50_800.0, 0.0, 1.0)
    pitch = 90.0 * (1.0 - (frac ** 0.68) * 0.94)
    if apo_m >= target_apo_m * 0.90:
        pitch = min(pitch, 8.0)
    return clamp(pitch, 0.0, 90.0)


def engine_metrics(vessel) -> tuple[int, int, float, float]:
    engines = vessel.parts.engines
    active = [e for e in engines if e.active]
    alive = [
        e for e in active
        if (not e.flameout) and (e.has_fuel is not False) and (e.thrust > 5.0)
    ]
    thrust_now = sum(e.thrust for e in alive)
    avail_now = vessel.available_thrust
    return len(active), len(alive), thrust_now, avail_now


def on_target_orbit(apo_m: float, peri_m: float, target_peri_m: float) -> bool:
    return peri_m >= target_peri_m and apo_m >= target_peri_m


def make_logger(log_path: str):
    f_log = open(log_path, "w", encoding="utf-8")

    def log(met: float, msg: str) -> None:
        line = f"[MET {met:6.1f}s] {msg}"
        print(line, flush=True)
        f_log.write(line + "\n")
        f_log.flush()

    return log, f_log


def main(
    address: str = "127.0.0.1",
    rpc_port: int = 50000,
    stream_port: int = 50001,
    heading_deg: float = HEADING_DEG,
    target_apo_m: float = TARGET_APO_M,
    target_peri_m: float = TARGET_PERI_M,
    csv_path: str = CSV_PATH,
    log_path: str = LOG_PATH,
    jettison_fairing: bool = True,
) -> None:
    conn = krpc.connect(
        name="SaturnV_Kerbin_Auto_Final",
        address=address,
        rpc_port=rpc_port,
        stream_port=stream_port,
    )
    log, f_log = make_logger(log_path)

    fieldnames = [
        "ut", "met", "phase", "altitude_m", "apoapsis_m", "periapsis_m",
        "speed_surface_ms", "speed_orbital_ms", "dynamic_pressure_pa",
        "mass_kg", "throttle", "pitch_cmd_deg", "heading_deg", "stage",
        "liquid_fuel", "oxidizer",
    ]

    try:
        sc = conn.space_center
        vessel = sc.active_vessel
        control = vessel.control
        ap = vessel.auto_pilot
        orb = vessel.orbit

        kerbin = sc.bodies["Kerbin"]
        r_eq = kerbin.equatorial_radius or R_KERBIN
        orb_frame = kerbin.non_rotating_reference_frame
        surf_frame = vessel.surface_reference_frame

        flight_orb = vessel.flight(orb_frame)
        flight_surf = vessel.flight(surf_frame)
        flight_body = vessel.flight()

        ut_s = conn.add_stream(getattr, sc, "ut")
        met_s = conn.add_stream(getattr, vessel, "met")
        alt_s = conn.add_stream(getattr, flight_body, "mean_altitude")
        apo_s = conn.add_stream(getattr, orb, "apoapsis_altitude")
        peri_s = conn.add_stream(getattr, orb, "periapsis_altitude")
        v_orb_s = conn.add_stream(getattr, flight_orb, "speed")
        q_s = conn.add_stream(getattr, flight_surf, "dynamic_pressure")
        mass_s = conn.add_stream(getattr, vessel, "mass")
        stage_s = conn.add_stream(getattr, control, "current_stage")
        resources = vessel.resources

        start_ut = ut_s()
        control.sas = False
        control.rcs = True
        control.throttle = 1.0

        ap.reference_frame = surf_frame
        ap.engaged = True
        ap.target_heading = heading_deg
        ap.target_roll = 0.0
        ap.target_pitch_and_heading(90.0, heading_deg)

        for _ in range(3):
            control.activate_next_stage()
            time.sleep(0.8)
            _, alive_cnt, thrust_n, _ = engine_metrics(vessel)
            if alive_cnt > 0 and thrust_n > 100.0:
                break

        phase = "ASCENT"
        prev_phase = phase
        prev_stage = stage_s()
        last_stage_ut = ut_s()
        dropped_stages = set()
        flameout_ticks = 0
        fairing_done = False
        circ_started_ut = None
        max_alt_m = 0.0
        pitch_cmd = 90.0

        _, alive_cnt, thrust_n, _ = engine_metrics(vessel)
        log(
            met_s(),
            f"СТАРТ '{vessel.name}' | цель {target_apo_m/1000:.0f}x{target_peri_m/1000:.0f} км | "
            f"stage={prev_stage} | двиг={alive_cnt} | тяга={thrust_n/1000:.0f} кН",
        )

        with open(csv_path, "w", newline="", encoding="utf-8") as f_csv:
            writer = csv.DictWriter(f_csv, fieldnames=fieldnames)
            writer.writeheader()

            while True:
                ut = ut_s()
                met = met_s()
                alt = alt_s()
                apo = apo_s()
                peri = peri_s()
                v_orb = v_orb_s()
                q = q_s()
                mass = mass_s()
                stage = stage_s()
                lf = resources.amount("LiquidFuel")
                ox = resources.amount("Oxidizer")

                if alt > max_alt_m:
                    max_alt_m = alt
                elif met > 25.0 and (max_alt_m - alt) > 4000.0 and phase != "ORBIT_ACHIEVED":
                    log(met, f"ПАДЕНИЕ: высота упала с {max_alt_m/1000:.1f} км до {alt/1000:.1f} км")
                    break

                if stage != prev_stage:
                    _, alive_now, thrust_now, _ = engine_metrics(vessel)
                    log(
                        met,
                        f"СТУПЕНЬ {prev_stage} -> {stage} | масса={mass/1000:.1f} т | "
                        f"двиг={alive_now} ({thrust_now/1000:.0f} кН)",
                    )
                    prev_stage = stage
                    flameout_ticks = 0

                if jettison_fairing and not fairing_done and alt >= 62_000.0:
                    jettisoned = False
                    for fairing in vessel.parts.fairings:
                        if not fairing.jettisoned:
                            fairing.jettison()
                            jettisoned = True
                    fairing_done = True
                    if jettisoned:
                        log(met, f"СБРОС ОБТЕКАТЕЛЯ на h={alt/1000:.1f} км")

                _, alive_cnt, thrust_n, avail_n = engine_metrics(vessel)

                can_drop = (
                    stage in STAGES_TO_DROP
                    and stage not in dropped_stages
                    and (ut - last_stage_ut) >= 5.0
                )
                if phase in ("ASCENT", "CIRCULARIZE") and control.throttle > 0.2 and can_drop:
                    if alive_cnt == 0 or thrust_n < 50.0:
                        flameout_ticks += 1
                    else:
                        flameout_ticks = 0

                    if flameout_ticks >= 5:
                        log(met, f"РАЗДЕЛЕНИЕ: ступень {stage} выработана -> отстрел")
                        dropped_stages.add(stage)
                        control.activate_next_stage()
                        last_stage_ut = ut
                        flameout_ticks = 0
                        time.sleep(0.5)
                else:
                    flameout_ticks = 0

                if phase == "ASCENT":
                    pitch_cmd = pitch_program(alt, apo, target_apo_m)
                    throttle_cmd = 0.80 if q >= 24_000.0 else 1.0
                    ap.engaged = True
                    ap.target_pitch_and_heading(pitch_cmd, heading_deg)
                    control.throttle = throttle_cmd

                    if apo >= target_apo_m * 0.96 and alt >= 45_000.0:
                        control.throttle = 0.0
                        phase = "COAST_TO_APO"

                elif phase == "COAST_TO_APO":
                    control.throttle = 0.0
                    pitch_cmd = 0.0
                    ap.engaged = True
                    ap.target_pitch_and_heading(0.0, heading_deg)

                    if alt < 65_000.0 and apo < target_apo_m * 0.88:
                        phase = "ASCENT"
                    else:
                        tta = safe_tta(orb)
                        r_ap = r_eq + max(alt, apo)
                        v_circ_ap = math.sqrt(MU_KERBIN / r_ap)
                        dv_est = max(0.0, v_circ_ap - v_orb)
                        accel_est = max(1.0, avail_n / max(1.0, mass))
                        half_burn = 0.5 * (dv_est / accel_est) + 18.0

                        if alt >= 68_000.0 and (
                            (tta is not None and tta <= half_burn)
                            or (peri < 0.0 and alt >= apo * 0.94)
                        ):
                            phase = "CIRCULARIZE"
                            circ_started_ut = ut
                            sc.rails_warp_factor = 0

                elif phase == "CIRCULARIZE":
                    if on_target_orbit(apo, peri, target_peri_m):
                        control.throttle = 0.0
                        phase = "ORBIT_ACHIEVED"
                    else:
                        vr_now = flight_body.vertical_speed
                        pitch_cmd = 8.0 if vr_now < -60.0 else 0.0
                        ap.engaged = True
                        ap.target_pitch_and_heading(pitch_cmd, heading_deg)

                        rem_peri = max(0.0, target_peri_m - peri)
                        # Полный газ до 55 км перицентра, затем плавный добор без зажима в 0.15
                        if peri < 55_000.0:
                            throttle_cmd = 1.0
                        elif rem_peri > 10_000.0:
                            throttle_cmd = clamp(rem_peri / 25_000.0, 0.55, 1.0)
                        else:
                            throttle_cmd = clamp(rem_peri / 15_000.0, 0.30, 0.65)

                        control.throttle = throttle_cmd

                        if circ_started_ut is not None and (ut - circ_started_ut) > 420.0:
                            log(met, "ТАЙМАУТ CIRCULARIZE: проверьте остаток топлива на ступени")
                            break

                else:
                    control.throttle = 0.0
                    pitch_cmd = 0.0
                    ap.engaged = False
                    control.sas = True
                    control.sas_mode = sc.SASMode.prograde

                if phase != prev_phase:
                    log(
                        met,
                        f"ЭТАП {prev_phase} -> {phase} | h={alt/1000:.1f} км | "
                        f"apo={apo/1000:.1f} км | peri={peri/1000:.1f} км | v={v_orb:.0f} м/с",
                    )
                    prev_phase = phase

                rel_ut = ut - start_ut
                writer.writerow({
                    "ut": round(rel_ut if rel_ut >= 0 else ut, 3),
                    "met": round(met, 3),
                    "phase": phase,
                    "altitude_m": round(alt, 2),
                    "apoapsis_m": round(apo, 2),
                    "periapsis_m": round(peri, 2),
                    "speed_surface_ms": 0.0,
                    "speed_orbital_ms": round(v_orb, 2),
                    "dynamic_pressure_pa": round(q, 2),
                    "mass_kg": round(mass, 2),
                    "throttle": round(control.throttle, 3),
                    "pitch_cmd_deg": round(pitch_cmd, 2),
                    "heading_deg": heading_deg,
                    "stage": stage,
                    "liquid_fuel": round(lf, 2),
                    "oxidizer": round(ox, 2),
                })
                f_csv.flush()

                if phase == "ORBIT_ACHIEVED":
                    log(
                        met,
                        f"ВЫХОД НА ОРБИТУ: apo={apo/1000:.2f} км, peri={peri/1000:.2f} км, v={v_orb:.0f} м/с",
                    )
                    break

                time.sleep(0.2)
    finally:
        try:
            control.throttle = 0.0
            ap.engaged = False
        except Exception:
            pass
        f_log.close()
        conn.close()


if __name__ == "__main__":
    main()
