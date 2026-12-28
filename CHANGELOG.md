# Changelog

All notable changes to Periodic ToDo are recorded in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-28

Initial release. Periodic ToDo requires Home Assistant 2026.10.0 or newer.

### Added

- Recurring tasks with interval schedules (hours, days, weeks, months, years) and calendar schedules (daily, selected weekdays, day of month).
- Completion-based scheduling: completing a task restarts its timer from the completion time.
- Persistent task storage with completion history and timeless state across restarts.
- Notification scopes for notify entities, legacy notify services, and persistent notifications.
- Due reminders with repeat interval, maximum reminder count, quiet hours, and snooze.
- Sidebar panel for task, scope, and reminder default management with live updates.
- WebSocket API for panel commands and snapshots.
- Service actions `create`, `update`, `delete`, `complete`, `snooze`, `skip`, and `list`, with response data.
- Bus events `periodic_todo_due`, `periodic_todo_overdue`, `periodic_todo_reminder_sent`, and `periodic_todo_completed`.
- Actionable Companion app notifications with Done and Snooze buttons and automatic notification clearing.
- Per-task due sensors and overdue binary sensors, global overdue count and next due sensors.
- Calendar entity `calendar.periodic_todo` and to-do list entity `todo.periodic_todo`.
- Brand icon assets, Marketplace metadata, and HACS and hassfest validation workflows.
