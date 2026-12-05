// Model: данные рабочего пространства и загрузка через публичный API.
import { api, allPages, defaultSlot } from "./api.js";

export const state = {
  user: null,
  register: false,
  notice: "",
  error: "",
  authValues: {},
  offices: [],
  rooms: [],
  meetings: [],
  people: {},
  officeId: "",
  slot: defaultSlot(),
  available: new Set(),
  section: "overview",
  loading: false,
  refreshing: false,
  searching: false,
  searchError: "",
  filters: { search: "", capacity: 1, equipment: "", onlyFree: false },
  meetingsTab: "upcoming",
  meetingSearch: "",
};

export async function loadWorkspace(state) {
  const [offices, catalogRooms, meetings] = await Promise.all([
    allPages("booking/offices"),
    allPages(
      `booking/rooms${state.user.role === "admin" ? "?include_inactive=true" : ""}`,
    ),
    allPages("booking/meetings/me"),
  ]);
  const missing = [...new Set(meetings.map((m) => m.room_id))].filter(
    (id) => !catalogRooms.some((r) => r.id === id),
  );
  const rooms = [
    ...catalogRooms,
    ...(await Promise.all(missing.map((id) => api(`booking/rooms/${id}`)))),
  ];
  const ids = [
      ...new Set([
        state.user.id,
        ...meetings.flatMap((m) => [m.organizer_id, ...m.participant_ids]),
      ]),
    ],
    people = {};
  for (let offset = 0; offset < ids.length; offset += 200) {
    const rows = await api("auth/users/lookup", {
      method: "POST",
      body: { user_ids: ids.slice(offset, offset + 200) },
    });
    rows.forEach((p) => (people[p.id] = p));
  }
  return {
    offices,
    rooms,
    meetings,
    people,
    error: "",
    officeId: offices.some((o) => o.id === state.officeId)
      ? state.officeId
      : offices[0]?.id || "",
  };
}
