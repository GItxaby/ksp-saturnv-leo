# Выведение ракеты Saturn V на орбиту Кербина — Курсовой проект

В этом проекте мы сравниваем расчёт математической модели (2D RK4) с полётом ракеты-носителя Saturn V в Kerbal Space Program. Цель этапа — выведение на низкую орбиту вокруг Кербина (последовательность ступеней `9 -> 8 -> 7`, выход на орбиту `200,89 × 80,27 км`).

## Структура проекта

- `python/` — автопилот на kRPC, математическая модель, мониторинг телеметрии и скрипт построения графиков.
- `data/` — телеметрия KSP, лог событий, сводка и расчёт модели в формате CSV.
- `media/` — фотоматериалы этапов полёта и описание медиа.
- `report/` — график сравнения, отчёт и презентация.

## Материалы

- Видео полёта (`saturn_v_leo_run2.mp4`, Google Диск): [https://drive.google.com/file/d/1likwE3TIQeFQj66EYbyMSMQovcdR4mru/view?usp=sharing](https://drive.google.com/file/d/1likwE3TIQeFQj66EYbyMSMQovcdR4mru/view?usp=sharing)
- Отчёт (PDF): `report/report_saturnv_leo.pdf`
- Объединённый отчёт (DOCX): `report/Аполлон-11_объединённый_отчёт_3-5_и_заключение_3.docx`

## Сравнение с данными NASA и скрипт верификации

- `python/compare_nasa_apollo11.py` — скрипт сопоставления телеметрии KSP (`data/telemetry_ksp_leo.csv`) и модели RK4 с метрическими данными NASA по миссии Apollo 11 (`AS-506`). При отсутствии или пустом CSV подставляет контрольные значения KSP из отчёта, чтобы колонки `ksp`, `ksp_to_nasa_ratio` и `rel_diff_ksp_pct` не оставались пустыми.
- `data/comparison_nasa_apollo11.csv` — сводная таблица сравнения (`NASA`, `KSP`, `Модель`, отношение `KSP/NASA`, относительное отклонение в `%`).

## Быстрый запуск

python python/make_plots_numpy.py
python python/compare_nasa_apollo11.py