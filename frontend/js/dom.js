// Обычные DOM-функции. Вставляемые пользовательские значения экранируются.
export const esc = (value = "") =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
export const icon = (name, size = 18, cls = "") =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide ${esc(cls)}" aria-hidden="true"><use href="/static/assets/icons.svg#${esc(name)}"></use></svg>`;
export const spinner = () => icon("loader-circle", 18, "spin");
export const brand = (light = false) =>
  `<div class="brand ${light ? "brand-light" : ""}"><span class="brand-mark"><i></i><i></i><i></i><i></i></span><span>место<span class="brand-dot">.</span></span></div>`;
export const errorBox = (message) =>
  message ? `<div class="error-box" role="alert">${esc(message)}</div>` : "";
export const empty = (
  title,
  text = "",
  action = "",
  dataAction = "new-meeting",
  symbol = "calendar-days",
) =>
  `<div class="empty"><div class="empty-icon">${icon(symbol, 27)}</div><h3>${esc(title)}</h3>${text ? `<p>${esc(text)}</p>` : ""}${action ? `<button class="button primary" data-action="${dataAction}">${esc(action)}${icon("arrow-right", 16)}</button>` : ""}</div>`;

export function replaceContent(element, html) {
  const current = document.activeElement;
  const id = element.contains(current) ? current.id : "";
  const start = id && current.selectionStart;
  const end = id && current.selectionEnd;
  element.innerHTML = html;
  if (id) {
    const next = document.getElementById(id);
    if (next) {
      next.focus({ preventScroll: true });
      if (typeof start === "number") {
        try {
          next.setSelectionRange(start, end);
        } catch {}
      }
    }
  }
}
let toastTimer;
export function toast(message) {
  clearTimeout(toastTimer);
  const root = document.getElementById("notifications");
  root.innerHTML = `<div class="toast" role="status"><span>${icon("check", 17)}</span>${esc(message)}<button aria-label="Скрыть сообщение">${icon("x", 16)}</button></div>`;
  root.querySelector("button").onclick = () => root.replaceChildren();
  toastTimer = setTimeout(() => root.replaceChildren(), 4500);
}
let activeModal;
export function closeModal(force = false) {
  if (force && activeModal) activeModal.busy = false;
  activeModal?.close();
}
export function modal(title, eyebrow, content, wide = false) {
  closeModal();
  const root = document.getElementById("dialogs");
  const previous = document.activeElement;
  const oldOverflow = document.body.style.overflow;
  document.body.style.overflow = "hidden";
  root.innerHTML = `<div class="modal-backdrop"><section class="modal ${wide ? "modal-wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><header class="modal-header"><div>${eyebrow ? `<span class="eyebrow">${esc(eyebrow)}</span>` : ""}<h2>${esc(title)}</h2></div><button class="icon-button" aria-label="Закрыть" data-close>${icon("x", 21)}</button></header>${content}</section></div>`;
  const el = root.querySelector("section");
  const obj = {
    el,
    busy: false,
    closed: false,
    close() {
      if (obj.busy || obj.closed) return;
      obj.closed = true;
      root.replaceChildren();
      document.body.style.overflow = oldOverflow;
      document.removeEventListener("keydown", handleKey);
      if (previous?.isConnected) previous.focus({ preventScroll: true });
      if (activeModal === obj) activeModal = null;
    },
    error(message) {
      const target = el.querySelector("[data-error]");
      if (target) target.innerHTML = errorBox(message);
    },
    setBusy(value) {
      obj.busy = value;
      el.querySelectorAll("button,input,select,textarea").forEach((e) => {
        if (value) {
          e.dataset.wasDisabled = e.disabled ? "1" : "0";
          e.disabled = true;
        } else {
          e.disabled = e.dataset.wasDisabled === "1";
        }
      });
    },
  };
  function handleKey(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      obj.close();
    }
    if (event.key === "Tab") {
      const items = [
        ...el.querySelectorAll(
          'button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]',
        ),
      ];
      if (!items.length) return;
      if (event.shiftKey && document.activeElement === items[0]) {
        event.preventDefault();
        items.at(-1).focus();
      }
      if (!event.shiftKey && document.activeElement === items.at(-1)) {
        event.preventDefault();
        items[0].focus();
      }
    }
  }
  el.addEventListener("click", (e) => {
    if (e.target.closest("[data-close]")) obj.close();
  });
  root.querySelector(".modal-backdrop").addEventListener("mousedown", (e) => {
    if (e.target === e.currentTarget) obj.close();
  });
  document.addEventListener("keydown", handleKey);
  activeModal = obj;
  queueMicrotask(() =>
    el.querySelector("[autofocus],input,select,button")?.focus(),
  );
  return obj;
}
