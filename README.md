# Periodic ToDo

Periodic ToDo is a Home Assistant custom integration for reminders that restart on completion. A weekly, monthly, or six-month task becomes due again relative to the date it was completed, not the date it was originally due.

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=aidan-lemay&repository=PeriodicToDo&category=integration)

## Installation

Install Periodic ToDo from the Home Assistant Marketplace, from HACS on Home Assistant 2026.11 or older, or manually. Home Assistant 2026.10.0 or newer is required.

### Home Assistant 2026.11 and newer (Marketplace)

Install the integration through the built-in Marketplace on Home Assistant 2026.11 and newer.

1. Open **Settings** > **Marketplace**.
2. Select **Add from link**, or select the Marketplace badge at the top of this page.
3. Enter `https://github.com/aidan-lemay/PeriodicToDo` or `aidan-lemay/PeriodicToDo`.
4. Select **Add** with type **Integration** when asked.
5. Open **Settings** > **Devices & services** > **Add integration** and select **Periodic ToDo**.
6. Open **Periodic ToDo** in the sidebar to create and manage tasks, scopes, and defaults.

### HACS on Home Assistant 2026.10 and older

Install the integration as a custom repository with HACS on earlier Home Assistant releases.

1. Open HACS.
2. Open the three-dot menu and select **Custom repositories**.
3. Enter `https://github.com/aidan-lemay/PeriodicToDo` with category **Integration**.
4. Install **Periodic ToDo** and restart Home Assistant.
5. Open **Settings** > **Devices & services** > **Add integration** and select **Periodic ToDo**.
6. Open **Periodic ToDo** in the sidebar to create and manage tasks, scopes, and defaults.

### Manual installation

Copy the integration files into the Home Assistant configuration directory.

1. Copy `custom_components/periodic_todo` into `<config>/custom_components/periodic_todo`.
2. Restart Home Assistant.
3. Open **Settings** > **Devices & services** > **Add integration** and select **Periodic ToDo**.
4. Open **Periodic ToDo** in the sidebar to create and manage tasks, scopes, and defaults.

Home Assistant 2026.11 and newer ship HACS as the built-in Marketplace ([HACS and the Marketplace](https://www.hacs.xyz/docs/marketplace/)).

## Sidebar panel

Use the sidebar panel to manage tasks, scopes, and reminder defaults without YAML. The integration adds a **Periodic ToDo** page at `/periodic_todo`; the page requires an administrator account.

1. Open **Periodic ToDo** in the sidebar.
2. Select **Add task** to set the name, schedule, first due time, scopes, reminder interval, max reminders, quiet hours, and enabled state.
3. Use **Complete**, **Snooze**, **Edit**, and **Delete** on each task.
4. Use **Add scope**, **Edit**, and **Delete** in the Scopes card to manage notification targets. Notify entities are listed from the current `notify.*` entities; additional entity IDs and legacy notify services use comma-separated text.
5. Use **Edit defaults** in the Reminder defaults card to set default scopes, interval, max reminders, and quiet hours.

Panel behavior:

1. The panel requires an administrator account. Non-admin users do not see it in the sidebar.
2. Task and scope changes apply immediately. The panel receives updates from automations, services, and the options flow.
3. Removing a scope does not edit existing tasks; tasks that reference the removed scope stop notifying through it and show `next_notification_at: null` until updated.
4. The page serves its script from `/periodic_todo_static/periodic-todo-panel.js`. The script loads from the integration directory with no external dependencies.
5. Services and the options flow continue to work and edit the same task and option data.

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

## Notifications

Scopes define reusable notification target sets. Tasks reference scope IDs and send one reminder to each defined scope.

1. Open **Settings > Devices & services > Periodic ToDo > Configure**.
2. Select **Add or update a scope**.
3. Enter the `scope_id`. Select notify entities, enter legacy notify services separated by commas, and enable persistent notifications as needed.
4. Select **Reminder defaults** to set default scopes, reminder interval, maximum reminders, and quiet hours.
5. Select **Remove a scope** to delete a scope. Tasks that reference it stop notifying through it.

Scope behavior:

| Scope field | Behavior |
| --- | --- |
| `notify_entities` | Calls `notify.send_message` with the listed notify entities as targets. Missing entities are skipped with a warning. |
| `notify_services` | Calls legacy `notify.<service>` actions such as `notify.mobile_app_aidan`. The `notify.` prefix is optional in configuration. Mobile app services named `mobile_app_*` receive notification tags and Done/Snooze action buttons. Missing services are skipped with a warning. |
| `persistent` | Creates a persistent notification with ID `periodic_todo_<task_id>`. Later reminders overwrite it. |

Reminder behavior:

1. The first reminder is due at the task due time.
2. Reminders repeat every `reminder_interval_minutes` while the task stays due. Sending stops after `max_reminders` sends; `0` means unlimited.
3. Quiet hours defer reminders inside the local quiet window to the end of that window. A task with no `quiet_hours` uses the configured default. Set equal start and end times on a task to disable quiet hours for it.
4. Completion resets the reminder count, clears the snooze, and dismisses the persistent notification.
5. `periodic_todo.snooze` dismisses the persistent notification, resets the reminder count, and suppresses reminders until the snooze expiry. Reminders restart at the expiry.
6. Tasks without a defined scope do not notify.
7. Reminder timestamps and counters persist across restarts. A restart does not resend an already-sent reminder.

## Actionable mobile notifications

Scopes that include a legacy Companion app service named `mobile_app_<device>` send reminders with a notification tag and two action buttons: **Done** and **Snooze**.

1. Add `mobile_app_<device>` under the scope's `notify_services` field, or in the sidebar panel under **Legacy notify services**. The `notify.` prefix is optional.
2. Modern `notify.<device>` entities in `notify_entities` receive plain push notifications only; Home Assistant's `notify.send_message` action does not accept action button data. To get both push and buttons, use the legacy `mobile_app_<device>` service alone. Using both the notify entity and the legacy service for the same device sends duplicate pushes.
3. Tapping **Done** completes the task, records the completion time, restarts the timer from that time, and clears the notification from the device.
4. Tapping **Snooze** snoozes the task for its `reminder_interval_minutes` value, resets the reminder sequence, and clears the notification. Reminders resume at the snooze expiry.
5. Traits:
   - Notification tag: `periodic_todo_<task_id>`. Repeat reminders use the same tag, so the device replaces the prior notification instead of stacking them.
   - Done action: `PERIODIC_TODO_DONE_<task_id>`.
   - Snooze action: `PERIODIC_TODO_SNOOZE_<task_id>`.
6. Action handling is automatic. The integration listens for the Companion app `mobile_app_notification_action` event and handles only actions with the task IDs in its own format. Do not add a second automation for the same action IDs.
7. Completing, skipping, snoozing, disabling, or deleting a task sends a `clear_notification` message with the task tag to the mobile app services in the task's scopes. Tapping a button on a notification for a deleted task is ignored.
8. Buttons require the Companion app with actionable notifications support. Older devices or other notify services still receive the text notification without buttons.

## Actions

All actions run without an admin requirement and work from scripts, automations, and the REST API (`/api/services/periodic_todo/<action>`).

| Action | Required fields | Optional fields | Result |
| --- | --- | --- | --- |
| `periodic_todo.create` | `name`, `schedule` | `task_id`, `first_due`, `enabled`, `scopes`, `reminder_interval_minutes`, `max_reminders`, `quiet_hours` | Creates a task. The task ID defaults to a slug of `name`. Omitted notification settings use the configured defaults. |
| `periodic_todo.update` | `task_id` | `name`, `schedule`, `enabled`, `due_at`, `scopes`, `reminder_interval_minutes`, `max_reminders`, `quiet_hours` | Updates fields. A new `schedule` recalculates the due time from the last completion, or from creation when never completed. `due_at` overrides the due time for the current cycle. `quiet_hours: null` clears a task override. An empty `scopes` list disables notifications. |
| `periodic_todo.delete` | `task_id` | | Deletes the task and its entities. |
| `periodic_todo.complete` | `task_id` | `completed_at` | Restarts the timer from the completion time. `completed_at` accepts a past ISO 8601 time. |
| `periodic_todo.snooze` | `task_id` | `until`, `minutes` | Provide exactly one of `until` (future ISO 8601) or `minutes`. Suppresses reminders and re-arms the sequence at the expiry. |
| `periodic_todo.skip` | `task_id` | | Advances to the next due time without recording a completion. Completion count and last completion stay unchanged. Resets snooze, reminder count, and last notified time. A future task advances one schedule period; an overdue task advances until the next due time is in the future. |
| `periodic_todo.list` | | | Returns `tasks`, `options`, and `time_zone`. Requires response data. |

Response data:

1. `create`, `update`, `complete`, `snooze`, and `skip` return `{"task": <task view>}` when called with response data enabled.
2. `delete` returns `{"task_id": <id>, "deleted": true}`.
3. `list` requires response data and returns the same shape as the panel snapshot: `tasks`, `options`, and `time_zone`. Each task view includes the stored task fields plus `status`, `overdue`, `next_notification_at`, and `quiet_hours_effective`.
4. Service actions accept response data in scripts with `response_variable`, in automations with response variables, and over the REST API.

`task_id` and scope IDs use lowercase letters, digits, and underscores. Datetime fields accept ISO 8601 strings; naive values use the Home Assistant local timezone. A task can only reference scopes that exist in the options; add the scope first. Status values are `ok`, `due`, `snoozed`, and `disabled`.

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

## Scripting with responses and events

Use response data and bus events to build routines around task status. Actions return task views, `list` returns all tasks and options, and events fire on state transitions.

List overdue tasks and act on the result:

```yaml
sequence:
  - action: periodic_todo.list
    response_variable: todo
  - if:
      - condition: template
        value_template: >-
          {{ todo.tasks | selectattr('status', 'eq', 'due') | list | length > 0 }}
    then:
      - action: notify.send_message
        target:
          entity_id: notify.phone
        data:
          message: >-
            Overdue: {{ todo.tasks | selectattr('status', 'eq', 'due')
            | map(attribute='name') | join(', ') }}
```

Create a task and capture its generated ID:

```yaml
sequence:
  - action: periodic_todo.create
    data:
      name: Replace smoke detector batteries
      schedule:
        type: interval
        every: 1
        unit: years
    response_variable: created
  - action: notify.send_message
    target:
      entity_id: notify.phone
    data:
      message: "Tracking {{ created.task.id }}, due {{ created.task.due_at }}"
```

### Events

The integration fires these events on the Home Assistant event bus for automations and scripts.

| Event | Fires when | Extra payload fields |
| --- | --- | --- |
| `periodic_todo_due` | A task enters `due` status, for example when the due time passes, when a task is created or updated with a past due time, or when a snooze ends while overdue. A task that stays due without snoozing fires it once per cycle. Tasks that are already due when Home Assistant starts do not fire this event. | Task event fields. |
| `periodic_todo_reminder_sent` | The reminder engine sends a reminder for a task. | Task event fields plus `notified_at`. `notification_count` reflects the reminder just sent. |
| `periodic_todo_overdue` | A repeat reminder is sent while the task stays incomplete, meaning `notification_count` is 2 or higher in the current sequence. | Same payload as `periodic_todo_reminder_sent`. |
| `periodic_todo_completed` | A task is completed through any entry point. | Task event fields plus `completed_at`. `due_at` and `last_completed_at` reflect the new cycle. |

Task event fields: `task_id`, `name`, `schedule`, `enabled`, `due_at`, `last_completed_at`, `completion_count`, `scopes`, `reminder_interval_minutes`, `max_reminders`, `quiet_hours`, `snoozed_until`, `last_notified_at`, and `notification_count`.

Example automation:

```yaml
triggers:
  - trigger: event
    event_type: periodic_todo_due
    event_data:
      task_id: clean_gutters
actions:
  - action: notify.send_message
    target:
      entity_id: notify.phone
    data:
      message: "{{ trigger.event.data.name }} is due."
```

## Entities

Each task creates a due sensor and an overdue binary sensor. Global entities summarize tasks and provide calendar and to-do dashboard views.

| Entity | Type | Meaning |
| --- | --- | --- |
| `sensor.periodic_todo_<task_id>` | Timestamp sensor | Due time. Attributes: `task_id`, `schedule`, `enabled`, `status`, `overdue`, `last_completed_at`, `completion_count`, `created_at`, `scopes`, `reminder_interval_minutes`, `max_reminders`, `quiet_hours`, `snoozed_until`, `last_notified_at`, `notification_count`, `next_notification_at`. |
| `binary_sensor.periodic_todo_<task_id>_overdue` | Problem binary sensor | On when the task is enabled, due, and not snoozed. Attributes: `task_id`, `enabled`, `due_at`, `snoozed_until`, `last_completed_at`. |
| `sensor.periodic_todo_overdue_count` | Sensor | Number of enabled tasks that are due and not snoozed. |
| `sensor.periodic_todo_next_due` | Timestamp sensor | Earliest due time among enabled tasks, including snoozed tasks. Attributes: `task_id`, `task_name`, `overdue`. |
| `calendar.periodic_todo` | Calendar | Due dates for enabled tasks. Overdue events extend to one hour from the current time so they stay visible on current views. Event descriptions include status, task ID, and completion count. `calendar.get_events` returns events for a requested range. |
| `todo.periodic_todo` | To-do list | Enabled tasks as incomplete items with due times and status descriptions, ordered by due time. Checking an item completes the task and advances its due time. Renaming an item renames the task. Item creation, deletion, moving, and due-date editing are not supported from the to-do entity; use the sidebar panel or actions. |

The `status` attribute is `ok` before the due time, `snoozed` while a due task is inside its snooze window, `due` when a task is due and not snoozed, and `disabled` when the task is disabled. `overdue` is true only in the `due` status. `next_notification_at` is `null` when reminders are disabled or exhausted, for example on a task with no defined scope or after reaching `max_reminders`.

## Dashboard cards

Use Home Assistant's built-in cards on any dashboard. The to-do list card is the interactive dashboard card for completing tasks; the calendar card shows due dates; the entities and markdown cards provide status alerts.

1. Interactive task list:

```yaml
type: todo-list
entity: todo.periodic_todo
```

2. Due dates:

```yaml
type: calendar
entities:
  - calendar.periodic_todo
initial_view: listWeek
```

3. Status summary:

```yaml
type: entities
title: Periodic ToDo
entities:
  - entity: sensor.periodic_todo_overdue_count
  - entity: sensor.periodic_todo_next_due
```

4. Overdue task alert:

```yaml
type: markdown
title: Overdue tasks
content: >-
  {% set overdue = states.sensor
    | selectattr('attributes.task_id', 'defined')
    | selectattr('attributes.overdue', 'eq', true)
    | list %}
  {% if overdue %}
  {% for task in overdue %}
  - {{ task.name }} (due {{ as_timestamp(task.state) | timestamp_custom('%Y-%m-%d %H:%M') }})
  {% endfor %}
  {% else %}
  No overdue tasks.
  {% endif %}
```

Checking an item in the to-do list card calls `todo.update_item` with status `completed`, which completes the task and restarts its timer. The item stays in the list with the new due time because tasks repeat. The calendar and to-do entities update on task changes; the calendar also wakes at the next due time.

## Support

Report bugs and request features through [GitHub issues](https://github.com/aidan-lemay/PeriodicToDo/issues). Release history is in [CHANGELOG.md](CHANGELOG.md); maintainer release steps are in [RELEASING.md](RELEASING.md).

## Development

The test suite uses Python 3.14 and the Home Assistant test harness pinned in `requirements_test.txt`.

1. Create the virtual environment with `uv venv --python 3.14 .venv`.
2. Install the test dependencies with `uv pip install --python .venv/bin/python -r requirements_test.txt`.
3. Run the tests with `.venv/bin/python -m pytest`.
