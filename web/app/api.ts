export type Session = { username: string; role: string; token: string };
export type Reading = {
  voltage: number;
  charger_kw: number;
  battery_amps: number;
  temperature: number;
  connected: boolean;
};
export type Station = {
  id: number;
  name: string;
  online: boolean;
  lat: number;
  lng: number;
  batteries: number;
  telemetry: Reading;
};
export type Incident = {
  id: number;
  station_id: number;
  status: string;
  checked: boolean;
  created: string;
  due: string;
  closed: string | null;
  diagnosis: {
    fault: string;
    confidence: number;
    evidence: string[];
    checks: string[];
    critical: boolean;
    source: string;
    routes: { id: number; name: string; km: number; batteries: number }[];
  };
  technician: string | null;
  evidence: string;
  samples: Reading[];
  events: { at: string; actor: string; message: string }[];
};
export type Snapshot = {
  stations: Station[];
  incidents: Incident[];
  technicians: string[];
};
export const faults: Record<string, string> = {
  charger: "Charger failure",
  power: "Power outage",
  battery: "Battery charging failure",
  connectivity: "Connectivity loss",
  overheating: "Overheating",
};
export function api() {
  return (
    process.env.NEXT_PUBLIC_API_URL ||
    location.protocol + "//" + location.hostname + ":8017"
  );
}
export async function request(path: string, token?: string, data?: object) {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (data) {
    headers["Content-Type"] = "application/json";
    if (token)
      headers["Idempotency-Key"] = Array.from(
        crypto.getRandomValues(new Uint8Array(16)),
        (n) => n.toString(16).padStart(2, "0"),
      ).join("");
  }
  for (let i = 0; ; i++) {
    let res: Response;
    try {
      res = await fetch(api() + path, {
        headers,
        cache: "no-store",
        method: data ? "POST" : "GET",
        body: JSON.stringify(data),
        signal: AbortSignal.timeout(15000),
      });
    } catch {
      if (!i && path != "/login") continue;
      throw Error(
        "Cannot reach the station API. Check your connection and refresh.",
      );
    }
    if (!i && res.status >= 500 && path != "/login") continue;
    if (res.status === 401 && token) throw Error("Session expired");
    const result = await res.json();
    if (!res.ok)
      throw Error(
        typeof result.detail === "string"
          ? result.detail
          : "Request rejected. Check the entered values.",
      );
    return result;
  }
}
export function title(v: string) {
  return v[0].toUpperCase() + v.slice(1);
}
export function when(v: string) {
  return new Date(v).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}
export function mins(v: string, to: string | null = null) {
  return Math.max(
    0,
    Math.floor(((to ? Date.parse(to) : Date.now()) - Date.parse(v)) / 60000),
  );
}
export function duration(m: number) {
  return m >= 60 ? Math.floor(m / 60) + "h " + (m % 60) + "m" : m + "m";
}
export function sla(i: Incident) {
  const d = Date.parse(i.due) - (i.closed ? Date.parse(i.closed) : Date.now());
  return i.closed
    ? d < 0
      ? "SLA missed"
      : "SLA met"
    : duration(Math.ceil(Math.abs(d) / 60000)) + (d < 0 ? " overdue" : " left");
}

