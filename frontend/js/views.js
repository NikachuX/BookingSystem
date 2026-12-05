import { brand, esc, icon, empty, errorBox, spinner } from "./dom.js";
import {
  dateLabel,
  localDate,
  localTime,
  initials,
  timezone,
  plural,
  equipmentLabel,
} from "./api.js";
export const sections = {
  overview: "Обзор",
  rooms: "Переговорные",
  meetings: "Мои встречи",
  admin: "Управление",
};
const navIcons = {
  overview: "layout-dashboard",
  rooms: "door-open",
  meetings: "calendar-days",
  admin: "settings-2",
};
const option = (value, text, selected) =>
  `<option value="${esc(value)}" ${value === selected ? "selected" : ""}>${esc(text)}</option>`;
const action = (name, text, symbol, cls = "primary", extra = "") =>
  `<button class="button ${cls}" data-action="${name}" ${extra}>${symbol ? icon(symbol, symbol === "plus" && text === "Новая встреча" ? 18 : 17) : ""}${text}</button>`;
export const canEdit = (m, user) =>
  m.status === "confirmed" &&
  new Date(m.starts_at) > new Date() &&
  (user.role === "admin" || m.organizer_id === user.id);
export const upcoming = (s) =>
  s.meetings
    .filter((m) => m.status === "confirmed" && new Date(m.ends_at) > new Date())
    .sort((a, b) => new Date(a.starts_at) - new Date(b.starts_at));

export function authView(s) {
  const register = s.register,
    val = s.authValues || {};
  return `<main class="auth-page"><section class="auth-story">${brand(true)}<div class="auth-story-content"><span class="label-pill"><i></i> Рабочее пространство вашей команды</span><h1>Хорошим идеям<br>нужно место<span>.</span></h1><p>Найдите подходящую переговорную,<br>соберите команду и встречайтесь вовремя.</p>
 <div class="office-art" aria-hidden="true"><div class="art-floor"><div class="art-room art-room-one"><i></i><i></i><div class="art-table"></div><i></i><i></i></div><div class="art-room art-room-two"><div class="art-table small"></div><i></i><i></i></div><div class="art-plant"><span>✦</span></div><div class="art-desk"></div></div><div class="art-caption"><span class="art-check">${icon("check", 17)}</span><div><strong>Всё готово к встрече</strong><small>Зал, время и команда — на месте</small></div></div><div class="art-tag">${icon("calendar-days", 18)} Без пересечений в календаре</div></div>
 <div class="auth-features"><span>${icon("users", 16)} Для всей команды</span><span>${icon("shield-check", 16)} Единый аккаунт</span></div></div><footer>Место для работы. Время для идей.</footer></section>
 <section class="auth-form-panel"><div class="mobile-auth-brand">${brand()}</div><div class="auth-form-wrap"><div class="auth-form-icon">${icon("calendar-days", 26)}</div><span class="eyebrow">ДОБРО ПОЖАЛОВАТЬ В МЕСТО</span><h2>${register ? "Присоединяйтесь к команде" : "С возвращением"}</h2><p class="muted">${register ? "Создайте аккаунт, чтобы планировать встречи." : "Войдите, чтобы ваш рабочий день был по плану."}</p>
 <div class="auth-tabs"><button class="${!register ? "active" : ""}" data-action="auth-login">Вход</button><button class="${register ? "active" : ""}" data-action="auth-register">Регистрация</button></div>${s.notice ? `<div class="info-box">${esc(s.notice)}</div>` : ""}<div id="auth-error">${errorBox(s.error)}</div>
 <form id="auth-form">${register ? `<label>Ваше имя<input name="full_name" placeholder="Александр Иванов" required minlength="2" maxlength="255" autocomplete="name" value="${esc(val.full_name || "")}"></label>` : ""}<label>Рабочий email<input name="email" type="email" placeholder="name@company.ru" required autocomplete="email" maxlength="255" value="${esc(val.email || "")}"></label><label>Пароль<div class="password-field"><input name="password" type="password" placeholder="${register ? "Не менее 8 символов" : "Введите пароль"}" required minlength="${register ? 8 : 1}" maxlength="128" autocomplete="${register ? "new-password" : "current-password"}" value="${esc(val.password || "")}"><button type="button" aria-label="Показать пароль" data-action="password">${icon("eye", 18)}</button></div></label><button class="button primary auth-submit">${register ? "Создать аккаунт" : "Войти в пространство"}${icon("arrow-right", 17)}</button></form><p class="auth-note">${register ? "Новый аккаунт получает роль сотрудника." : "Используйте аккаунт вашей команды."}<br>Доступ к залам появится сразу после входа.</p></div><footer>Всё важное для встреч — в одном месте.</footer></section></main>`;
}
export function roomCard(room, s, index = 0) {
  const free = s.available.has(room.id),
    office = s.offices.find((o) => o.id === room.office_id);
  return `<article class="room-card ${!room.is_active ? "room-inactive" : ""}"><button class="room-visual room-visual-${index % 4}" data-action="room-details" data-id="${room.id}" aria-label="Расписание ${esc(room.name)}"><span class="room-visual-grid"></span><span class="room-mini-plan plan-${index % 3}"><i class="plan-table"></i><i class="plan-chair c1"></i><i class="plan-chair c2"></i><i class="plan-chair c3"></i><i class="plan-chair c4"></i><i class="plan-screen"></i></span><span class="status-pill ${!room.is_active ? "status-gray" : free ? "status-green" : "status-amber"}"><i></i>${!room.is_active ? "Неактивен" : free ? "Свободен в это время" : "Занят в это время"}</span><span class="visual-link">${icon("arrow-up-right", 18)}</span></button><div class="room-card-body"><div class="room-name-row"><h3>${esc(room.name)}</h3><span>${icon("users", 14)}${room.capacity}</span></div><p class="room-office">${icon("map-pin", 13)}${esc(office?.name || "Офис")}</p><div class="equipment-tags">${room.equipment
    .slice(0, 3)
    .map((e) => `<span>${esc(equipmentLabel(e))}</span>`)
    .join(
      "",
    )}${room.equipment.length > 3 ? `<span>+${room.equipment.length - 3}</span>` : ""}${!room.equipment.length ? "<span>Без дополнительного оборудования</span>" : ""}</div><button class="button room-book-button" ${!room.is_active ? "disabled" : ""} data-action="new-meeting" data-id="${room.id}">${free ? "Забронировать" : "Выбрать время"}${icon("arrow-up-right", 16)}</button></div></article>`;
}
export function meetingCard(m, s, compact = false) {
  const room = s.rooms.find((r) => r.id === m.room_id),
    office = s.offices.find((o) => o.id === room?.office_id),
    past = new Date(m.ends_at) < new Date();
  const status =
    m.status === "cancelled"
      ? "Отменена"
      : past
        ? "Завершена"
        : s.user.id === m.organizer_id
          ? "Вы организатор"
          : "Вы приглашены";
  return `<article class="meeting-card ${compact ? "meeting-compact" : ""}"><div class="meeting-date"><strong>${new Date(m.starts_at).getDate()}</strong><span>${esc(new Date(m.starts_at).toLocaleDateString("ru-RU", { month: "short" }).replace(".", ""))}</span></div><div class="meeting-card-content"><div class="meeting-topline"><span>${localTime(m.starts_at)}–${localTime(m.ends_at)}</span><span class="status-pill ${m.status === "cancelled" || past ? "status-gray" : "status-blue"}">${status}</span></div><button class="meeting-title-button" data-action="meeting-details" data-id="${m.id}"><h3>${esc(m.title)}</h3></button><div class="meeting-location">${icon("map-pin", 14)}${esc(room?.name || "Переговорная")}<span>·</span>${esc(office?.name || "Офис")}</div><div class="meeting-bottomline"><div class="avatar-stack">${[
    m.organizer_id,
    ...m.participant_ids,
  ]
    .slice(0, 3)
    .map(
      (id, i) =>
        `<span class="avatar tiny avatar-color-${i}" title="${esc(s.people[id]?.full_name || "Сотрудник")}">${esc(initials(s.people[id]?.full_name))}</span>`,
    )
    .join(
      "",
    )}<span class="attendees-count">${m.participant_ids.length + 1} чел.</span></div>${canEdit(m, s.user) ? `<div class="meeting-actions"><button class="icon-button" aria-label="Изменить ${esc(m.title)}" data-action="edit-meeting" data-id="${m.id}">${icon("pencil", 16)}</button><button class="icon-button danger-hover" aria-label="Отменить ${esc(m.title)}" data-action="cancel-meeting" data-id="${m.id}">${icon("x", 17)}</button></div>` : `<button class="text-button" data-action="meeting-details" data-id="${m.id}">Подробнее ${icon("arrow-up-right", 14)}</button>`}</div></div></article>`;
}
function overview(s) {
  const active = s.rooms.filter(
      (r) => r.office_id === s.officeId && r.is_active,
    ),
    next = upcoming(s),
    monday = new Date(s.slot.day + "T12:00:00");
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7));
  const week = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday);
    d.setDate(d.getDate() + i);
    const date = localDate(d);
    return `<button class="${date === s.slot.day ? "selected" : ""}" data-action="select-day" data-day="${date}"><span>${d.toLocaleDateString("ru-RU", { weekday: "short" })}</span><strong>${d.getDate()}</strong><i class="${date === localDate() ? "today-dot" : ""}"></i></button>`;
  }).join("");
  return `<div class="page-heading"><div><span class="eyebrow">ВАШ РАБОЧИЙ ДЕНЬ</span><h1>Привет, ${esc(s.user.full_name.split(" ")[0])}<span class="greeting-dot">.</span></h1><p>Хороший день начинается с понятных планов.</p></div>${action("new-meeting", "Новая встреча", "plus")}</div>
 <section class="overview-banner"><div><span class="label-pill">БОЛЬШЕ ВРЕМЕНИ НА ГЛАВНОЕ</span><h2>Место для команды.<br>Время для идей.</h2><p>Выберите переговорную — и встреча уже в календаре.</p><button class="button banner-button" data-action="rooms">Найти переговорную ${icon("arrow-right", 17)}</button></div><div class="banner-plan" aria-hidden="true"><div class="banner-orbit"></div><div class="banner-room"><i></i><i></i><span></span><i></i><i></i></div><span class="banner-pin">${icon("map-pin", 23)}</span><span class="banner-tick">${icon("check", 23)}</span></div></section>
 <div class="overview-stats"><div><span class="stat-icon blue">${icon("door-open", 22)}</span><div><strong>${active.length}</strong><small>переговорных в офисе</small></div></div><div><span class="stat-icon green">${icon("check", 23)}</span><div><strong>${s.available.size}<small class="stat-sub"> / ${active.length}</small></strong><small>свободно в выбранное время</small></div></div><div><span class="stat-icon violet">${icon("calendar-days", 22)}</span><div><strong>${next.length}</strong><small>предстоящих встреч у вас</small></div></div></div>
 <div class="overview-columns"><section class="overview-rooms"><div class="section-title"><h2>Выберите пространство</h2><button class="text-button" data-action="rooms">Все залы ${icon("arrow-right", 15)}</button></div><div class="overview-office-row"><select id="office" aria-label="Офис обзора">${s.offices.map((o) => option(o.id, o.name, s.officeId)).join("")}</select><span>${s.slot.start}–${s.slot.end}</span></div><div class="week-strip"><button class="week-arrow" aria-label="Предыдущая неделя" data-action="previous-week">${icon("chevron-left", 15)}</button>${week}<button class="week-arrow" aria-label="Следующая неделя" data-action="next-week">${icon("chevron-right", 15)}</button></div>${errorBox(s.searchError)}${
   active.length
     ? `<div class="room-grid overview-room-grid">${[...active]
         .sort(
           (a, b) =>
             Number(s.available.has(b.id)) - Number(s.available.has(a.id)),
         )
         .slice(0, 4)
         .map((r, i) => roomCard(r, s, i))
         .join("")}</div>`
     : empty(
         "Здесь будет ваша команда",
         s.user.role === "admin"
           ? "Добавьте первый офис и зал — и можно планировать встречи."
           : "Администратор скоро добавит переговорные.",
         s.user.role === "admin" ? "Настроить пространства" : "",
         "admin",
       )
 }</section>
 <section class="upcoming-panel"><div class="section-title"><h2>Ближайшие встречи</h2><span class="count-badge">${next.length}</span></div>${
   next.length
     ? `<div class="upcoming-list">${next
         .slice(0, 4)
         .map((m) => meetingCard(m, s, true))
         .join(
           "",
         )}${action("meetings", "Мой календарь", "arrow-right", "secondary")}</div>`
     : empty("Пока без встреч", "Запланируйте встречу — и она появится здесь.")
 }<div class="small-note">${icon("clock-3", 17)}<p>Переговорная бронируется сразу. Дополнительное подтверждение не требуется.</p></div></section></div>`;
}
function roomsView(s) {
  const f = s.filters,
    rooms = s.rooms.filter((r) => r.office_id === s.officeId && r.is_active),
    list = rooms.filter(
      (r) =>
        r.name.toLowerCase().includes(f.search.toLowerCase()) &&
        r.capacity >= f.capacity &&
        (!f.equipment || r.equipment.includes(f.equipment)) &&
        (!f.onlyFree || s.available.has(r.id)),
    );
  const labels = [...new Set(rooms.flatMap((r) => r.equipment))];
  return `<div class="page-heading"><div><span class="eyebrow">ПРОСТРАНСТВА ДЛЯ ВАШЕЙ КОМАНДЫ</span><h1>Переговорные</h1><p>Выберите место, которое подойдёт вашей встрече.</p></div><span class="count-chip">${rooms.length} ${plural(rooms.length, "зал", "зала", "залов")} в офисе</span></div>
 <div class="filters-panel"><div class="filters-main"><label>Офис<select id="office" aria-label="Офис">${s.offices.length ? s.offices.map((o) => option(o.id, o.name, s.officeId)).join("") : '<option value="">Нет офисов</option>'}</select></label><label>Дата<input id="slot-day" type="date" value="${s.slot.day}"></label><label>С<input id="slot-start" type="time" value="${s.slot.start}"></label><label>До<input id="slot-end" type="time" value="${s.slot.end}"></label><label>Вместимость<select id="capacity" aria-label="Вместимость">${[1, 2, 4, 6, 8, 10, 12, 20].map((n) => option(n, `От ${n} человек`, Number(f.capacity))).join("")}</select></label></div>
 <div class="filters-bottom"><div class="input-icon room-search">${icon("monitor", 16)}<input id="room-search" aria-label="Поиск зала" placeholder="Найти переговорную" value="${esc(f.search)}"></div><select id="equipment" aria-label="Оборудование"><option value="">Любое оборудование</option>${labels.map((e) => option(e, equipmentLabel(e), f.equipment)).join("")}</select><label class="checkbox-label"><input id="only-free" type="checkbox" ${f.onlyFree ? "checked" : ""}> Только свободные</label></div></div>${errorBox(s.searchError)}<div class="section-title"><h2>${f.onlyFree ? "Свободные переговорные" : "Все переговорные"} <span>${list.length}</span></h2><span class="muted">${s.searching ? spinner() : `${dateLabel(s.slot.day + "T12:00:00")} · ${s.slot.start}–${s.slot.end}`}</span></div>
 ${list.length ? `<div class="room-grid">${list.map((r, i) => roomCard(r, s, i)).join("")}</div>` : empty("Подходящих залов пока нет", s.rooms.length ? "Попробуйте другое время или измените фильтры." : s.user.role === "admin" ? "Добавьте офис и первую переговорную в разделе «Управление»." : "Администратор ещё не добавил переговорные.")}`;
}
function meetingsView(s) {
  const next = upcoming(s),
    tab = s.meetingsTab;
  const list = (
    tab === "upcoming"
      ? next
      : tab === "history"
        ? s.meetings.filter(
            (m) =>
              m.status === "cancelled" || new Date(m.ends_at) <= new Date(),
          )
        : s.meetings
  )
    .filter((m) =>
      m.title.toLowerCase().includes(s.meetingSearch.toLowerCase()),
    )
    .sort((a, b) =>
      tab === "upcoming"
        ? new Date(a.starts_at) - new Date(b.starts_at)
        : new Date(b.starts_at) - new Date(a.starts_at),
    );
  return `<div class="page-heading"><div><span class="eyebrow">ЛИЧНЫЙ КАЛЕНДАРЬ</span><h1>Мои встречи</h1><p>Всё, что вы организовали, и встречи, на которые вас пригласили.</p></div>${action("new-meeting", "Новая встреча", "calendar-days")}</div><div class="list-toolbar"><div class="segment-control">${[
    ["upcoming", `Предстоящие · ${next.length}`],
    ["history", "История"],
    ["all", "Все встречи"],
  ]
    .map(
      ([key, label]) =>
        `<button class="${tab === key ? "active" : ""}" data-action="meetings-tab" data-tab="${key}">${label}</button>`,
    )
    .join(
      "",
    )}</div><input id="meeting-search" aria-label="Поиск встречи" placeholder="Найти по названию" value="${esc(s.meetingSearch)}"></div>${list.length ? `<div class="meetings-grid">${list.map((m) => meetingCard(m, s)).join("")}</div>` : empty(tab === "upcoming" ? "В календаре пока свободно" : "Встречи не найдены", tab === "upcoming" ? "Создайте первую встречу и пригласите команду." : "Здесь появятся завершённые и отменённые встречи.", tab === "upcoming" ? "Запланировать встречу" : "")}`;
}
function adminView(s) {
  return `<div class="page-heading"><div><span class="eyebrow">ДЛЯ АДМИНИСТРАТОРА</span><h1>Управление пространствами</h1><p>Офисы, переговорные и всё, что нужно для продуктивных встреч.</p></div>${action("new-office", "Добавить офис", "building-2", "secondary")}</div><div class="admin-office-grid">${s.offices.map((o) => `<article class="office-summary"><span class="office-icon">${icon("building-2", 22)}</span><div><h3>${esc(o.name)}</h3><span>${esc(o.timezone)}</span></div><strong>${s.rooms.filter((r) => r.office_id === o.id && r.is_active).length}<small>активных залов</small></strong></article>`).join("")}</div><div class="section-title"><h2>Переговорные <span>${s.rooms.length}</span></h2>${action("new-room", "Добавить зал", "plus", "primary", s.offices.length ? "" : "disabled")}</div>
 ${s.rooms.length ? `<div class="table-wrap"><table><thead><tr><th>ПЕРЕГОВОРНАЯ</th><th>ОФИС</th><th>ВМЕСТИМОСТЬ</th><th>СТАТУС</th><th><span class="sr-only">Действия</span></th></tr></thead><tbody>${s.rooms.map((r) => `<tr><td><div class="table-room"><span>${icon("door-open", 20)}</span><div><strong>${esc(r.name)}</strong><small>${esc(r.equipment.slice(0, 2).map(equipmentLabel).join(" · ") || "Без оборудования")}</small></div></div></td><td><span class="table-location">${icon("map-pin", 13)}${esc(s.offices.find((o) => o.id === r.office_id)?.name)}</span></td><td><span class="table-location">${icon("users", 14)}${r.capacity} мест</span></td><td><span class="status-pill ${r.is_active ? "status-green" : "status-gray"}"><i></i>${r.is_active ? "Активен" : "Неактивен"}</span></td><td><button class="icon-button" aria-label="Редактировать зал ${esc(r.name)}" data-action="edit-room" data-id="${r.id}">${icon("pencil", 17)}</button></td></tr>`).join("")}</tbody></table></div>` : empty(s.offices.length ? "Добавьте первую переговорную" : "Начните с первого офиса", "После добавления залов сотрудники смогут бронировать встречи.", s.offices.length ? "Добавить переговорную" : "Добавить офис", s.offices.length ? "new-room" : "new-office", "building-2")}
 <div class="admin-info">${icon("door-open", 19)}<div><strong>История встреч сохраняется</strong><p>Чтобы вывести зал из использования, отключите новые бронирования в его настройках. Существующие встречи останутся в календаре.</p></div></div>`;
}
export function workspaceView(s) {
  const admin = s.user.role === "admin",
    next = upcoming(s),
    links = Object.keys(sections).filter((k) => k !== "admin" || admin);
  const nav = (mobile) =>
    links
      .map(
        (key) =>
          `<a aria-label="${sections[key]}" href="#${key}" class="${s.section === key ? "active" : ""}" ${s.section === key ? 'aria-current="page"' : ""}>${icon(navIcons[key], mobile ? 20 : 19)}<span>${sections[key]}</span>${!mobile && key === "meetings" && next.length ? `<small>${next.length}</small>` : ""}</a>`,
      )
      .join("");
  const page = s.loading
    ? `<div class="page-loading">${spinner()}<p>Готовим ваше рабочее пространство…</p></div>`
    : (
        {
          overview,
          rooms: roomsView,
          meetings: meetingsView,
          admin: adminView,
        }[s.section] || overview
      )(s);
  return `<div class="workspace"><aside class="sidebar">${brand()}<div class="workspace-label">РАБОЧЕЕ ПРОСТРАНСТВО</div><nav>${nav(false)}</nav><div class="sidebar-tip"><span class="tip-icon">${icon("door-open", 23)}</span><strong>Найдите своё место</strong><p>Подходящий зал для каждого разговора.</p><button data-action="rooms">Выбрать переговорную ${icon("arrow-right", 14)}</button></div><div class="profile"><span class="avatar">${esc(initials(s.user.full_name))}</span><div><strong>${esc(s.user.full_name)}</strong><small>${admin ? "Администратор" : "Сотрудник"}</small></div><button class="icon-button" data-action="logout" aria-label="Выйти из аккаунта">${icon("log-out", 17)}</button></div></aside>
 <div class="main-shell"><header class="topbar"><div class="breadcrumbs"><span class="desktop-brand-label">Рабочее пространство</span><span class="mobile-workspace-brand">${brand()}</span><span class="breadcrumb-separator">/</span><strong>${sections[s.section]}</strong></div><div class="topbar-right"><span class="topbar-date">${dateLabel(new Date(), { weekday: "long" })}</span><button class="icon-button" aria-label="Обновить данные" data-action="refresh" ${s.refreshing ? "disabled" : ""}>${icon("refresh-cw", 17, s.refreshing ? "spin" : "")}</button><button class="mobile-logout icon-button" data-action="logout" aria-label="Выйти">${icon("log-out", 17)}</button></div></header><main class="main-content">${errorBox(s.error)}${page}<footer class="page-footer"><span>место. <span>Работайте вместе, встречайтесь вовремя.</span></span><span>Время: ${timezone}</span></footer></main></div><nav class="mobile-nav">${nav(true)}</nav></div>`;
}
