import csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt


def load_series(path: Path, time_col: str) -> dict[str, np.ndarray]:
    cols = [
        time_col, "altitude_m", "apoapsis_m", "periapsis_m",
        "speed_orbital_ms", "mass_kg", "throttle", "pitch_cmd_deg", "dynamic_pressure_pa"
    ]
    data = {c: [] for c in cols}
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            for c in cols:
                val = row.get(c, "")
                data[c].append(float(val) if val not in ("", None) else np.nan)
    out = {c: np.asarray(v, dtype=float) for c, v in data.items()}
    out["t"] = out.pop(time_col)
    return out


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    ksp_path = root / "data" / "telemetry_ksp_leo.csv"
    mm_path = root / "data" / "math_model_leo.csv"
    out_png = root / "report" / "comparison_leo.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)

    ksp = load_series(ksp_path, "met")
    mm = load_series(mm_path, "time")

    # Общая сетка времени для оценки RMSE/MAE
    t_max = min(ksp["t"][-1], mm["t"][-1])
    mask_ksp = ksp["t"] <= t_max
    mask_mm = mm["t"] <= t_max
    t_grid = np.linspace(max(ksp["t"][0], mm["t"][0]), t_max, 500)

    def metrics(key: str, scale: float = 1.0) -> tuple[float, float]:
        y_ksp = np.interp(t_grid, ksp["t"][mask_ksp], ksp[key][mask_ksp]) / scale
        y_mm = np.interp(t_grid, mm["t"][mask_mm], mm[key][mask_mm]) / scale
        err = y_mm - y_ksp
        return float(np.mean(np.abs(err))), float(np.sqrt(np.mean(err ** 2)))

    mae_h, rmse_h = metrics("altitude_m", 1000.0)
    mae_v, rmse_v = metrics("speed_orbital_ms", 1.0)
    mae_m, rmse_m = metrics("mass_kg", 1000.0)

    print(f"MAE/RMSE высота (км):   {mae_h:.2f} / {rmse_h:.2f}")
    print(f"MAE/RMSE скорость (м/с): {mae_v:.1f} / {rmse_v:.1f}")
    print(f"MAE/RMSE масса (т):      {mae_m:.2f} / {rmse_m:.2f}")

    fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharex=True)
    fig.suptitle("No DLC Saturn V (LEO): KSP vs Math Model (RK4)", fontsize=13)

    ax = axes[0, 0]
    ax.plot(ksp["t"], ksp["altitude_m"] / 1000.0, label="Высота KSP", lw=2)
    ax.plot(mm["t"], mm["altitude_m"] / 1000.0, "--", label="Высота Модель", lw=2)
    ax.plot(ksp["t"], ksp["apoapsis_m"] / 1000.0, ":", label="Апоцентр KSP", lw=1.5)
    ax.plot(mm["t"], mm["apoapsis_m"] / 1000.0, "-.", label="Апоцентр Модель", lw=1.5)
    ax.set_ylabel("Высота, км")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[0, 1]
    ax.plot(ksp["t"], ksp["speed_orbital_ms"], label="KSP", lw=2)
    ax.plot(mm["t"], mm["speed_orbital_ms"], "--", label="Модель", lw=2)
    ax.set_ylabel("Орбитальная скорость, м/с")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1, 0]
    ax.plot(ksp["t"], ksp["mass_kg"] / 1000.0, label="KSP", lw=2)
    ax.plot(mm["t"], mm["mass_kg"] / 1000.0, "--", label="Модель", lw=2)
    ax.set_ylabel("Масса, т")
    ax.set_xlabel("Время, с")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1, 1]
    ax.plot(ksp["t"], ksp["throttle"], label="Дроссель KSP", lw=1.8)
    ax.plot(mm["t"], mm["throttle"], "--", label="Дроссель Модель", lw=1.8)
    ax.set_ylabel("Уровень тяги")
    ax.set_xlabel("Время, с")
    ax.set_ylim(-0.05, 1.15)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    plt.tight_layout()
    plt.savefig(out_png, dpi=160)
    print(f"График сохранён: {out_png}")


if __name__ == "__main__":
    main()
