# Team 10 (Brute Force): Course Project "The Complete Smart Doorbell"

Shreyas · Prajwal A U · Niranth Suraj Parashar · Shamith N
Board: ESP32-S3-DevKitC-1 N16R8 (ESP32S3 Dev Module, USB CDC On Boot Enabled, OPI PSRAM)

| What | Where |
|---|---|
| Report | `report/team_10_project_report.pdf` |
| Notebook with outputs (our quantiser, both models, model choice, the improvement checked on the twin) | `project_models.ipynb` |
| Our two models | `model_word.npz` (ptq8), `model_gesture.npz` (ptq8) |
| The sketch exactly as uploaded | `doorbell_system/` (our changes are marked `Team 10` in `door_logic.h` and `doorbell_system.ino`) |
| The hub | `hub/` (`reply.py` improved, `app.py` reports held visitors when do-not-disturb ends) |
| Our Assignment 1 battery model, run locally on port 8001 | `a1_server/` |
| Board runs (all, including the two INVALID ones) and the cost measurements | `run_10_*.json`, `board_check.json` |
| Infrastructure fix | `board_link.py` (`read_frame` no longer changes the port timeout while streaming) |

## Results on the board (all VALID)

| | Day 1 before | Day 1 after | Day 2 before | Day 2 after |
|---|---|---|---|---|
| Actions recall | 0.95 | 0.95 | 0.95 | 0.95 |
| Actions precision | 0.97 | **1.00** | 0.87 | **1.00** |
| False wake-ups per hour | 12 | **0** | 72 | **0** |

"before" means `SET wake_dedup=0 gest_hold=0` (the kit's door logic); "after" is our door logic (the default in the sketch).

## Demo

```
cd a1_server && python -m uvicorn app.main:app --port 8001                          # window 1
set A1_URL / $env:A1_URL="http://127.0.0.1:8001"; $env:HUB_LM="none"
python -m uvicorn hub.app:app --port 8000                                            # window 2
python door_scene.py --team 10 --day N
python play_scene.py --team 10 --port COM4 --day N --hub http://127.0.0.1:8000 --tag demo   # window 3
```
