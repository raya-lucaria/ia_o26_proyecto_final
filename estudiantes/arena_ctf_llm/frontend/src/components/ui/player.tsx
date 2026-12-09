import * as React from "react";
import { Pause, Play, SkipBack, StepBack, StepForward } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "./button";
import { SegmentedControl } from "./segmented-control";

export type Unit = "segundo" | "turno";
const SPEEDS = ["1", "4", "16"] as const;

/** One state rules the replay: t (second, or turn in the help desk). Starts at the end, plays at
 *  1×/4×/16× and stops at `dur`. Every control only sets t.
 *  `vivo` (a match in progress): `dur` is «now» and grows with each event; while `sigue` is true t
 *  follows it. Moving back, pausing, restarting or `soltar()` stops following; `ahora()` (or
 *  reaching `dur` while playing) resumes it. */
export function usePlayback(dur: number, vivo = false) {
  const [t, setT] = React.useState(dur);
  const [playing, setPlaying] = React.useState(false);
  const [speed, setSpeed] = React.useState(1);
  const [sigue, setSigue] = React.useState(true);
  React.useEffect(() => {
    if (vivo) {
      if (sigue) setT(dur);
      return;
    }
    setT(dur);
    setPlaying(false);
  }, [dur, vivo, sigue]);
  React.useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const id = setInterval(() => {
      const now = performance.now();
      const dt = Math.min(0.5, (now - last) / 1000);
      last = now;
      setT((x) => Math.min(dur, x + dt * speed));
    }, 100);
    return () => clearInterval(id);
  }, [playing, speed, dur]);
  React.useEffect(() => {
    if (playing && t >= dur) {
      setPlaying(false);
      if (vivo) setSigue(true);
    }
  }, [playing, t, dur, vivo]);
  const seek = React.useCallback((x: number) => {
    setPlaying(false);
    setT(Math.max(0, Math.min(dur, x)));
    if (vivo) setSigue(x >= dur);
  }, [dur, vivo]);
  const toggle = () => {
    if (playing) return setPlaying(false);
    if (vivo && sigue) return setSigue(false); // «Pausar» while following now
    if (t >= dur) {
      if (vivo) return setSigue(true);
      setT(0);
    }
    setPlaying(true);
  };
  const restart = () => {
    setT(0);
    setPlaying(true);
    if (vivo) setSigue(false);
  };
  const soltar = () => {
    setPlaying(false);
    setSigue(false);
  };
  const ahora = () => {
    setPlaying(false);
    setSigue(true);
    setT(dur);
  };
  return { t, playing, speed, setSpeed, seek, toggle, restart, sigue: vivo && sigue, ahora, soltar };
}

export const clockText = (t: number, dur: number, unit: Unit, live = false) =>
  (unit === "turno" ? `turno ${Math.floor(t + 1e-9)}/${dur}` : `${t.toFixed(1)}/${dur.toFixed(1)} s`) + (live ? " (ahora)" : "");

/** .v3-play — transport (⏮ ◀ ▶/⏸ ▶), speed, clock, «Reproducir desde el inicio» and a labeled range.
 *  `live`: `dur` is «now» (the clock says so); `onNow` shows «Ir a ahora» (pass it only when t is behind).
 *  `end` goes at the right of the transport row. */
export function Player({
  t,
  dur,
  unit,
  playing,
  speed,
  onSeek,
  onToggle,
  onRestart,
  onSpeed,
  onPrev,
  onNext,
  live = false,
  onNow,
  end,
  className,
}: {
  t: number;
  dur: number;
  unit: Unit;
  playing: boolean;
  speed: number;
  onSeek: (t: number) => void;
  onToggle: () => void;
  onRestart: () => void;
  onSpeed: (v: number) => void;
  onPrev: () => void;
  onNext: () => void;
  live?: boolean;
  onNow?: () => void;
  /** goes at the right of the transport row (in a match, the Replay / En vivo mode) */
  end?: React.ReactNode;
  className?: string;
}) {
  const clock = clockText(t, dur, unit, live);
  const tb = (label: string, icon: React.ReactNode, fn: () => void) => (
    <Button size="icon-sm" aria-label={label} title={label} onClick={fn}>{icon}</Button>
  );
  return (
    <div className={cn("grid gap-2 min-w-0", className)}>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 min-w-0">
        {tb("Ir al inicio", <SkipBack aria-hidden />, () => onSeek(0))}
        {tb("Evento anterior", <StepBack aria-hidden />, onPrev)}
        {tb(playing ? "Pausar" : "Reproducir", playing ? <Pause aria-hidden /> : <Play aria-hidden />, onToggle)}
        {tb("Evento siguiente", <StepForward aria-hidden />, onNext)}
        <SegmentedControl
          aria-label="Velocidad"
          value={String(speed)}
          onValueChange={(v) => onSpeed(Number(v))}
          options={SPEEDS.map((v) => ({ value: v, label: `${v}×` }))}
        />
        <span className="font-mono text-sm font-semibold tabular-nums whitespace-nowrap">{clock}</span>
        <Button variant="primary" size="sm" onClick={onRestart}><Play aria-hidden />Reproducir desde el inicio</Button>
        {onNow && <Button size="sm" onClick={onNow}>Ir a ahora</Button>}
        {end && <div className="ml-auto flex flex-wrap items-center gap-2 min-w-0">{end}</div>}
      </div>
      <input
        type="range"
        className="w-full min-w-0 accent-accent max-md:min-h-11"
        aria-label="Posición en la partida"
        aria-valuetext={clock}
        min={0}
        // a 0.1 step snaps max=30.04 down to 30.0, short of the `fin`; round up and let seek clamp
        max={unit === "turno" ? dur : Math.ceil(dur * 10) / 10}
        step={unit === "turno" ? 1 : 0.1}
        value={t}
        onChange={(e) => onSeek(Number(e.target.value))}
      />
    </div>
  );
}
