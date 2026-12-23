# Выведение трёхступенчатой ракеты Saturn V на орбиту Кербина — Курсовой проект

В этом проекте мы сравниваем расчёт 2D математической модели (RK4) с полётом ракеты-носителя **Saturn V** в Kerbal Space Program. Цель этапа — выведение на низкую орбиту вокруг Кербина (ступени `9 -> 8 -> 7`, фактический выход `200,89 × 80,27 км`).

## Структура проекта
* `python/` — автопилот на kRPC, математическая модель (`math_model.py`), мониторинг телеметрии и скрипт построения графиков.
* `data/` — телеметрия KSP (`telemetry_ksp_leo.csv`), лог событий (`flight_events.log`), сводка (`summary.txt`) и расчёт модели (`math_model_leo.csv`).
* `media/` — фотоматериалы этапов полёта и описание медиа (`README.txt`).
* `report/` — график сравнения (`comparison_leo.png`), отчёт и презентация.

## Материалы (Google Диск)
* Видео полёта (`saturn_v_leo_run2.mp4`): https://drive.google.com/file/d/1likwE3TlQeFQj66EYbyMSMQovcdR4mru/view?usp=sharing
* Отчёт по проекту: https://drive.google.com/ССЫЛКА_НА_ОТЧЕТ
