# Выведение No DLC Saturn V на орбиту Кербина — Курсовой проект

Сравнение расчёта 2D математической модели (RK4) с полётом ракеты **No DLC Saturn V** в Kerbal Space Program (цель 85×80 км, фактический выход 200,89×80,27 км, ступени `9 -> 8 -> 7`).

## Структура проекта
* `python/` — автопилот на kRPC, математическая модель (`math_model.py`) и скрипт построения графиков (`make_plots_numpy.py`).
* `data/` — телеметрия KSP (`telemetry_ksp_leo.csv`), лог событий (`flight_events.log`), сводка (`summary.txt`) и расчёт модели (`math_model_leo.csv`).
* `media/` — скриншоты этапов полёта и видеозапись (`saturn_v_leo_run2.mp4`).
* `report/` — графики сравнения (`comparison_leo.png`), отчёт и презентация.
