# Unique Game Feature: Muffy's Daily Quest and Comfort Streak

## What it is

Muffy gives every user one real, data-driven "Daily Quest" each day.
The quest is built from today's actual weather and air quality data.
It is not a random task and it is not written by an AI model.

Examples:
- When air quality is poor: "Keep outdoor time short today. Do a 5-minute warm-up indoors. Air quality is Unhealthy."
- When a comfortable window exists: "Walk for about 15 minutes between 10 AM and 11 AM when the air is most comfortable."
- When no comfortable window exists: "No clearly comfortable outdoor window today. Drink warm water, do light indoor stretching, and keep warm."

## How it works (deterministic)

1. The backend fetches real weather and air quality from Open-Meteo.
2. It computes the adult advice level, the AQI category, and the best comfortable window.
3. `rules.build_daily_quest(...)` turns those into a quest type, title, instruction, and reward.
4. The quest is returned by `GET /api/quest`.
5. The frontend shows the quest in the Level 3 panel with a "Mark quest done" button.

Quest types and rewards:
- `indoor` (2 stars): air is poor or the overall level is limit/avoid.
- `outdoor_window` (3 stars): a comfortable window exists.
- `indoor_gentle` (1 star): no comfortable window and air is not clearly bad.

## Comfort Streak

- The app tracks how many days in a row the user opens it.
- The streak is stored on the device only (localStorage key `sardi.streak`).
- The streak count shows in the header as a fire badge (🔥).
- Muffy celebrates when the user marks a quest as done.

## Why this is unique

- It ties a game mechanic (daily quest + streak) to real health-comfort guidance.
- It never claims that outdoor activity is safe. It only suggests a relatively more comfortable time.
- It uses no fake coins or gems. Rewards are real stars that feed the existing progress board.
- It works fully offline from AI: the quest is deterministic and explainable.

## Where the code lives

- Backend rule: `backend/rules.py` -> `build_daily_quest(...)`
- Backend endpoint: `backend/main.py` -> `GET /api/quest`
- Response model: `backend/models.py` -> `QuestResponse`
- Frontend UI: `frontend/app.js` (quest box in Level 3 panel, streak badge in header)
- Tests: `tests/test_api.py` -> `test_quest_returns_structure`, `test_quest_indoor_when_air_is_bad`
