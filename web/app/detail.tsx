import { useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  ScanLine,
  X,
  Route,
  ClipboardList,
  Activity,
  History,
} from "lucide-react";
import {
  Incident,
  Session,
  Station,
  Reading,
  faults,
  when,
  mins,
  duration,
  title,
  sla,
} from "./api";

export function Dialog({
  onClose,
  heading,
  children,
}: {
  onClose: () => void;
  heading: string;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current!;
    node.showModal();
    return () => node.close();
  }, []);
  return (
    <dialog ref={ref} onCancel={onClose} aria-label={heading}>
      <div className="bar sticky top-0 bg-white z-10 border-b px-6 py-4">
        <h2>{heading}</h2>
        <button onClick={onClose} aria-label="Close panel">
          <X />
        </button>
      </div>
      <div className="p-6 space-y-5">{children}</div>
    </dialog>
  );
}
export function Telemetry({ reading: t }: { reading: Reading }) {
  if (!t) return null;
  return (
    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 mono text-xs">
      {Object.entries({
        Supply: t.voltage + " V",
        Charger: t.charger_kw + " kW",
        Battery: t.battery_amps + " A",
        Temp: t.temperature + " °C",
        Network: t.connected ? "Online" : "Offline",
      }).map(([k, v]) => (
        <div key={k} className="bg-slate-50 p-2 rounded-lg">
          <p>{k}</p>
          {v}
        </div>
      ))}
    </div>
  );
}
export function FaultOptions() {
  return Object.entries(faults).map(([v, k]) => (
    <option value={v} key={v}>
      {k}
    </option>
  ));
}
export function Detail({
  incident: i,
  user,
  technicians,
  station,
  submit,
}: {
  incident: Incident;
  user: Session;
  technicians: string[];
  station: Station;
  submit: (path: string, data: object) => void;
}) {
  const [tech, setTech] = useState(technicians[0]),
    [note, setNote] = useState(""),
    [sample, setSample] = useState("healthy");
  const admin = user.role === "admin",
    canWork = i.technician === user.username,
    driver = user.role === "driver",
    d = i.diagnosis;
  function act(name: string, data = {}) {
    submit("/incidents/" + i.id + "/" + name, data);
  }
  return (
    <>
      <div className="bar">
        <div>
          <span className="mono text-xs">
            INC-{i.id} · {when(i.created)} IST
          </span>
          <h2 className="mt-1">{station.name}</h2>
          <p>
            {faults[d.fault]} · {duration(mins(i.created, i.closed))} downtime
          </p>
        </div>
        <div className="text-right">
          <span
            className={
              "badge " + (i.closed ? "ok" : d.critical ? "bad" : "warn")
            }
          >
            {title(i.status)}
          </span>
          <p className="mt-2">{sla(i)}</p>
        </div>
      </div>
      {!driver && (
        <>
          <section className="inset">
            <h3>
              <ScanLine />
              AI diagnosis
            </h3>
            <b>
              {faults[d.fault]} · {d.confidence}% confidence
            </b>
            <p>
              {d.source} · {d.evidence.join(" · ")}
            </p>
          </section>
          {!i.closed && (
            <>
              <Telemetry reading={station.telemetry} />
              <section className="inset">
                <h3>
                  <ShieldCheck />
                  Approved safety checks
                </h3>
                {d.checks.map((s, n) => (
                  <p key={n}>
                    {n + 1}. {s}
                  </p>
                ))}
                {i.checked ? (
                  <b>Checks confirmed</b>
                ) : (
                  i.status === "reported" &&
                  (admin || user.role === "partner") && (
                    <button className="secondary" onClick={() => act("check")}>
                      Confirm checks
                    </button>
                  )
                )}
              </section>
            </>
          )}
          <section className="inset">
            <h3>
              <ClipboardList />
              Technician · {i.technician || "Unassigned"}
            </h3>
            {i.status === "reported" &&
              (admin ? (
                <>
                  <label>
                    Technician
                    <select
                      value={tech}
                      onChange={(e) => setTech(e.target.value)}
                    >
                      {technicians.map((t) => (
                        <option key={t}>{t}</option>
                      ))}
                    </select>
                  </label>
                  <button
                    className="primary"
                    onClick={() => act("assign", { technician: tech })}
                  >
                    Assign technician
                  </button>
                </>
              ) : (
                <p>Waiting for an administrator to assign a technician.</p>
              ))}
            {admin && ["assigned", "repairing"].includes(i.status) && (
              <p>Sign in as {i.technician} to record the repair.</p>
            )}
            {i.status === "assigned" && canWork && (
              <button className="primary" onClick={() => act("start")}>
                Start repair
              </button>
            )}
            {i.status === "repairing" && canWork && (
              <>
                <label>
                  Repair evidence
                  <textarea
                    value={note}
                    maxLength={300}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="Describe the completed repair and inspection."
                  />
                </label>
                <p>At least 15 characters and three words.</p>
                <button
                  className="primary"
                  disabled={
                    note.trim().length < 15 ||
                    note.trim().split(/\s+/).length < 3
                  }
                  onClick={() => act("repair", { evidence: note.trim() })}
                >
                  Record repair
                </button>
              </>
            )}
            {i.evidence && (
              <p className="break-words">Repair evidence · {i.evidence}</p>
            )}
          </section>
          {["repaired", "verified", "closed"].includes(i.status) && (
            <section className="inset">
              <h3>
                <Activity />
                Recovery verification
              </h3>
              <p>
                {i.status === "repaired"
                  ? "Two consecutive healthy readings are required."
                  : "Recovery verified"}{" "}
                · {i.samples.length} samples
              </p>
              {i.samples.slice(-2).map((s, n) => (
                <Telemetry reading={s} key={n} />
              ))}
              {!i.closed && (admin || canWork) && (
                <>
                  <label>
                    Sample
                    <select
                      value={sample}
                      onChange={(e) => setSample(e.target.value)}
                    >
                      <option value="healthy">Healthy</option>
                      <FaultOptions />
                    </select>
                  </label>
                  <button
                    className="primary"
                    onClick={() => act("sample", { fault: sample })}
                  >
                    Capture sample
                  </button>
                </>
              )}
              {i.status === "verified" &&
                (admin ? (
                  <>
                    <p>
                      Review the readings and evidence. Closing approves return
                      to service.
                    </p>
                    <button className="primary" onClick={() => act("close")}>
                      Close incident
                    </button>
                  </>
                ) : (
                  <p>Waiting for administrator approval.</p>
                ))}
            </section>
          )}
        </>
      )}
      {!i.closed && (
        <section className="inset">
          <h3>
            <Route />
            Nearby alternatives
          </h3>
          <p>Ranked by direct distance and ready batteries.</p>
          {d.routes.map((r) => (
            <div className="bar" key={r.id}>
              <b>{r.name}</b>
              <span>
                {r.km} km · {r.batteries} ready
              </span>
            </div>
          ))}
          {!d.routes.length && <p>No suitable station available.</p>}
        </section>
      )}
      {!driver && (
        <section>
          <h3>
            <History />
            Incident timeline
          </h3>
          {i.events.map((e, n) => (
            <div key={n} className="border-l-2 pl-4 pt-3 break-words">
              <b>{e.message}</b>
              <p>
                {when(e.at)} IST · {e.actor}
              </p>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
