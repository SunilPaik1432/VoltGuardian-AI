import { Zap } from "lucide-react";
import { Station } from "./api";
export default function Network({
  stations,
  select,
}: {
  stations: Station[];
  select: (id: number) => void;
}) {
  return (
    <div className="map">
      <svg
        aria-hidden="true"
        width="100%"
        height="100%"
        viewBox="0 0 720 320"
        preserveAspectRatio="none"
      >
        <defs>
          <pattern
            id="blocks"
            width="100"
            height="85"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(-28)"
          >
            <path
              d="M0 0H100V85H0Z M0 22H100M0 47H100M0 66H100M36 0V47M62 47V85M71 0V47"
              fill="#ebeeea"
              stroke="#fff"
              strokeWidth="3"
            />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#blocks)" />
        <path
          fill="#d0e8cd"
          d="M0 132L130 80L176 162L79 194L0 170ZM480 320L550 247L690 320M278 0L370 96L438 55L422 0"
        />
        <path
          d="M-10 102Q85 90 202 162T377 189T540 147T746 128"
          fill="none"
          stroke="#b1d9ee"
          strokeWidth="13"
        />
        {["#d1d8d4", "white"].map((stroke, n) => (
          <path
            key={n}
            fill="none"
            stroke={stroke}
            strokeWidth={n ? 6 : 9}
            d="M-10 276L130 202L274 190L446 134L530 54L720 35 M215 -10L295 148L370 262L514 330M0 0L294 151L404 166L750 300M130 330L241 247L494 231L699 139M625 -10L674 165L610 340M477 0L404 166L460 330M115 0L130 202L59 339"
          />
        ))}
      </svg>
      {stations.map((s) => (
        <button
          key={s.id}
          style={{
            left: 8 + (s.lng - 73.78) * 491 + "%",
            top: 13 + (18.567 - s.lat) * 1020 + "%",
          }}
          className={"pin " + (s.online ? "" : "down")}
          onClick={() => select(s.id)}
          title={s.name}
        >
          <Zap fill="currentColor" />
          <span>{s.name}</span>
        </button>
      ))}
      <small className="absolute bottom-1 left-2">Pune · Schematic map</small>
    </div>
  );
}
