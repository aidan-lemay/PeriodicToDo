/**
 * Periodic ToDo sidebar panel.
 * Plain custom element with no build step; styles use Home Assistant theme variables.
 */

const WEEKDAYS = [
  ["mon", "Mon"],
  ["tue", "Tue"],
  ["wed", "Wed"],
  ["thu", "Thu"],
  ["fri", "Fri"],
  ["sat", "Sat"],
  ["sun", "Sun"],
];

const UNITS = [
  ["hours", "Hours"],
  ["days", "Days"],
  ["weeks", "Weeks"],
  ["months", "Months"],
  ["years", "Years"],
];

const STATUS_LABELS = {
  ok: "OK",
  due: "Due",
  snoozed: "Snoozed",
  disabled: "Disabled",
};

const STYLE = `
:host {
  display: block;
  min-height: 100vh;
  background: var(--primary-background-color, #fafafa);
  color: var(--primary-text-color, #212121);
  font-family: var(--paper-font-body1_-_font-family, Roboto, Noto, sans-serif);
  font-size: 14px;
}
* { box-sizing: border-box; }
.page { max-width: 1080px; margin: 0 auto; padding: 16px 16px 48px; }
.header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
.header-left { display: flex; align-items: center; gap: 8px; min-width: 0; }
h1 { font-size: 24px; font-weight: 400; margin: 0; }
h2 { font-size: 18px; font-weight: 500; margin: 0; }
button {
  font: inherit;
  color: var(--primary-text-color);
  background: var(--card-background-color, #fff);
  border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
  border-radius: 6px;
  padding: 8px 14px;
  min-height: 36px;
  cursor: pointer;
}
button:hover { background: var(--secondary-background-color, rgba(0, 0, 0, 0.04)); }
button.primary {
  background: var(--primary-color, #03a9f4);
  border-color: var(--primary-color, #03a9f4);
  color: var(--text-primary-color, #fff);
}
button.primary:hover { filter: brightness(0.95); }
button.danger {
  color: var(--error-color, #db4437);
  border-color: var(--error-color, #db4437);
  background: transparent;
}
button:disabled { opacity: 0.5; cursor: default; }
.icon-btn {
  padding: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
}
.icon-btn svg { width: 24px; height: 24px; fill: currentColor; }
.card {
  background: var(--card-background-color, #fff);
  border-radius: var(--ha-card-border-radius, 12px);
  box-shadow: var(--ha-card-box-shadow, 0 2px 2px 0 rgba(0, 0, 0, 0.14));
  padding: 16px;
  margin-bottom: 16px;
}
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.section-body { display: flex; flex-direction: column; gap: 12px; }
.list { display: flex; flex-direction: column; gap: 10px; }
.item {
  border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
  border-radius: 8px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.item-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.item-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.task-name { font-size: 16px; font-weight: 500; overflow-wrap: anywhere; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; overflow-wrap: anywhere; }
.muted { color: var(--secondary-text-color, rgba(0, 0, 0, 0.54)); }
.meta { margin: 0; display: grid; grid-template-columns: minmax(120px, max-content) 1fr; gap: 4px 12px; }
.meta dt { color: var(--secondary-text-color, rgba(0, 0, 0, 0.54)); }
.meta dd { margin: 0; overflow-wrap: anywhere; }
.meta-line { color: var(--secondary-text-color, rgba(0, 0, 0, 0.54)); overflow-wrap: anywhere; font-size: 13px; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
.badge {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
  white-space: nowrap;
}
.status-ok { background: rgba(67, 160, 71, 0.15); color: var(--success-color, #43a047); }
.status-due { background: rgba(219, 68, 55, 0.15); color: var(--error-color, #db4437); }
.status-snoozed { background: rgba(255, 166, 0, 0.18); color: var(--warning-color, #ffa600); }
.status-disabled {
  background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
  color: var(--secondary-text-color, rgba(0, 0, 0, 0.54));
}
.banner { padding: 10px 14px; border-radius: 8px; margin-bottom: 12px; }
.banner.error {
  background: rgba(219, 68, 55, 0.12);
  color: var(--error-color, #db4437);
  border: 1px solid rgba(219, 68, 55, 0.35);
}
.field { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.field-label { font-size: 12px; color: var(--secondary-text-color, rgba(0, 0, 0, 0.54)); }
.hint { font-size: 12px; color: var(--secondary-text-color, rgba(0, 0, 0, 0.54)); }
input[type="text"],
input[type="number"],
input[type="time"],
input[type="datetime-local"],
select {
  font: inherit;
  color: var(--primary-text-color);
  background: var(--card-background-color, #fff);
  border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.3));
  border-radius: 6px;
  padding: 8px 10px;
  min-height: 36px;
  width: 100%;
}
input:focus, select:focus, button:focus-visible {
  outline: 2px solid var(--primary-color, #03a9f4);
  outline-offset: 1px;
}
.check { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; padding: 4px 0; }
.check input { width: 18px; height: 18px; margin: 0; accent-color: var(--primary-color, #03a9f4); }
.checks { display: flex; flex-wrap: wrap; gap: 4px 16px; }
.row { display: flex; gap: 12px; flex-wrap: wrap; }
.row > .field { flex: 1 1 160px; }
.form-grid { display: flex; flex-direction: column; gap: 12px; min-width: min(380px, 80vw); }
dialog.dialog {
  border: none;
  border-radius: 12px;
  padding: 0;
  background: var(--card-background-color, #fff);
  color: var(--primary-text-color);
  box-shadow: var(--ha-card-box-shadow, 0 4px 24px rgba(0, 0, 0, 0.3));
  max-width: min(520px, 92vw);
  max-height: 90vh;
  width: 100%;
}
dialog.dialog::backdrop { background: rgba(0, 0, 0, 0.45); }
.dialog-form { padding: 16px; display: flex; flex-direction: column; gap: 12px; overflow-y: auto; max-height: 88vh; }
.dialog-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
.error-text { color: var(--error-color, #db4437); margin: 0; }
[hidden] { display: none !important; }
@media (max-width: 600px) {
  .page { padding: 12px 12px 32px; }
  h1 { font-size: 20px; }
  .meta { grid-template-columns: 1fr; gap: 2px; }
  .meta dd { margin-bottom: 6px; }
}
`;

function appendChildren(el, children) {
  for (const child of children) {
    if (child === null || child === undefined || child === false) {
      continue;
    }
    if (Array.isArray(child)) {
      appendChildren(el, child);
    } else if (child instanceof Node) {
      el.append(child);
    } else {
      el.append(document.createTextNode(String(child)));
    }
  }
}

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) {
        continue;
      }
      if (key === "class") {
        el.className = value;
      } else if (key.startsWith("on") && typeof value === "function") {
        el.addEventListener(key.slice(2), value);
      } else if (
        key === "value" ||
        key === "checked" ||
        key === "disabled" ||
        key === "readOnly" ||
        key === "hidden"
      ) {
        el[key] = value;
      } else if (value === true) {
        el.setAttribute(key, "");
      } else {
        el.setAttribute(key, String(value));
      }
    }
  }
  appendChildren(el, children);
  return el;
}

function inputEl(type, value, attrs = {}) {
  const el = h("input", { type, ...attrs });
  if (value !== undefined && value !== null) {
    el.value = String(value);
  }
  return el;
}

function selectEl(options, value, attrs = {}) {
  const el = h("select", attrs);
  for (const [optValue, label] of options) {
    el.append(h("option", { value: optValue }, label));
  }
  el.value =
    value !== undefined && value !== null
      ? String(value)
      : String(options[0]?.[0] ?? "");
  return el;
}

function checkbox(label, checked) {
  const box = h("input", { type: "checkbox" });
  box.checked = Boolean(checked);
  return { box, el: h("label", { class: "check" }, box, h("span", {}, label)) };
}

function field(label, control, hint) {
  return h(
    "label",
    { class: "field" },
    h("span", { class: "field-label" }, label),
    control,
    hint ? h("span", { class: "hint" }, hint) : null,
  );
}

function fieldGroup(label, children, hint) {
  return h(
    "div",
    { class: "field" },
    h("span", { class: "field-label" }, label),
    children,
    hint ? h("span", { class: "hint" }, hint) : null,
  );
}

function meta(label, value) {
  return [h("dt", {}, label), h("dd", {}, value)];
}

function timeValue(input) {
  const value = String(input?.value || "");
  return value.length >= 5 ? value.slice(0, 5) : value;
}

function splitList(value) {
  return String(value || "")
    .split(/[,\n]+/)
    .map((part) => part.trim())
    .filter(Boolean);
}

class PeriodicTodoPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._narrow = false;
    this._panel = null;
    this._snapshot = null;
    this._unsub = null;
    this._connecting = false;
    this._seq = 0;
    this._activeDialog = null;
    this._buildShell();
  }

  set hass(hass) {
    this._hass = hass;
    this._updateMenuButton();
    if (hass && this.isConnected && !this._unsub) {
      this._connect();
    }
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = Boolean(narrow);
    this._updateMenuButton();
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    if (this._hass) {
      this._connect();
    }
  }

  disconnectedCallback() {
    if (this._unsub) {
      this._unsub();
      this._unsub = null;
    }
    this._closeDialog();
  }

  _buildShell() {
    const style = document.createElement("style");
    style.textContent = STYLE;

    this._menuBtn = h("button", {
      type: "button",
      class: "icon-btn menu-btn",
      "aria-label": "Open menu",
      hidden: true,
    });
    this._menuBtn.innerHTML =
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z"></path></svg>';
    this._menuBtn.addEventListener("click", () => {
      this.dispatchEvent(
        new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }),
      );
    });

    this._errorEl = h("div", { class: "banner error", role: "alert", hidden: true });
    this._tasksEl = h("div", { class: "section-body" });
    this._scopesEl = h("div", { class: "section-body" });
    this._defaultsEl = h("div", { class: "section-body" });
    this._dialogsEl = h("div");

    const header = h(
      "header",
      { class: "header" },
      h("div", { class: "header-left" }, this._menuBtn, h("h1", {}, "Periodic ToDo")),
      h(
        "button",
        {
          type: "button",
          class: "primary",
          onclick: () => this._openTaskDialog(null),
        },
        "Add task",
      ),
    );

    const tasksCard = h(
      "section",
      { class: "card" },
      h("div", { class: "card-head" }, h("h2", {}, "Tasks")),
      this._tasksEl,
    );
    const scopesCard = h(
      "section",
      { class: "card" },
      h(
        "div",
        { class: "card-head" },
        h("h2", {}, "Scopes"),
        h(
          "button",
          { type: "button", onclick: () => this._openScopeDialog(null) },
          "Add scope",
        ),
      ),
      this._scopesEl,
    );
    const defaultsCard = h(
      "section",
      { class: "card" },
      h(
        "div",
        { class: "card-head" },
        h("h2", {}, "Reminder defaults"),
        h(
          "button",
          { type: "button", onclick: () => this._openDefaultsDialog() },
          "Edit defaults",
        ),
      ),
      this._defaultsEl,
    );

    this._root = h(
      "div",
      { class: "page" },
      this._errorEl,
      header,
      tasksCard,
      scopesCard,
      defaultsCard,
      this._dialogsEl,
    );
    this.shadowRoot.append(style, this._root);
  }

  _updateMenuButton() {
    if (!this._menuBtn) {
      return;
    }
    const alwaysHidden = this._hass?.dockedSidebar === "always_hidden";
    this._menuBtn.hidden = !(this._narrow || alwaysHidden);
  }

  async _connect() {
    if (this._unsub || this._connecting || !this._hass) {
      return;
    }
    this._connecting = true;
    try {
      if (this._hass.connection?.subscribeMessage) {
        try {
          const unsub = await this._hass.connection.subscribeMessage(
            () => this._loadSnapshot(),
            { type: "periodic_todo/subscribe" },
          );
          if (!this.isConnected) {
            unsub();
            return;
          }
          this._unsub = unsub;
        } catch (err) {
          this._unsub = null;
          this._showError(err?.message || "Failed to subscribe to updates.");
        }
      }
      await this._loadSnapshot();
    } finally {
      this._connecting = false;
    }
  }

  async _loadSnapshot() {
    if (!this._hass?.callWS) {
      return;
    }
    const seq = ++this._seq;
    try {
      const snapshot = await this._hass.callWS({ type: "periodic_todo/snapshot" });
      if (seq !== this._seq) {
        return;
      }
      this._snapshot = snapshot;
      this._clearError();
    } catch (err) {
      if (seq !== this._seq) {
        return;
      }
      this._showError(err?.message || "Failed to load Periodic ToDo data.");
    }
    this._renderData();
  }

  _renderData() {
    if (!this.isConnected) {
      return;
    }
    this._renderTasks();
    this._renderScopes();
    this._renderDefaults();
  }

  _showError(message) {
    this._errorEl.textContent = message;
    this._errorEl.hidden = false;
  }

  _clearError() {
    this._errorEl.textContent = "";
    this._errorEl.hidden = true;
  }

  _tz() {
    return this._snapshot?.time_zone || this._hass?.config?.time_zone || undefined;
  }

  _locale() {
    return this._hass?.locale?.language || undefined;
  }

  _fmtDate(iso) {
    if (!iso) {
      return "—";
    }
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) {
      return String(iso);
    }
    try {
      return new Intl.DateTimeFormat(this._locale(), {
        timeZone: this._tz(),
        dateStyle: "medium",
        timeStyle: "short",
      }).format(date);
    } catch (_) {
      return date.toLocaleString();
    }
  }

  _toInput(iso) {
    if (!iso) {
      return "";
    }
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) {
      return "";
    }
    try {
      const parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: this._tz(),
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      }).formatToParts(date);
      const map = {};
      for (const part of parts) {
        map[part.type] = part.value;
      }
      return `${map.year}-${map.month}-${map.day}T${map.hour}:${map.minute}`;
    } catch (_) {
      return "";
    }
  }

  _relative(iso) {
    if (!iso) {
      return "";
    }
    const target = Date.parse(iso);
    if (Number.isNaN(target)) {
      return "";
    }
    const diff = target - Date.now();
    const abs = Math.abs(diff);
    const future = diff >= 0;
    const day = 86400000;
    const hour = 3600000;
    const minute = 60000;
    let text;
    if (abs >= day) {
      const days = Math.floor(abs / day);
      const hours = Math.floor((abs % day) / hour);
      text = hours ? `${days}d ${hours}h` : `${days}d`;
    } else if (abs >= hour) {
      const hours = Math.floor(abs / hour);
      const mins = Math.floor((abs % hour) / minute);
      text = mins ? `${hours}h ${mins}m` : `${hours}h`;
    } else if (abs >= minute) {
      text = `${Math.floor(abs / minute)}m`;
    } else {
      text = "<1m";
    }
    return future ? `in ${text}` : `${text} ago`;
  }

  async _run(fn) {
    try {
      await fn();
      await this._loadSnapshot();
    } catch (err) {
      this._showError(err?.message || "Action failed.");
    }
  }

  _closeDialog() {
    const dialog = this._activeDialog;
    this._activeDialog = null;
    if (!dialog) {
      return;
    }
    try {
      dialog.close();
    } catch (_) {
      dialog.removeAttribute("open");
    }
    dialog.remove();
  }

  _dialog({ title, submitLabel = "Save", build, onSubmit }) {
    this._closeDialog();
    const errorEl = h("p", { class: "error-text", role: "alert", hidden: true });
    const cancelBtn = h(
      "button",
      { type: "button", onclick: () => this._closeDialog() },
      "Cancel",
    );
    const submitBtn = h("button", { type: "submit", class: "primary" }, submitLabel);
    const form = h(
      "form",
      { class: "dialog-form", novalidate: true },
      h("h2", {}, title),
      errorEl,
      build(),
      h("div", { class: "dialog-actions" }, cancelBtn, submitBtn),
    );
    const dialog = h("dialog", { class: "dialog" }, form);
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      errorEl.hidden = true;
      submitBtn.disabled = true;
      try {
        await onSubmit();
        if (this._activeDialog === dialog) {
          this._closeDialog();
        }
        await this._loadSnapshot();
      } catch (err) {
        errorEl.textContent = err?.message || "Request failed.";
        errorEl.hidden = false;
      } finally {
        submitBtn.disabled = false;
      }
    });
    dialog.addEventListener("cancel", (ev) => {
      ev.preventDefault();
      this._closeDialog();
    });
    this._dialogsEl.append(dialog);
    this._activeDialog = dialog;
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
    return dialog;
  }

  _renderTasks() {
    this._tasksEl.replaceChildren();
    const tasks = this._snapshot?.tasks || [];
    if (!tasks.length) {
      this._tasksEl.append(
        h(
          "p",
          { class: "muted" },
          this._snapshot
            ? "No tasks yet. Select Add task to create one."
            : "No data loaded.",
        ),
      );
      return;
    }
    const list = h("div", { class: "list" });
    for (const task of tasks) {
      list.append(this._renderTaskRow(task));
    }
    this._tasksEl.append(list);
  }

  _renderTaskRow(task) {
    const scopeText = (task.scopes || []).length ? task.scopes.join(", ") : "none";
    const reminderText = task.max_reminders
      ? `${task.notification_count} of ${task.max_reminders} sent`
      : `${task.notification_count} sent (unlimited)`;
    const effectiveQuiet = task.quiet_hours_effective;
    const quiet = !effectiveQuiet
      ? "none"
      : effectiveQuiet.start === effectiveQuiet.end
        ? "disabled"
        : `${effectiveQuiet.start}–${effectiveQuiet.end}`;
    const details = h(
      "dl",
      { class: "meta" },
      meta("Due", `${this._fmtDate(task.due_at)} (${this._relative(task.due_at)})`),
      meta(
        "Next notification",
        task.next_notification_at
          ? `${this._fmtDate(task.next_notification_at)} (${this._relative(task.next_notification_at)})`
          : "none",
      ),
      meta(
        "Last completed",
        task.last_completed_at
          ? `${this._fmtDate(task.last_completed_at)} (${this._relative(task.last_completed_at)})`
          : "never",
      ),
      meta("Completed", `${task.completion_count} time${task.completion_count === 1 ? "" : "s"}`),
      meta("Scopes", scopeText),
      meta("Reminders", reminderText),
      meta("Quiet hours", quiet),
      task.snoozed_until && task.status === "snoozed"
        ? meta("Snoozed until", this._fmtDate(task.snoozed_until))
        : null,
    );
    const actions = h(
      "div",
      { class: "actions" },
      h(
        "button",
        {
          type: "button",
          class: "primary",
          onclick: () =>
            this._run(() =>
              this._hass.callWS({
                type: "periodic_todo/complete_task",
                task_id: task.id,
              }),
            ),
        },
        "Complete",
      ),
      h(
        "button",
        { type: "button", onclick: () => this._openSnoozeDialog(task) },
        "Snooze",
      ),
      h(
        "button",
        { type: "button", onclick: () => this._openTaskDialog(task) },
        "Edit",
      ),
      h(
        "button",
        { type: "button", class: "danger", onclick: () => this._confirmDeleteTask(task) },
        "Delete",
      ),
    );
    return h(
      "article",
      { class: "item" },
      h(
        "div",
        { class: "item-head" },
        h(
          "div",
          { class: "item-title" },
          h("span", { class: "task-name" }, task.name),
          h(
            "span",
            { class: `badge status-${task.status}` },
            STATUS_LABELS[task.status] || task.status,
          ),
        ),
        h("span", { class: "muted mono" }, task.id),
      ),
      details,
      actions,
    );
  }

  _openTaskDialog(task) {
    const editing = Boolean(task);
    const options = this._snapshot?.options || {
      scopes: {},
      default_scopes: [],
      default_reminder_interval_minutes: 1440,
      default_max_reminders: 0,
      default_quiet_hours: null,
    };
    const schedule = task?.schedule || { type: "interval", every: 1, unit: "days" };
    const scopeIds = Object.keys(options.scopes || {}).sort();
    const selectedScopes = new Set(task ? task.scopes : options.default_scopes || []);
    const quiet = task?.quiet_hours ?? null;
    let quietMode = "inherit";
    let quietStart = "22:00";
    let quietEnd = "07:00";
    if (quiet) {
      if (quiet.start === quiet.end) {
        quietMode = "disabled";
      } else {
        quietMode = "custom";
        quietStart = quiet.start;
        quietEnd = quiet.end;
      }
    }

    const nameInput = inputEl("text", task?.name || "");
    const idInput = editing ? null : inputEl("text", "");
    const scheduleType = selectEl(
      [
        ["interval", "Every interval"],
        ["daily", "Every day"],
        ["weekly", "Days of week"],
        ["monthly", "Day of month"],
      ],
      schedule.type === "calendar" ? schedule.rule : "interval",
    );
    const everyInput = inputEl(
      "number",
      schedule.type === "interval" ? schedule.every : 1,
      { min: 1, step: 1 },
    );
    const unitSelect = selectEl(
      UNITS,
      schedule.type === "interval" ? schedule.unit : "days",
    );
    const timeInput = inputEl(
      "time",
      schedule.type === "calendar" ? schedule.time : "09:00",
    );
    const weekdayBoxes = WEEKDAYS.map(([value, label]) => ({
      value,
      ...checkbox(
        label,
        schedule.type === "calendar" && schedule.rule === "weekly"
          ? (schedule.weekdays || []).includes(value)
          : false,
      ),
    }));
    const dayInput = inputEl(
      "number",
      schedule.type === "calendar" && schedule.rule === "monthly" ? schedule.day : 1,
      { min: 1, max: 31, step: 1 },
    );
    const dueInput = inputEl("datetime-local", "");
    const enabledBox = checkbox("Enabled", task ? task.enabled : true);
    const scopeBoxes = scopeIds.map((scopeId) => ({
      scopeId,
      ...checkbox(scopeId, selectedScopes.has(scopeId)),
    }));
    const intervalInput = inputEl(
      "number",
      task?.reminder_interval_minutes ?? options.default_reminder_interval_minutes ?? 1440,
      { min: 1, step: 1 },
    );
    const maxInput = inputEl(
      "number",
      task?.max_reminders ?? options.default_max_reminders ?? 0,
      { min: 0, step: 1 },
    );
    const quietSelect = selectEl(
      [
        ["inherit", "Inherit default"],
        ["custom", "Custom window"],
        ["disabled", "Disabled for this task"],
      ],
      quietMode,
    );
    const quietStartInput = inputEl("time", quietStart);
    const quietEndInput = inputEl("time", quietEnd);
    const customQuiet = h(
      "div",
      { class: "row", hidden: quietMode !== "custom" },
      field("Quiet start", quietStartInput),
      field("Quiet end", quietEndInput),
    );
    quietSelect.addEventListener("change", () => {
      customQuiet.hidden = quietSelect.value !== "custom";
    });

    const intervalGroup = h(
      "div",
      { class: "row", hidden: scheduleType.value !== "interval" },
      field("Every", everyInput),
      field("Unit", unitSelect),
    );
    const calendarGroup = h(
      "div",
      { class: "row", hidden: scheduleType.value === "interval" },
      field("Local time", timeInput),
    );
    const weeklyGroup = h(
      "div",
      { class: "field", hidden: scheduleType.value !== "weekly" },
      h("span", { class: "field-label" }, "Weekdays"),
      h("div", { class: "checks" }, weekdayBoxes.map((item) => item.el)),
    );
    const monthlyGroup = h(
      "div",
      { class: "row", hidden: scheduleType.value !== "monthly" },
      field("Day of month", dayInput),
    );
    const syncSchedule = () => {
      const value = scheduleType.value;
      intervalGroup.hidden = value !== "interval";
      calendarGroup.hidden = value === "interval";
      weeklyGroup.hidden = value !== "weekly";
      monthlyGroup.hidden = value !== "monthly";
    };
    scheduleType.addEventListener("change", syncSchedule);

    const scopeField = fieldGroup(
      "Scopes",
      scopeBoxes.length
        ? h("div", { class: "checks" }, scopeBoxes.map((item) => item.el))
        : h(
            "span",
            { class: "hint" },
            "No scopes defined yet. Add a scope below to enable reminders.",
          ),
    );

    const build = () =>
      h(
        "div",
        { class: "form-grid" },
        field("Name", nameInput),
        editing
          ? null
          : field("Task ID", idInput, "Optional. Lowercase letters, digits, and underscores."),
        field("Schedule", scheduleType),
        intervalGroup,
        calendarGroup,
        weeklyGroup,
        monthlyGroup,
        editing
          ? field(
              "Due override",
              dueInput,
              `Current due: ${this._fmtDate(task.due_at)}. Leave blank to keep it.`,
            )
          : field("First due", dueInput, "Leave blank to schedule from now."),
        enabledBox.el,
        scopeField,
        h(
          "div",
          { class: "row" },
          field("Reminder interval (minutes)", intervalInput),
          field("Max reminders (0 unlimited)", maxInput),
        ),
        field("Quiet hours", quietSelect),
        customQuiet,
      );

    this._dialog({
      title: editing ? "Edit task" : "Add task",
      submitLabel: editing ? "Save" : "Create",
      build,
      onSubmit: async () => {
        const name = nameInput.value.trim();
        if (!name) {
          throw new Error("Name is required.");
        }
        const type = scheduleType.value;
        let scheduleObj;
        if (type === "interval") {
          const every = Number(everyInput.value);
          if (!Number.isInteger(every) || every < 1) {
            throw new Error("Interval must be a whole number of at least 1.");
          }
          scheduleObj = { type: "interval", every, unit: unitSelect.value };
        } else {
          const time = timeValue(timeInput);
          if (!time) {
            throw new Error("Time is required.");
          }
          if (type === "daily") {
            scheduleObj = { type: "calendar", rule: "daily", time };
          } else if (type === "weekly") {
            const weekdays = weekdayBoxes
              .filter((item) => item.box.checked)
              .map((item) => item.value);
            if (!weekdays.length) {
              throw new Error("Select at least one weekday.");
            }
            scheduleObj = { type: "calendar", rule: "weekly", time, weekdays };
          } else {
            const day = Number(dayInput.value);
            if (!Number.isInteger(day) || day < 1 || day > 31) {
              throw new Error("Day of month must be between 1 and 31.");
            }
            scheduleObj = { type: "calendar", rule: "monthly", time, day };
          }
        }
        const interval = Number(intervalInput.value);
        if (!Number.isInteger(interval) || interval < 1) {
          throw new Error("Reminder interval must be a whole number of at least 1 minute.");
        }
        const maxReminders = Number(maxInput.value);
        if (!Number.isInteger(maxReminders) || maxReminders < 0) {
          throw new Error("Max reminders must be 0 or a positive whole number.");
        }
        let quietHours = null;
        if (quietSelect.value === "disabled") {
          quietHours = { start: "00:00", end: "00:00" };
        } else if (quietSelect.value === "custom") {
          const start = timeValue(quietStartInput);
          const end = timeValue(quietEndInput);
          if (!start || !end) {
            throw new Error("Both quiet hour times are required.");
          }
          quietHours = { start, end };
        }
        const payload = {
          name,
          schedule: scheduleObj,
          enabled: enabledBox.box.checked,
          scopes: scopeBoxes.filter((item) => item.box.checked).map((item) => item.scopeId),
          reminder_interval_minutes: interval,
          max_reminders: maxReminders,
          quiet_hours: quietHours,
        };
        if (editing) {
          if (dueInput.value) {
            payload.due_at = dueInput.value;
          }
          await this._hass.callWS({
            type: "periodic_todo/update_task",
            task_id: task.id,
            ...payload,
          });
        } else {
          const taskId = idInput.value.trim();
          if (taskId) {
            payload.task_id = taskId;
          }
          if (dueInput.value) {
            payload.first_due = dueInput.value;
          }
          await this._hass.callWS({ type: "periodic_todo/create_task", ...payload });
        }
      },
    });
  }

  _openSnoozeDialog(task) {
    const minutesInput = inputEl("number", 60, { min: 1, step: 1 });
    const untilInput = inputEl("datetime-local", "");
    this._dialog({
      title: `Snooze ${task.name}`,
      submitLabel: "Snooze",
      build: () =>
        h(
          "div",
          { class: "form-grid" },
          field("Minutes", minutesInput, "Used unless an until time is set."),
          field(
            "Or until",
            untilInput,
            "Home Assistant local time. Overrides minutes when set.",
          ),
        ),
      onSubmit: async () => {
        const payload = { type: "periodic_todo/snooze_task", task_id: task.id };
        if (untilInput.value) {
          payload.until = untilInput.value;
        } else {
          const minutes = Number(minutesInput.value);
          if (!Number.isInteger(minutes) || minutes < 1) {
            throw new Error("Minutes must be a whole number of at least 1.");
          }
          payload.minutes = minutes;
        }
        await this._hass.callWS(payload);
      },
    });
  }

  _confirmDeleteTask(task) {
    this._dialog({
      title: "Delete task",
      submitLabel: "Delete",
      build: () =>
        h(
          "p",
          {},
          `Delete "${task.name}" and its entities? This cannot be undone.`,
        ),
      onSubmit: async () => {
        await this._hass.callWS({
          type: "periodic_todo/delete_task",
          task_id: task.id,
        });
      },
    });
  }

  _renderScopes() {
    this._scopesEl.replaceChildren();
    const scopes = this._snapshot?.options?.scopes || {};
    const ids = Object.keys(scopes).sort();
    if (!ids.length) {
      this._scopesEl.append(
        h(
          "p",
          { class: "muted" },
          "No scopes yet. Select Add scope to define where reminders go.",
        ),
      );
      return;
    }
    const list = h("div", { class: "list" });
    for (const id of ids) {
      const scope = scopes[id];
      const targets = [];
      if (scope.notify_entities?.length) {
        targets.push(`Entities: ${scope.notify_entities.join(", ")}`);
      }
      if (scope.notify_services?.length) {
        targets.push(`Services: ${scope.notify_services.join(", ")}`);
      }
      if (scope.persistent) {
        targets.push("Persistent notification");
      }
      list.append(
        h(
          "article",
          { class: "item" },
          h(
            "div",
            { class: "item-head" },
            h("div", { class: "item-title" }, h("span", { class: "task-name" }, id)),
          ),
          h("div", { class: "meta-line" }, targets.join(" · ")),
          h(
            "div",
            { class: "actions" },
            h(
              "button",
              { type: "button", onclick: () => this._openScopeDialog(id) },
              "Edit",
            ),
            h(
              "button",
              {
                type: "button",
                class: "danger",
                onclick: () => this._confirmDeleteScope(id),
              },
              "Delete",
            ),
          ),
        ),
      );
    }
    this._scopesEl.append(list);
  }

  _openScopeDialog(scopeId) {
    const options = this._snapshot?.options || { scopes: {} };
    const existing = scopeId ? options.scopes?.[scopeId] : null;
    const notifyEntities = Object.keys(this._hass?.states || {})
      .filter((id) => id.startsWith("notify."))
      .sort();
    const knownEntities = new Set(notifyEntities);
    const selected = new Set(existing?.notify_entities || []);
    for (const entityId of selected) {
      if (!knownEntities.has(entityId)) {
        notifyEntities.push(entityId);
        knownEntities.add(entityId);
      }
    }
    notifyEntities.sort();

    const idInput = inputEl("text", scopeId || "", {
      readOnly: Boolean(scopeId),
    });
    const entityBoxes = notifyEntities.map((entityId) => ({
      entityId,
      ...checkbox(entityId, selected.has(entityId)),
    }));
    const extraEntities = inputEl("text", "");
    const servicesInput = inputEl(
      "text",
      (existing?.notify_services || []).join(", "),
    );
    const persistentBox = checkbox(
      "Send a persistent notification",
      existing?.persistent ?? false,
    );

    this._dialog({
      title: scopeId ? `Edit scope ${scopeId}` : "Add scope",
      submitLabel: "Save",
      build: () =>
        h(
          "div",
          { class: "form-grid" },
          field(
            "Scope ID",
            idInput,
            scopeId
              ? "Scope IDs cannot be changed. Delete and recreate to rename."
              : "Lowercase letters, digits, and underscores.",
          ),
          fieldGroup(
            "Notify entities",
            entityBoxes.length
              ? h("div", { class: "checks" }, entityBoxes.map((item) => item.el))
              : h(
                  "span",
                  { class: "hint" },
                  "No notify entities found in Home Assistant.",
                ),
          ),
          field(
            "Additional notify entities",
            extraEntities,
            "Comma-separated notify.<name> IDs not listed above.",
          ),
          field(
            "Legacy notify services",
            servicesInput,
            "Comma-separated service names, with or without the notify. prefix. mobile_app_* services receive Done and Snooze action buttons.",
          ),
          persistentBox.el,
        ),
      onSubmit: async () => {
        const id = idInput.value.trim();
        if (id.length > 64 || !/^[a-z0-9][a-z0-9_]*$/.test(id)) {
          throw new Error(
            "Scope ID must start with a lowercase letter or digit and contain only lowercase letters, digits, and underscores.",
          );
        }
        const entities = [
          ...entityBoxes.filter((item) => item.box.checked).map((item) => item.entityId),
          ...splitList(extraEntities.value),
        ];
        const services = splitList(servicesInput.value);
        const persistent = persistentBox.box.checked;
        if (!entities.length && !services.length && !persistent) {
          throw new Error(
            "Choose at least one notify entity, service, or the persistent notification.",
          );
        }
        const nextOptions = JSON.parse(JSON.stringify(options));
        nextOptions.scopes = nextOptions.scopes || {};
        nextOptions.scopes[id] = {
          notify_entities: Array.from(new Set(entities)).sort(),
          notify_services: Array.from(new Set(services)).sort(),
          persistent,
        };
        nextOptions.default_scopes = nextOptions.default_scopes || [];
        await this._hass.callWS({
          type: "periodic_todo/save_options",
          options: nextOptions,
        });
      },
    });
  }

  _confirmDeleteScope(scopeId) {
    const options = JSON.parse(JSON.stringify(this._snapshot?.options || {}));
    this._dialog({
      title: `Delete scope ${scopeId}`,
      submitLabel: "Delete",
      build: () =>
        h(
          "p",
          {},
          `Delete scope "${scopeId}"? Tasks that reference it stop sending reminders through it until updated.`,
        ),
      onSubmit: async () => {
        const nextOptions = JSON.parse(JSON.stringify(options));
        nextOptions.scopes = nextOptions.scopes || {};
        delete nextOptions.scopes[scopeId];
        nextOptions.default_scopes = (nextOptions.default_scopes || []).filter(
          (id) => id !== scopeId,
        );
        await this._hass.callWS({
          type: "periodic_todo/save_options",
          options: nextOptions,
        });
      },
    });
  }

  _renderDefaults() {
    this._defaultsEl.replaceChildren();
    const options = this._snapshot?.options;
    if (!options) {
      this._defaultsEl.append(h("p", { class: "muted" }, "No data loaded."));
      return;
    }
    const quiet = options.default_quiet_hours;
    this._defaultsEl.append(
      h(
        "dl",
        { class: "meta" },
        meta(
          "Default scopes",
          (options.default_scopes || []).length
            ? options.default_scopes.join(", ")
            : "none",
        ),
        meta("Reminder interval", `${options.default_reminder_interval_minutes} minutes`),
        meta(
          "Max reminders",
          options.default_max_reminders
            ? String(options.default_max_reminders)
            : "unlimited (0)",
        ),
        meta("Quiet hours", quiet ? `${quiet.start}–${quiet.end}` : "none"),
      ),
    );
  }

  _openDefaultsDialog() {
    const options = JSON.parse(
      JSON.stringify(
        this._snapshot?.options || {
          scopes: {},
          default_scopes: [],
          default_reminder_interval_minutes: 1440,
          default_max_reminders: 0,
          default_quiet_hours: null,
        },
      ),
    );
    const scopeIds = Object.keys(options.scopes || {}).sort();
    const defaultBoxes = scopeIds.map((scopeId) => ({
      scopeId,
      ...checkbox(scopeId, (options.default_scopes || []).includes(scopeId)),
    }));
    const intervalInput = inputEl(
      "number",
      options.default_reminder_interval_minutes ?? 1440,
      { min: 1, step: 1 },
    );
    const maxInput = inputEl("number", options.default_max_reminders ?? 0, {
      min: 0,
      step: 1,
    });
    const quietEnabled = checkbox(
      "Enable default quiet hours",
      Boolean(options.default_quiet_hours),
    );
    const quietStart = inputEl(
      "time",
      options.default_quiet_hours?.start || "22:00",
    );
    const quietEnd = inputEl("time", options.default_quiet_hours?.end || "07:00");
    const quietRow = h(
      "div",
      { class: "row", hidden: !options.default_quiet_hours },
      field("Quiet start", quietStart),
      field("Quiet end", quietEnd),
    );
    quietEnabled.box.addEventListener("change", () => {
      quietRow.hidden = !quietEnabled.box.checked;
    });

    this._dialog({
      title: "Reminder defaults",
      submitLabel: "Save",
      build: () =>
        h(
          "div",
          { class: "form-grid" },
          fieldGroup(
            "Default scopes",
            defaultBoxes.length
              ? h("div", { class: "checks" }, defaultBoxes.map((item) => item.el))
              : h(
                  "span",
                  { class: "hint" },
                  "Define a scope first to choose defaults.",
                ),
          ),
          h(
            "div",
            { class: "row" },
            field("Reminder interval (minutes)", intervalInput),
            field("Max reminders (0 unlimited)", maxInput),
          ),
          quietEnabled.el,
          quietRow,
        ),
      onSubmit: async () => {
        const interval = Number(intervalInput.value);
        if (!Number.isInteger(interval) || interval < 1) {
          throw new Error(
            "Reminder interval must be a whole number of at least 1 minute.",
          );
        }
        const maxReminders = Number(maxInput.value);
        if (!Number.isInteger(maxReminders) || maxReminders < 0) {
          throw new Error("Max reminders must be 0 or a positive whole number.");
        }
        let quiet = null;
        if (quietEnabled.box.checked) {
          const start = timeValue(quietStart);
          const end = timeValue(quietEnd);
          if (!start || !end) {
            throw new Error("Both quiet hour times are required.");
          }
          quiet = { start, end };
        }
        const nextOptions = {
          ...options,
          default_scopes: defaultBoxes
            .filter((item) => item.box.checked)
            .map((item) => item.scopeId),
          default_reminder_interval_minutes: interval,
          default_max_reminders: maxReminders,
          default_quiet_hours: quiet,
        };
        await this._hass.callWS({
          type: "periodic_todo/save_options",
          options: nextOptions,
        });
      },
    });
  }
}

if (!customElements.get("periodic-todo-panel")) {
  customElements.define("periodic-todo-panel", PeriodicTodoPanel);
}
