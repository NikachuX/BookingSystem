const TOKEN_KEY = "mesto.access-token";
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token) =>
    token
      ? sessionStorage.setItem(TOKEN_KEY, token)
      : sessionStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function api(path, options = {}) {
  const token = tokenStore.get();
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(
      "Нет соединения с сервером. Проверьте подключение и повторите попытку.",
      0,
      "network_error",
    );
  }
  const data =
    response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token && !path.endsWith("/login")) {
      tokenStore.set(null);
      window.dispatchEvent(new Event("session-expired"));
    }
    let message =
      data?.error?.message ||
      (typeof data?.detail === "string"
        ? data.detail
        : "Не удалось выполнить запрос. Попробуйте ещё раз.");
    if (data?.error?.code === "validation_error") {
      const field = data.error.details?.[0]?.loc?.at(-1);
      if (field === "email") message = "Введите корректный email.";
      else if (field === "password")
        message = "Пароль должен содержать от 8 до 128 символов.";
      else if (field === "full_name")
        message = "Укажите имя: от 2 до 255 символов.";
    }
    throw new ApiError(message, response.status, data?.error?.code);
  }
  return data;
}

export async function allPages(path) {
  const result = [];
  for (let offset = 0; ; offset += 200) {
    const rows = await api(
      `${path}${path.includes("?") ? "&" : "?"}limit=200&offset=${offset}`,
    );
    result.push(...rows);
    if (rows.length < 200) return result;
  }
}

export const equipmentLabels = {
  projector: "Проектор",
  whiteboard: "Маркерная доска",
  screen: "Экран",
  video: "Видеосвязь",
  tv: "Телевизор",
  air_conditioning: "Кондиционер",
};
export const equipmentLabel = (value) => equipmentLabels[value] || value;
export const plural = (n, one, few, many) =>
  ({ one, few, many, other: many })[new Intl.PluralRules("ru-RU").select(n)];
export const initials = (name) =>
  name
    ?.trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => s[0])
    .join("")
    .toUpperCase() || "?";
export const localDate = (value = new Date()) => {
  const d = new Date(value);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
export const localTime = (value) =>
  new Date(value).toLocaleTimeString("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
  });
export const dateLabel = (value, options = {}) =>
  new Date(value).toLocaleDateString("ru-RU", {
    day: "numeric",
    month: "long",
    ...options,
  });
export const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
export function defaultSlot() {
  const start = new Date();
  start.setSeconds(0, 0);
  start.setMinutes(Math.ceil((start.getMinutes() + 1) / 15) * 15);
  if (start.getHours() < 9) start.setHours(9, 0, 0, 0);
  if (start.getHours() >= 20) {
    start.setDate(start.getDate() + 1);
    start.setHours(9, 0, 0, 0);
  }
  return {
    day: localDate(start),
    start: localTime(start),
    end: localTime(new Date(start.getTime() + 3600000)),
  };
}
export function query(values) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value == null || value === "") continue;
    for (const item of Array.isArray(value) ? value : [value])
      params.append(key, item);
  }
  return params.toString();
}
