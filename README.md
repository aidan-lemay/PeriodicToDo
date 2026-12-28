# Periodic ToDo

Periodic ToDo is a Home Assistant custom integration for reminders that restart on completion. A weekly, monthly, or six-month task becomes due again relative to the date it was completed, not the date it was originally due.

## Installation

Install the integration manually or through HACS.

1. Copy `custom_components/periodic_todo` into the Home Assistant `config/custom_components` directory, or add `https://github.com/aidan-lemay/PeriodicToDo` as a custom repository in HACS.
2. Restart Home Assistant.
3. Open **Settings > Devices & services > Add integration** and select **Periodic ToDo**.
4. Create tasks with the `periodic_todo.create` action.

Home Assistant 2026.11 and newer ship HACS as the built-in Marketplace ([HACS and the Marketplace](https://www.hacs.xyz/docs/marketplace/)).

## Schedules

A schedule is a mapping with `type` set to `interval` or `calendar`.

| Schedule | Mapping | Behavior |
| --- | --- | --- |
| Hours | `{"type": "interval", "every": 12, "unit": "hours"}` | Due after an exact duration. |
| Days | `{"type": "interval", "every": 30, "unit": "days"}` | Due after an exact 24-hour duration. |
| Weeks | `{"type": "interval", "every": 2, "unit": "weeks"}` | Due after an exact duration. |
| Months | `{"type": "interval", "every": 6, "unit": "months"}` | Due on the same local date and time up to six calendar months later. |
| Years | `{"type": "interval", "every": 1, "unit": "years"}` | Due on the same local date and time one calendar year later. |
| Daily | `{"type": "calendar", "rule": "daily", "time": "09:00"}` | Due at the next local `time` strictly after the anchor. |
| Weekly | `{"type": "calendar", "rule": "weekly", "weekdays": ["mon"], "time": "09:00"}` | Due on the next listed weekday at `time` strictly after the anchor. |
| Monthly | `{"type": "calendar", "rule": "monthly", "day": 31, "time": "09:00"}` | Due on `day` at `time` strictly after the anchor; the day clamps to the last day of shorter months. |

Scheduling rules:

1. The anchor is the last completion time. Before the first completion, the anchor is the creation time.
2. `first_due` sets an explicit initial due time and overrides the anchor calculation for the first cycle.
3. `periodic_todo.complete` sets the anchor to the completion time and recalculates the due time.
4. Month and year intervals use the Home Assistant local timezone. The day clamps to the last day of the target month. Local wall-clock time survives daylight saving changes.
5. Hour, day, and week intervals use fixed durations. One day is always 24 hours.
6. Calendar rules use the Home Assistant local timezone and return the next occurrence strictly after the anchor.

## Actions

All actions run without an admin requirement and work from scripts, automations, and the REST API (`/api/services/periodic_todo/<action>`).

| Action | Required fields | Optional fields | Result |
| --- | --- | --- | --- |
| `periodic_todo.create` | `name`, `schedule` | `task_id`, `first_due`, `enabled` | Creates a task. The task ID defaults to a slug of `name`. |
| `periodic_todo.update` | `task_id` | `name`, `schedule`, `enabled`, `due_at` | Updates fields. A new `schedule` recalculates the due time from the last completion, or from creation when never completed. `due_at` overrides the due time for the current cycle. |
| `periodic_todo.delete` | `task_id` | | Deletes the task and its entities. |
| `periodic_todo.complete` | `task_id` | `completed_at` | Restarts the timer from the completion time. `completed_at` accepts a past ISO 8601 time. |

`task_id` uses lowercase letters, digits, and underscores. Datetime fields accept ISO 8601 strings; naive values use the Home Assistant local timezone.

```yaml
action: periodic_todo.create
data:
  name: Clean gutters
  schedule:
    type: interval
    every: 6
    unit: months
```

```yaml
action: periodic_todo.complete
data:
  task_id: clean_gutters
```

## Entities

Each task creates a due sensor and an overdue binary sensor. Two global sensors summarize all tasks.

| Entity | Type | Meaning |
| --- | --- | --- |
| `sensor.periodic_todo_<task_id>` | Timestamp sensor | Due time. Attributes: `task_id`, `schedule`, `enabled`, `status`, `overdue`, `last_completed_at`, `completion_count`, `created_at`. |
| `binary_sensor.periodic_todo_<task_id>_overdue` | Problem binary sensor | On when the task is enabled and its due time has passed. |
| `sensor.periodic_todo_overdue_count` | Sensor | Number of enabled tasks that are due or overdue. |
| `sensor.periodic_todo_next_due` | Timestamp sensor | Earliest due time among enabled tasks. Attributes: `task_id`, `task_name`, `overdue`. |

The `status` attribute is `ok` before the due time, `due` from the due time onward, and `disabled` when the task is disabled.

## Development

The test suite uses Python 3.14 and the Home Assistant test harness pinned in `requirements_test.txt`.

1. Create the virtual environment with `uv venv --python 3.14 .venv`.
2. Install the test dependencies with `uv pip install --python .venv/bin/python -r requirements_test.txt`.
3. Run the tests with `.venv/bin/python -m pytest`.
