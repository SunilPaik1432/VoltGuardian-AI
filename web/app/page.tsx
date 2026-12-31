"use client";
import { useEffect, useState, useRef } from "react";
import {
  Zap,
  LayoutDashboard,
  MapPinned,
  Siren,
  ChartColumn,
  FlaskConical,
  LogOut,
  Bell,
  Wrench,
  ChevronRight,
  ArrowUpRight,
  Activity,
  Timer,
  TriangleAlert,
  BatteryCharging,
  Download,
  Route,
  ArrowRight,
  MapPin,
  RadioTower,
  ShieldCheck,
} from "lucide-react";
import {
  api,
  request,
  faults,
  Session,
  Incident,
  Snapshot,
  title,
  mins,
  when,
  duration,
  sla,
} from "./api";
import { Detail, Dialog, FaultOptions, Telemetry } from "./detail";
import Network from "./network";
function Brand() {
  return (
    <div className="brand">
      <span>
        <Zap fill="currentColor" />
      </span>
      VoltGuardian <em>AI</em>
    </div>
  );
}
const tabs = {
  Overview: LayoutDashboard,
  Stations: MapPinned,
  Incidents: Siren,
  "Technician console": Wrench,
  "Driver impact": Route,
  Analytics: ChartColumn,
};
function home(s: Session) {
  return s.role === "technician"
    ? "Technician console"
    : s.role === "driver"
      ? "Stations"
      : "Overview";
}
type Modal =
  "fault" | "notifications" | { incident: number } | { station: number } | null;
export default function App() {
  const [session, auth] = useState<Session | null>(null),
    [snapshot, save] = useState<Snapshot>(),
    [live, connect] = useState(false),
    [hydrated, setHydrated] = useState(false),
    [busy, lock] = useState(false),
    [err, error] = useState(""),
    [tab, navigate] = useState("Overview"),
    [modal, show] = useState<Modal>(null),
    [filter, choose] = useState("All"),
    [notice, notify] = useState(""),
    [tick, update] = useState(0);
  const revision = useRef(0);
  function go(label: string) {
    navigate(label);
    choose("All");
    error("");
    show(null);
  }
  function signIn(user: Session) {
    sessionStorage.setItem("vg", JSON.stringify(user));
    auth(user);
    go(home(user));
  }
  function signOut() {
    revision.current++;
    sessionStorage.removeItem("vg");
    auth(null);
    save(undefined);
    go("Overview");
    notify("");
    connect(false);
  }
  useEffect(() => {
    setHydrated(true);
    const s = sessionStorage.getItem("vg");
    if (s) signIn(JSON.parse(s));
  }, []);
  async function refresh(user: Session) {
    const id = ++revision.current;
    try {
      const data: Snapshot = await request("/state", user.token);
      if (id === revision.current) {
        save(data);
        error((s) => (s.startsWith("Cannot reach") ? "" : s));
      }
      return data;
    } catch (e) {
      if (id === revision.current) {
        if ((e as Error).message === "Session expired") signOut();
        error((e as Error).message);
      }
    }
  }
  useEffect(() => {
    if (!session) return;
    let off = false,
      socket: WebSocket,
      retry: number;
    function open() {
      socket = new WebSocket(api().replace(/^http/, "ws") + "/ws");
      socket.onopen = () => {
        socket.send(session!.token);
        connect(true);
        refresh(session!);
      };
      socket.onmessage = () => {
        if (!off) {
          notify("Network updated");
          refresh(session!);
        }
      };
      socket.onclose = () => {
        if (!off) {
          connect(false);
          retry = window.setTimeout(open, 5000);
        }
      };
    }
    open();
    refresh(session);
    const poll = setInterval(() => {
      update((t) => t + 1);
      refresh(session);
    }, 20000);
    return () => {
      off = true;
      socket.close();
      clearTimeout(retry);
      clearInterval(poll);
    };
  }, [session]);
  async function submit(path: string, data: object) {
    if (busy) return;
    error("");
    lock(true);
    try {
      const res = await request(path, session?.token, data);
      if (!session) {
        signIn(res);
        return;
      }
      const fresh = await refresh(session);
      if (path === "/report" && fresh) {
        const match = fresh.incidents.find(
          (i) =>
            i.station_id === (data as { station_id: number }).station_id &&
            !i.closed,
        );
        if (match) show({ incident: match.id });
      }
    } catch (e) {
      if ((e as Error).message === "Session expired") signOut();
      error((e as Error).message);
    } finally {
      lock(false);
    }
  }
  const alert = err && (
    <div className="alert" role="alert">
      {err}
    </div>
  );
  if (!session)
    return (
      <div className="login">
        <div className="hero">
          <Brand />
          <div className="mt-auto relative">
            <span className="mono text-xs uppercase tracking-widest">
              HackSmart 2.0 / Track 03
            </span>
            <h1>
              Station back
              <br />
              in service<span>.</span>
            </h1>
            <p>
              Diagnose faults, coordinate repairs and verify recovery across the
              Pune network.
            </p>
          </div>
        </div>
        <div className="flex items-center justify-center p-7">
          <form
            method="post"
            className="space-y-5 w-full max-w-sm"
            onSubmit={(e) => {
              e.preventDefault();
              if (!hydrated) return;
              submit(
                "/login",
                Object.fromEntries(new FormData(e.currentTarget)),
              );
            }}
          >
            <div className="text-emerald-700">
              <ShieldCheck size={36} />
            </div>
            <div>
              <h1>Sign in</h1>
              <p>Access the station operations console.</p>
            </div>
            <label>
              Username
              <input name="username" autoComplete="username" required />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                autoComplete="current-password"
                required
              />
            </label>
            {alert}
            <button className="primary w-full" disabled={!hydrated || busy}>
              Sign in <ArrowRight />
            </button>
            <details className="inset">
              <summary>Simulated demo accounts</summary>
              <p>admin · partner · tech1 · tech2 · driver</p>
              <p>
                Demo password <code>VoltDemo!42</code>
              </p>
            </details>
          </form>
        </div>
      </div>
    );
  const user = session,
    driver = user.role === "driver",
    tech = user.role === "technician",
    admin = user.role === "admin";
  const { stations = [], incidents = [], technicians = [] } = snapshot || {};
  const active = incidents.filter((i) => !i.closed),
    healthy = stations.filter((s) => s.online),
    closed = incidents.filter((i) => i.closed),
    mine = active.filter((i) => admin || i.technician === user.username);
  const selected =
    modal && typeof modal === "object" && "incident" in modal
      ? incidents.find((i) => i.id === modal.incident)
      : undefined;
  const site =
    modal && typeof modal === "object" && "station" in modal
      ? stations.find((s) => s.id === modal.station)
      : undefined;
  function station(i: Incident) {
    return stations.find((s) => s.id === i.station_id)!;
  }
  function open(id: number) {
    error("");
    show({ incident: id });
  }
  function row(i: Incident) {
    return (
      <button
        key={i.id}
        className="entry"
        aria-label={"Open incident " + i.id}
        onClick={() => open(i.id)}
      >
        <span
          className={
            "tile " + (i.closed ? "ok" : i.diagnosis.critical ? "bad" : "warn")
          }
        >
          {i.closed ? <ShieldCheck /> : <TriangleAlert />}
        </span>
        <div className="flex-1">
          <b>{station(i).name}</b>
          <p>
            {faults[i.diagnosis.fault]} · INC-{i.id}
          </p>
        </div>
        <div className="text-right">
          <span
            className={
              "badge " +
              (i.closed ? "ok" : i.diagnosis.critical ? "bad" : "warn")
            }
          >
            {title(i.status)}
          </span>
          <p className="mt-1">{sla(i)}</p>
        </div>
        <ChevronRight size={15} />
      </button>
    );
  }
  function list(items: Incident[]) {
    return items.length ? (
      items.map(row)
    ) : (
      <p className="p-6">No matching incidents.</p>
    );
  }
  function total(arr: Incident[]) {
    return arr.reduce((a, i) => a + mins(i.created, i.closed), 0);
  }
  const overview = tab === "Overview",
    analytics = tab === "Analytics",
    impact = tab === "Driver impact",
    consoleTab = tab === "Technician console";
  const metrics = [
    {
      label: "Station health",
      v: Math.round((100 * healthy.length) / (stations.length || 1)) + "%",
      p: healthy.length + " of " + stations.length + " online",
      Icon: Activity,
      c: "ok",
    },
    {
      label: "Open incidents",
      v: active.length,
      p: active.filter((i) => i.diagnosis.critical).length + " safety-critical",
      Icon: Siren,
      c: "bad",
    },
    {
      label: "Ready batteries",
      v: healthy.reduce((a, s) => a + s.batteries, 0),
      p: "Across online stations",
      Icon: BatteryCharging,
      c: "blue",
    },
    {
      label: analytics ? "Mean recovery" : "SLA breaches",
      v: analytics
        ? closed.length
          ? duration(Math.round(total(closed) / closed.length))
          : "—"
        : active.filter((i) => sla(i).includes("overdue")).length,
      p: analytics
        ? closed.length + " closed incidents"
        : "Open incidents past due",
      Icon: Timer,
      c: "warn",
    },
  ];
  const panel = selected
    ? "Incident details"
    : site
      ? "Station details"
      : modal === "fault"
        ? "Simulate fault"
        : "Notifications";
  return (
    <div className="shell">
      <aside>
        <Brand />
        <nav>
          {Object.entries(tabs)
            .filter(([k]) =>
              driver
                ? ["Stations", "Incidents", "Driver impact"].includes(k)
                : k !== "Technician console" || admin || tech,
            )
            .map(([k, Icon]) => (
              <button
                key={k}
                onClick={() => go(k)}
                className={tab === k ? "current" : ""}
              >
                <Icon />
                {k}
              </button>
            ))}
        </nav>
        <div className="mt-auto px-3 hidden lg:block">
          <span className="flex items-center gap-2">
            <MapPin size={16} />
            Pune, India
          </span>
          <small className="mono">SIMULATED NETWORK</small>
        </div>
      </aside>
      <main>
        <header className="bar">
          <div className="flex gap-2 items-center">
            <RadioTower />
            <b>Pune network</b>
            <span className="badge blue">Simulated</span>
          </div>
          <div className="flex items-center gap-4">
            <span className={"badge " + (live ? "ok" : "warn")}>
              ● {live ? "Live" : "Polling"}
            </span>
            <button
              aria-label="Notifications"
              className="relative"
              onClick={() => {
                show("notifications");
                notify("");
              }}
            >
              <Bell />
              {notice && <i />}
            </button>
            <div className="hidden sm:block border-l pl-4">
              <b>{title(user.username)}</b>
              <p>{title(user.role)}</p>
            </div>
            <button aria-label="Sign out" title="Sign out" onClick={signOut}>
              <LogOut />
            </button>
          </div>
        </header>
        <article className="space-y-5">
          <div className="bar">
            <div>
              <h1>{tab}</h1>
              <p>Station operations · Pune, IN · IST</p>
            </div>
            {(admin || user.role === "partner") && (
              <button
                className="primary"
                onClick={() => {
                  error("");
                  show("fault");
                }}
              >
                <FlaskConical />
                Simulate fault
              </button>
            )}
          </div>
          {!modal && alert}
          {!snapshot ? (
            <p>Loading station data…</p>
          ) : (
            <>
              {(overview || analytics) && (
                <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
                  {metrics.map(({ label, v, p, Icon, c }) => (
                    <div className="card metric" key={label}>
                      <div className="bar">
                        <b>{label}</b>
                        <span className={"tile " + c}>
                          <Icon />
                        </span>
                      </div>
                      <strong>{v}</strong>
                      <p>{p}</p>
                    </div>
                  ))}
                </div>
              )}
              {(overview || tab === "Stations") && (
                <>
                  <div className={overview ? "split" : ""}>
                    <section className="card">
                      <div className="bar pad">
                        <h2>Station map</h2>
                        <p>
                          ● Online{" "}
                          <span className="text-red-600 ml-2">● Offline</span>
                        </p>
                      </div>
                      <Network
                        stations={stations}
                        select={(id) => show({ station: id })}
                      />
                    </section>
                    {overview && (
                      <section className="card">
                        <div className="bar pad">
                          <h2>Active incidents</h2>
                          <button
                            className="link"
                            onClick={() => go("Incidents")}
                          >
                            View all <ArrowUpRight />
                          </button>
                        </div>
                        <div className="max-h-[320px] overflow-auto">
                          {list(active)}
                        </div>
                      </section>
                    )}
                  </div>
                  <section className="card">
                    <div className="bar pad">
                      <h2>Station health</h2>
                      <span className="mono">{stations.length} STATIONS</span>
                    </div>
                    <div className="overflow-auto">
                      <table>
                        <thead>
                          <tr>
                            {[
                              "Station",
                              "Status",
                              "Batteries",
                              ...(driver
                                ? []
                                : ["Output", "Temperature", "Network"]),
                              "Incident",
                            ].map((v) => (
                              <th key={v}>{v}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {stations.map((s) => {
                            const i = active.find((x) => x.station_id === s.id);
                            return (
                              <tr key={s.id}>
                                <td>
                                  <button
                                    className="link"
                                    onClick={() => show({ station: s.id })}
                                  >
                                    {s.name}
                                    <ArrowUpRight />
                                  </button>
                                </td>
                                <td>
                                  <span
                                    className={
                                      "badge " + (s.online ? "ok" : "bad")
                                    }
                                  >
                                    {s.online ? "Online" : "Offline"}
                                  </span>
                                </td>
                                <td>{s.batteries}</td>
                                {!driver && (
                                  <>
                                    <td>{s.telemetry.charger_kw} kW</td>
                                    <td>{s.telemetry.temperature} °C</td>
                                    <td>
                                      {s.telemetry.connected
                                        ? "Connected"
                                        : "Disconnected"}
                                    </td>
                                  </>
                                )}
                                <td>
                                  {i ? (
                                    <button
                                      className="link"
                                      onClick={() => open(i.id)}
                                    >
                                      INC-{i.id}
                                    </button>
                                  ) : (
                                    "—"
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </section>
                </>
              )}
              {(tab === "Incidents" || consoleTab) && (
                <section className="card">
                  <div className="bar pad">
                    <h2>
                      {consoleTab
                        ? admin
                          ? "All open work"
                          : "My assignments"
                        : "Incident history"}
                    </h2>
                    {!consoleTab && (
                      <select
                        aria-label="Status filter"
                        className="w-auto"
                        value={filter}
                        onChange={(e) => choose(e.target.value)}
                      >
                        {["All", "Active", "Closed"].map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    )}
                  </div>
                  {list(
                    consoleTab
                      ? mine
                      : filter === "All"
                        ? incidents
                        : filter === "Active"
                          ? active
                          : closed,
                  )}
                </section>
              )}
              {impact && (
                <section className="card">
                  <div className="pad">
                    <h2>{active.length} disrupted stations</h2>
                    <p>
                      Open an incident to review nearby alternatives by distance
                      and available inventory.
                    </p>
                  </div>
                  {list(active)}
                </section>
              )}
              {analytics && (
                <>
                  <section className="card p-6 space-y-4">
                    <h2>Downtime by fault</h2>
                    <p>
                      {duration(total(incidents))} cumulative station downtime ·
                      report to closure or now, whole minutes
                    </p>
                    {Object.entries(faults).map(([key, label]) => {
                      const items = incidents.filter(
                        (i) => i.diagnosis.fault === key,
                      );
                      return (
                        <div key={key}>
                          <div className="bar">
                            <b>{label}</b>
                            <p>
                              {items.length} incidents ·{" "}
                              {duration(total(items))}
                            </p>
                          </div>
                          <div className="bg-slate-100 rounded mt-1">
                            <div
                              className="rounded bg-emerald-600 h-2"
                              style={{
                                width:
                                  (100 * total(items)) /
                                    (total(incidents) || 1) +
                                  "%",
                              }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </section>
                  <section className="card">
                    <div className="bar pad">
                      <h2>Recovery reports</h2>
                      <button
                        className="secondary"
                        onClick={() => {
                          const a = document.createElement("a");
                          a.href = URL.createObjectURL(
                            new Blob(
                              [
                                JSON.stringify(
                                  {
                                    simulated: true,
                                    incidents: closed.map((i) => ({
                                      ...i,
                                      station: station(i).name,
                                      downtime_minutes: mins(
                                        i.created,
                                        i.closed,
                                      ),
                                      sla: sla(i),
                                    })),
                                  },
                                  null,
                                  2,
                                ),
                              ],
                              { type: "application/json" },
                            ),
                          );
                          a.download = "recovery.json";
                          a.click();
                          setTimeout(() => URL.revokeObjectURL(a.href), 1000);
                        }}
                      >
                        <Download />
                        Download report
                      </button>
                    </div>
                    {list(closed)}
                  </section>
                </>
              )}
            </>
          )}
        </article>
      </main>
      {modal && (
        <Dialog
          onClose={() => {
            show(null);
            error("");
          }}
          heading={panel}
        >
          {alert}
          <fieldset disabled={busy} className="space-y-4">
            {selected && (
              <Detail
                key={selected.id}
                incident={selected}
                station={station(selected)}
                user={user}
                technicians={technicians}
                submit={submit}
              />
            )}
            {site && (
              <>
                <h2>{site.name}</h2>
                <p>
                  {site.lat}° N · {site.lng}° E · {site.batteries} batteries
                </p>
                {!driver && <Telemetry reading={site.telemetry} />}
                <h3>Incidents</h3>
                {list(incidents.filter((i) => i.station_id === site.id))}
              </>
            )}
            {modal === "notifications" && (
              <>
                <p>Latest station activity · IST</p>
                {driver
                  ? list(active)
                  : incidents
                      .flatMap((i) => i.events.map((e) => ({ ...e, i })))
                      .sort((a, b) => b.at.localeCompare(a.at))
                      .slice(0, 20)
                      .map((e, n) => (
                        <button
                          className="block text-left"
                          key={n}
                          onClick={() => open(e.i.id)}
                        >
                          <b>
                            {station(e.i).name} · {e.message}
                          </b>
                          <p>
                            {when(e.at)} · {e.actor}
                          </p>
                        </button>
                      ))}
              </>
            )}
            {modal === "fault" && (
              <form
                className="space-y-4"
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  submit("/report", {
                    station_id: Number(f.get("station")),
                    fault: f.get("fault"),
                  });
                }}
              >
                <p>
                  Simulated telemetry only. Reporting a fault takes this station
                  offline for diagnosis.
                </p>
                <label>
                  Station
                  <select required name="station">
                    {healthy.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Fault
                  <select name="fault">
                    <FaultOptions />
                  </select>
                </label>
                <button className="primary" disabled={!healthy.length}>
                  Report fault
                </button>
                {!healthy.length && <p>No online stations available.</p>}
              </form>
            )}
          </fieldset>
        </Dialog>
      )}
    </div>
  );
}
