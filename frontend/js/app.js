// Точка входа: состояние страницы, запросы API и обработка событий DOM.
import { api, allPages, tokenStore, query, localDate } from "./api.js";
import { authView, workspaceView, sections } from "./views.js";
import {
  replaceContent,
  errorBox,
  toast,
  closeModal,
  icon,
  spinner,
} from "./dom.js";
import {
  meetingForm,
  catalogForm,
  meetingDetails,
  roomDetails,
  cancelMeeting,
} from "./dialogs.js";

import { state, loadWorkspace } from "./model.js";

const root = document.getElementById("root");

let searchVersion = 0,
  searchTimer,
  sessionVersion = 0,
  authBusy = false;
function section() {
  const name = location.hash.slice(1);
  return sections[name] && (name !== "admin" || state.user?.role === "admin")
    ? name
    : "overview";
}
function render() {
  if (state.user) state.section = section();
  replaceContent(root, state.user ? workspaceView(state) : authView(state));
}
function navigate(name) {
  if (location.hash === "#" + name) {
    render();
    return;
  }
  location.hash = name;
}
function logout(notice = "") {
  sessionVersion++;
  searchVersion++;
  clearTimeout(searchTimer);
  tokenStore.set(null);
  state.user = null;
  state.error = "";
  state.notice = notice;
  state.authValues = {};
  state.meetings = [];
  state.people = {};
  state.available = new Set();
  closeModal(true);
  location.hash = "";
  render();
}

async function refresh() {
  const version = sessionVersion;
  state.refreshing = true;
  try {
    const data = await loadWorkspace(state);
    if (version !== sessionVersion) return;
    Object.assign(state, data);
  } catch (e) {
    if (version === sessionVersion) state.error = e.message;
    throw e;
  } finally {
    if (version === sessionVersion && state.user) {
      state.loading = false;
      state.refreshing = false;
      render();
      scheduleAvailability();
    }
  }
}
function scheduleAvailability() {
  clearTimeout(searchTimer);
  const version = ++searchVersion;
  if (!state.officeId) {
    state.available = new Set();
    return;
  }
  const start = new Date(`${state.slot.day}T${state.slot.start}`),
    end = new Date(`${state.slot.day}T${state.slot.end}`);
  if (!(start > new Date()) || !(end > start)) {
    state.available = new Set();
    state.searchError =
      "Для поиска свободных залов выберите будущее время; окончание должно быть позже начала.";
    state.searching = false;
    render();
    return;
  }
  state.searching = true;
  searchTimer = setTimeout(async () => {
    try {
      const rows = await allPages(
        `booking/rooms/available?${query({ office_id: state.officeId, starts_at: start.toISOString(), ends_at: end.toISOString() })}`,
      );
      if (version !== searchVersion || !state.user) return;
      state.available = new Set(rows.map((r) => r.id));
      state.searchError = "";
    } catch (e) {
      if (version !== searchVersion) return;
      state.available = new Set();
      state.searchError = e.message;
    } finally {
      if (version === searchVersion && state.user) {
        state.searching = false;
        render();
      }
    }
  }, 200);
}
async function saved(message) {
  toast(message);
  try {
    await refresh();
  } catch {
    toast(
      "Изменения сохранены. Не удалось обновить список — нажмите «Обновить данные».",
    );
  }
}
function newMeeting(roomId = "", day = "") {
  if (!state.rooms.some((r) => r.is_active)) {
    toast(
      state.user.role === "admin"
        ? "Сначала добавьте офис и зал в разделе «Управление»"
        : "Пока нет активных переговорных. Обратитесь к администратору.",
    );
    if (state.user.role === "admin") navigate("admin");
    return;
  }
  meetingForm(state, saved, { roomId, day });
}
function editMeeting(meeting) {
  meetingForm(state, saved, { initial: meeting });
}
function cancel(meeting) {
  cancelMeeting(meeting, saved);
}

root.addEventListener("submit", async (event) => {
  if (event.target.id !== "auth-form") return;
  event.preventDefault();
  if (authBusy) return;
  authBusy = true;
  const form = event.target,
    data = Object.fromEntries(new FormData(form)),
    button = form.querySelector('button[type="submit"],.auth-submit'),
    original = button.innerHTML;
  root.querySelector("#auth-error").innerHTML = "";
  button.disabled = true;
  button.innerHTML = spinner();
  try {
    if (state.register)
      await api("auth/register", { method: "POST", body: data });
    const result = await api("auth/login", {
      method: "POST",
      body: { email: data.email, password: data.password },
    });
    tokenStore.set(result.token);
    const user = await api("auth/user");
    sessionVersion++;
    state.user = user;
    state.authValues = {};
    state.notice = "";
    state.error = "";
    state.loading = true;
    render();
    await refresh();
  } catch (e) {
    if (state.user) {
      state.loading = false;
      state.error = e.message;
      render();
    } else {
      const box = root.querySelector("#auth-error");
      if (box) box.innerHTML = errorBox(e.message);
    }
  } finally {
    authBusy = false;
    if (button.isConnected) {
      button.disabled = false;
      button.innerHTML = original;
    }
  }
});
root.addEventListener("click", (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const action = button.dataset.action,
    id = button.dataset.id,
    m = state.meetings.find((m) => m.id === id);
  if (action === "auth-login" || action === "auth-register") {
    if (authBusy) return;
    const form = root.querySelector("#auth-form");
    state.authValues = form ? Object.fromEntries(new FormData(form)) : {};
    state.register = action === "auth-register";
    state.error = "";
    render();
    return;
  }
  if (action === "password") {
    const field = root.querySelector('input[name="password"]'),
      visible = field.type === "password";
    field.type = visible ? "text" : "password";
    button.innerHTML = icon(visible ? "eye-off" : "eye", 18);
    button.setAttribute(
      "aria-label",
      visible ? "Скрыть пароль" : "Показать пароль",
    );
    return;
  }
  if (action === "logout") {
    logout();
    return;
  }
  if (!state.user) return;
  if (action === "refresh") {
    state.refreshing = true;
    render();
    refresh().catch(() => {});
  } else if (sections[action]) navigate(action);
  else if (action === "new-meeting") newMeeting(id);
  else if (action === "edit-meeting" && m) editMeeting(m);
  else if (action === "cancel-meeting" && m) cancel(m);
  else if (action === "meeting-details" && m)
    meetingDetails(m, state, editMeeting, cancel);
  else if (action === "room-details") {
    const room = state.rooms.find((r) => r.id === id);
    if (room) roomDetails(room, state, newMeeting);
  } else if (action === "new-office") catalogForm(state, saved, "office");
  else if (action === "new-room") catalogForm(state, saved, "room");
  else if (action === "edit-room")
    catalogForm(
      state,
      saved,
      "room",
      state.rooms.find((r) => r.id === id),
    );
  else if (action === "meetings-tab") {
    state.meetingsTab = button.dataset.tab;
    render();
  } else if (action === "select-day") {
    state.slot.day = button.dataset.day;
    render();
    scheduleAvailability();
  } else if (action === "previous-week" || action === "next-week") {
    const d = new Date(state.slot.day + "T12:00:00");
    d.setDate(d.getDate() + (action === "next-week" ? 7 : -7));
    state.slot.day = localDate(d);
    render();
    scheduleAvailability();
  }
});
root.addEventListener("input", (event) => {
  const el = event.target;
  if (el.id === "room-search") {
    state.filters.search = el.value;
    render();
  }
  if (el.id === "meeting-search") {
    state.meetingSearch = el.value;
    render();
  }
});
root.addEventListener("change", (event) => {
  const el = event.target;
  if (el.id === "office") {
    state.officeId = el.value;
    state.filters.equipment = "";
    render();
    scheduleAvailability();
  } else if (el.id.startsWith("slot-")) {
    if (!el.value) return;
    state.slot[
      { "slot-day": "day", "slot-start": "start", "slot-end": "end" }[el.id]
    ] = el.value;
    render();
    scheduleAvailability();
  } else if (el.id === "capacity") {
    state.filters.capacity = Number(el.value);
    render();
  } else if (el.id === "equipment") {
    state.filters.equipment = el.value;
    render();
  } else if (el.id === "only-free") {
    state.filters.onlyFree = el.checked;
    render();
  }
});
window.addEventListener("hashchange", () => {
  if (state.user) render();
});
window.addEventListener("session-expired", () =>
  logout("Сеанс завершён. Войдите ещё раз."),
);

async function start() {
  render();
  if (!tokenStore.get()) return;
  try {
    state.user = await api("auth/user");
    state.loading = true;
    render();
    await refresh();
  } catch (e) {
    if (e.status === 401) logout();
    else {
      state.error = e.message;
      state.loading = false;
      render();
    }
  }
}
start();
