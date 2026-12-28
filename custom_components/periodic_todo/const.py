"""Constants for the Periodic ToDo integration."""

from homeassistant.const import Platform

DOMAIN = "periodic_todo"
NAME = "Periodic ToDo"
VERSION = "0.1.0"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.SENSOR,
    Platform.TODO,
]

STORAGE_KEY = f"{DOMAIN}.tasks"
STORAGE_VERSION = 1
HISTORY_LIMIT = 20

SIGNAL_TASKS_CHANGED = f"{DOMAIN}_tasks_changed"

EVENT_DUE = f"{DOMAIN}_due"
EVENT_OVERDUE = f"{DOMAIN}_overdue"
EVENT_COMPLETED = f"{DOMAIN}_completed"
EVENT_REMINDER_SENT = f"{DOMAIN}_reminder_sent"

DEFAULT_REMINDER_INTERVAL_MINUTES = 24 * 60
DEFAULT_MAX_REMINDERS = 0
