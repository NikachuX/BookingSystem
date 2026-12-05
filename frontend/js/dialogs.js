import {
  api,
  localDate,
  localTime,
  dateLabel,
  timezone,
  query,
  initials,
  equipmentLabels,
  equipmentLabel,
  plural,
} from "./api.js";
import { modal, esc, icon, errorBox, spinner, toast } from "./dom.js";
import { canEdit } from "./views.js";
const options = (items, selected) =>
  items
    .map(
      ([v, label]) =>
        `<option value="${esc(v)}" ${v === selected ? "selected" : ""}>${esc(label)}</option>`,
    )
    .join("");
const actions = (submit, secondary = "Закрыть") =>
  `<footer class="modal-actions"><button type="button" class="button secondary" data-close>${secondary}</button><button class="button primary" type="submit">${icon("plus", 16)} ${submit}</button></footer>`;

export function meetingForm(
  s,
  onSaved,
  { initial = null, roomId = "", day = "" } = {},
) {
  const slot = s.slot,
    organizer = initial?.organizer_id || s.user.id;
  let selected = [...(initial?.participant_ids || [])],
    people = { ...s.people },
    searchVersion = 0,
    searchTimer;
  const rooms = s.rooms.filter((r) => r.is_active || r.id === initial?.room_id),
    selectedRoom = initial?.room_id || roomId || rooms[0]?.id || "";
  const d = modal(
    initial ? "Изменить встречу" : "Новая встреча",
    "СОБЕРИТЕ КОМАНДУ",
    `<form class="modal-body meeting-form"><div data-error></div>
 <label>Название встречи<input name="title" placeholder="Например, планирование спринта" required maxlength="500" autofocus value="${esc(initial?.title || "")}"></label>
 <label>Переговорная<select name="room_id" aria-label="Переговорная" required><option value="" disabled>Выберите зал</option>${options(
   rooms.map((r) => [
     r.id,
     `${r.name} · ${s.offices.find((o) => o.id === r.office_id)?.name || "Офис"} · ${r.capacity} мест${r.is_active ? "" : " · неактивен"}`,
   ]),
   selectedRoom,
 )}</select></label>
 <div class="form-grid"><label>Дата начала<input type="date" name="start_day" required value="${initial ? localDate(initial.starts_at) : day || slot.day}"></label><label>Время начала<input type="time" name="start_time" required value="${initial ? localTime(initial.starts_at) : slot.start}"></label><label>Дата окончания<input type="date" name="end_day" required value="${initial ? localDate(initial.ends_at) : day || slot.day}"></label><label>Время окончания<input type="time" name="end_time" required value="${initial ? localTime(initial.ends_at) : slot.end}"></label></div>
 <div class="timezone-hint">${icon("clock-3", 14)} Ваш часовой пояс: ${timezone}</div>
 <div class="people-picker"><span class="field-label">Участники <span class="optional">необязательно</span></span><div data-selected></div><div class="input-icon">${icon("search", 17)}<input aria-label="Найти сотрудника" placeholder="Найти по имени или email" name="people_search" maxlength="100" autocomplete="off"><button type="button" class="icon-button" aria-label="Свернуть список сотрудников" data-hide-people hidden>${icon("x", 15)}</button></div><div data-people></div><small class="field-hint">Организатор уже включён в число участников.</small></div>
 <div class="capacity-line" data-capacity></div>${actions(initial ? "Сохранить изменения" : "Забронировать")}</form>`,
    true,
  );
  const form = d.el.querySelector("form");
  const room = () => rooms.find((r) => r.id === form.elements.room_id.value);
  const updatePeople = () => {
    d.el.querySelector("[data-selected]").innerHTML = selected.length
      ? `<div class="selected-people">${selected.map((id) => `<span class="person-chip"><span class="mini-avatar">${esc(initials(people[id]?.full_name))}</span>${esc(people[id]?.full_name || id.slice(0, 8))}<button type="button" aria-label="Убрать ${esc(people[id]?.full_name || id)}" data-remove="${id}">${icon("x", 13)}</button></span>`).join("")}</div>`
      : "";
    const r = room(),
      n = selected.length + 1,
      target = d.el.querySelector("[data-capacity]");
    target.classList.toggle("danger-text", !!r && n > r.capacity);
    target.innerHTML = `${icon("users", 16)}<span>${n} ${plural(n, "участник", "участника", "участников")}${selected.length ? ", включая организатора" : ", вы — организатор"}</span>${r ? `<strong>до ${r.capacity} мест</strong>` : ""}`;
    d.el.querySelectorAll("[data-person]").forEach((button) => {
      const checked = selected.includes(button.dataset.person);
      button.querySelector(".check-square").className =
        "check-square" + (checked ? " checked" : "");
      button.querySelector(".check-square").innerHTML = checked
        ? icon("check", 13)
        : "";
    });
  };
  async function searchPeople() {
    const version = ++searchVersion;
    const q = form.elements.people_search.value;
    d.el.querySelector("[data-hide-people]").hidden = false;
    const target = d.el.querySelector("[data-people]");
    target.innerHTML = `<div class="people-results"><p class="muted">${spinner()} Ищем сотрудников…</p></div>`;
    try {
      const rows = (
        await api(`auth/users?${query({ search: q, limit: 20 })}`)
      ).filter((p) => p.id !== organizer);
      if (d.closed || version !== searchVersion) return;
      rows.forEach((p) => {
        people[p.id] = p;
        s.people[p.id] = p;
      });
      target.innerHTML = `<div class="people-results">${rows.length ? rows.map((p) => `<button type="button" class="person-option" data-person="${p.id}"><span class="avatar small">${esc(initials(p.full_name))}</span><span><strong>${esc(p.full_name)}</strong><small>${esc(p.email)}</small></span><span class="check-square ${selected.includes(p.id) ? "checked" : ""}">${selected.includes(p.id) ? icon("check", 13) : ""}</span></button>`).join("") : '<p class="muted">Сотрудники не найдены</p>'}</div>`;
    } catch (e) {
      if (!d.closed && version === searchVersion)
        target.innerHTML = `<div class="people-results"><p class="muted">${esc(e.message)}</p></div>`;
    }
  }
  form.elements.people_search.addEventListener("focus", () => searchPeople());
  form.elements.people_search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchVersion++;
    searchTimer = setTimeout(searchPeople, 200);
  });
  form.elements.room_id.addEventListener("change", updatePeople);
  form.elements.start_day.addEventListener("change", () => {
    const old = form.elements.start_day.dataset.old;
    if (form.elements.end_day.value === old)
      form.elements.end_day.value = form.elements.start_day.value;
    form.elements.start_day.dataset.old = form.elements.start_day.value;
    form.elements.end_day.min = form.elements.start_day.value;
  });
  form.elements.start_day.dataset.old = form.elements.start_day.value;
  form.addEventListener("click", (event) => {
    const pick = event.target.closest("[data-person]"),
      remove = event.target.closest("[data-remove]");
    if (pick) {
      const id = pick.dataset.person;
      selected = selected.includes(id)
        ? selected.filter((i) => i !== id)
        : [...selected, id];
      updatePeople();
    }
    if (remove) {
      selected = selected.filter((i) => i !== remove.dataset.remove);
      updatePeople();
    }
    if (event.target.closest("[data-hide-people]")) {
      searchVersion++;
      clearTimeout(searchTimer);
      d.el.querySelector("[data-people]").replaceChildren();
      d.el.querySelector("[data-hide-people]").hidden = true;
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (d.busy) return;
    d.error("");
    const values = new FormData(form),
      start = new Date(
        `${values.get("start_day")}T${values.get("start_time")}`,
      ),
      end = new Date(`${values.get("end_day")}T${values.get("end_time")}`);
    if (!values.get("title").trim()) {
      d.error("Укажите название встречи.");
      return;
    }
    if (!(start > new Date())) {
      d.error("Начало встречи должно быть в будущем.");
      return;
    }
    if (!(end > start)) {
      d.error("Окончание должно быть позже начала встречи.");
      return;
    }
    if (room() && selected.length + 1 > room().capacity) {
      d.error("В этом зале недостаточно мест для всех участников.");
      return;
    }
    let body = {
      room_id: values.get("room_id"),
      title: values.get("title").trim(),
      starts_at: start.toISOString(),
      ends_at: end.toISOString(),
      participant_ids: selected,
    };
    if (initial)
      body = Object.fromEntries(
        Object.entries(body).filter(([key, value]) =>
          key.endsWith("_at")
            ? new Date(value).getTime() !== new Date(initial[key]).getTime()
            : JSON.stringify(value) !== JSON.stringify(initial[key]),
        ),
      );
    if (initial && !Object.keys(body).length) {
      d.close();
      return;
    }
    d.setBusy(true);
    try {
      await api(`booking/meetings${initial ? "/" + initial.id : ""}`, {
        method: initial ? "PATCH" : "POST",
        body,
      });
      d.setBusy(false);
      d.close();
      await onSaved(initial ? "Встреча обновлена" : "Готово! Зал забронирован");
    } catch (e) {
      if (!d.closed) {
        d.setBusy(false);
        d.error(e.message);
      }
    }
  });
  updatePeople();
  return d;
}

export function catalogForm(s, onSaved, entity, initial = null) {
  let extras = (initial?.equipment || []).filter((e) => !equipmentLabels[e]);
  const office = entity === "office",
    title = office
      ? "Добавить офис"
      : initial
        ? "Изменить переговорную"
        : "Добавить переговорную";
  const d = modal(
    title,
    "УПРАВЛЕНИЕ ПРОСТРАНСТВАМИ",
    `<form class="modal-body"><div data-error></div><label>Название<input name="name" required minlength="1" maxlength="120" value="${esc(initial?.name || "")}" placeholder="${office ? "Главный офис" : "Например, Горизонт"}"></label>${
      office
        ? `<label>Часовой пояс<input aria-label="Часовой пояс" name="timezone" required value="Europe/Moscow" list="timezones" maxlength="64"><datalist id="timezones">${["Europe/Moscow", "Europe/Berlin", "Europe/London", "Asia/Yekaterinburg", "Asia/Novosibirsk", "UTC"].map((z) => `<option value="${z}"></option>`).join("")}</datalist><small class="field-hint">Название IANA, например Europe/Moscow.</small></label>`
        : `${
            !initial
              ? `<label>Офис<select name="office_id" aria-label="Офис" required>${options(
                  s.offices.map((o) => [o.id, o.name]),
                  s.offices[0]?.id,
                )}</select></label>`
              : ""
          }<label>Вместимость<input aria-label="Вместимость" name="capacity" type="number" min="1" max="10000" required value="${initial?.capacity || 6}"><small class="field-hint">Общее число мест, включая организатора.</small></label><span class="field-label">Оборудование</span><div class="equipment-options">${Object.entries(
            equipmentLabels,
          )
            .map(
              ([key, label]) =>
                `<label class="checkbox-label"><input type="checkbox" name="equipment" value="${key}" ${initial?.equipment.includes(key) ? "checked" : ""}>${esc(label)}</label>`,
            )
            .join(
              "",
            )}</div><div data-extra-tags></div><label>Другое оборудование<input name="extra_equipment" placeholder="Например, микрофон, флипчарт"><small class="field-hint">Перечислите через запятую.</small></label>${initial ? `<label class="checkbox-label active-room-checkbox"><input type="checkbox" name="is_active" ${initial.is_active ? "checked" : ""}> Зал доступен для новых бронирований</label>` : ""}`
    }${actions(initial ? "Сохранить" : "Добавить")}</form>`,
  );
  const form = d.el.querySelector("form");
  function renderExtras() {
    if (!office)
      d.el.querySelector("[data-extra-tags]").innerHTML = extras.length
        ? `<div class="equipment-tags">${extras.map((e, i) => `<span>${esc(e)}<button type="button" aria-label="Удалить ${esc(e)}" data-remove-extra="${i}">×</button></span>`).join("")}</div>`
        : "";
  }
  form.addEventListener("click", (e) => {
    const button = e.target.closest("[data-remove-extra]");
    if (button) {
      extras.splice(Number(button.dataset.removeExtra), 1);
      renderExtras();
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (d.busy) return;
    const data = new FormData(form);
    const body = office
      ? { name: data.get("name"), timezone: data.get("timezone") }
      : {
          name: data.get("name"),
          capacity: Number(data.get("capacity")),
          equipment: [
            ...new Set([
              ...data.getAll("equipment"),
              ...extras,
              ...data
                .get("extra_equipment")
                .split(",")
                .map((v) => v.trim())
                .filter(Boolean),
            ]),
          ],
          ...(initial
            ? { is_active: data.get("is_active") === "on" }
            : { office_id: data.get("office_id") }),
        };
    d.error("");
    d.setBusy(true);
    try {
      await api(
        `booking/${office ? "offices" : "rooms"}${initial ? "/" + initial.id : ""}`,
        { method: initial ? "PATCH" : "POST", body },
      );
      d.setBusy(false);
      d.close();
      await onSaved(initial ? "Изменения сохранены" : "Пространство добавлено");
    } catch (e) {
      if (!d.closed) {
        d.setBusy(false);
        d.error(e.message);
      }
    }
  });
  renderExtras();
  return d;
}
export function cancelMeeting(meeting, onSaved) {
  const d = modal(
    "Отменить встречу?",
    "ИЗМЕНЕНИЕ ПЛАНОВ",
    `<div class="modal-body"><div data-error></div><p class="cancel-description">Встреча «${esc(meeting.title)}» будет отменена, а переговорная освободится для других сотрудников.</p><footer class="modal-actions"><button class="button secondary" data-close>Оставить встречу</button><button class="button danger" data-confirm>Отменить встречу</button></footer></div>`,
  );
  d.el.querySelector("[data-confirm]").onclick = async () => {
    if (d.busy) return;
    d.error("");
    d.setBusy(true);
    try {
      await api(`booking/meetings/${meeting.id}/cancel`, { method: "POST" });
      d.setBusy(false);
      d.close();
      await onSaved("Встреча отменена. Время освобождено");
    } catch (e) {
      d.setBusy(false);
      d.error(e.message);
    }
  };
}
export function meetingDetails(m, s, onEdit, onCancel) {
  const room = s.rooms.find((r) => r.id === m.room_id),
    office = s.offices.find((o) => o.id === room?.office_id);
  const d = modal(
    m.title,
    "ДЕТАЛИ ВСТРЕЧИ",
    `<div class="modal-body"><div class="detail-lines"><p>${icon("calendar-days", 18)}<span>${dateLabel(m.starts_at, { year: "numeric" })}</span></p><p>${icon("clock-3", 18)}<span>${localTime(m.starts_at)} – ${localTime(m.ends_at)}${localDate(m.starts_at) !== localDate(m.ends_at) ? ` (${dateLabel(m.ends_at)})` : ""}</span></p><p>${icon("map-pin", 18)}<span>${esc(room?.name)} · ${esc(office?.name)}</span></p></div><p class="field-hint">Часовой пояс: ${timezone}</p><h3 class="participants-heading">${icon("users", 17)} Участники · ${m.participant_ids.length + 1}</h3><div class="participants-list">${[m.organizer_id, ...m.participant_ids].map((id) => `<div><span class="avatar small">${esc(initials(s.people[id]?.full_name))}</span><span><strong>${esc(s.people[id]?.full_name || "Сотрудник")}</strong><small>${id === m.organizer_id ? "Организатор" : esc(s.people[id]?.email)}</small></span></div>`).join("")}</div>${m.status === "cancelled" ? '<div class="info-box">Встреча отменена. Это время снова доступно для бронирования.</div>' : ""}<footer class="modal-actions"><button class="button secondary" data-close>Закрыть</button>${canEdit(m, s.user) ? '<button class="button danger-plain" data-cancel>Отменить</button><button class="button primary" data-edit>Изменить</button>' : ""}</footer></div>`,
  );
  d.el.querySelector("[data-edit]")?.addEventListener("click", () => {
    d.close();
    onEdit(m);
  });
  d.el.querySelector("[data-cancel]")?.addEventListener("click", () => {
    d.close();
    onCancel(m);
  });
}
export function roomDetails(room, s, onBook) {
  const office = s.offices.find((o) => o.id === room.office_id);
  const d = modal(
    room.name,
    "РАСПИСАНИЕ ПЕРЕГОВОРНОЙ",
    `<div class="modal-body"><div class="detail-meta"><span>${icon("map-pin", 16)}${esc(office?.name)}</span><span>${icon("users", 16)}${room.capacity} мест</span></div><div class="equipment-tags">${room.equipment.map((e) => `<span>${esc(equipmentLabel(e))}</span>`).join("")}</div><label class="schedule-date">Дата расписания<input type="date" name="schedule_day" required value="${s.slot.day}"></label><div data-schedule></div><p class="field-hint">${icon("clock-3", 13)} Названия чужих встреч и участники скрыты.</p><footer class="modal-actions"><button class="button secondary" data-close>Закрыть</button><button class="button primary" data-book ${room.is_active ? "" : "disabled"}>Забронировать</button></footer></div>`,
  );
  let version = 0;
  const input = d.el.querySelector("input");
  async function load() {
    if (!input.value) return;
    const request = ++version,
      target = d.el.querySelector("[data-schedule]");
    target.innerHTML = `<div class="loading-line">${spinner()} Загружаем расписание</div>`;
    const from = new Date(input.value + "T00:00:00"),
      to = new Date(from);
    to.setDate(to.getDate() + 1);
    try {
      const intervals = await api(
        `booking/rooms/${room.id}/schedule?${query({ from: from.toISOString(), to: to.toISOString() })}`,
      );
      if (d.closed || request !== version) return;
      target.innerHTML = intervals.length
        ? `<div class="schedule-list">${intervals.map((i) => `<div><span class="schedule-dot"></span><strong>${localTime(i.starts_at)}–${localTime(i.ends_at)}</strong><span>Зал занят</span></div>`).join("")}</div>`
        : `<div class="schedule-free">${icon("calendar-days", 22)}<strong>На этот день бронирований нет</strong><p>Можно выбрать удобное время для встречи.</p></div>`;
    } catch (e) {
      if (!d.closed && request === version)
        target.innerHTML = errorBox(e.message);
    }
  }
  input.addEventListener("change", load);
  d.el.querySelector("[data-book]").onclick = () => {
    const day = input.value;
    d.close();
    onBook(room.id, day);
  };
  load();
}
