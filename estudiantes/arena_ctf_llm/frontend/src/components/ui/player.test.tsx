import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { clockText, Player, usePlayback } from "./player";

describe("usePlayback", () => {
  it("empieza al final, avanza al reproducir y se detiene en dur", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => usePlayback(2));
    expect(result.current.t).toBe(2);
    act(() => result.current.toggle()); // at the end: restarts from 0
    expect(result.current.t).toBe(0);
    expect(result.current.playing).toBe(true);
    act(() => { result.current.setSpeed(16); });
    act(() => { vi.advanceTimersByTime(1000); });
    expect(result.current.t).toBe(2);
    expect(result.current.playing).toBe(false);
    act(() => result.current.seek(5));
    expect(result.current.t).toBe(2);
    vi.useRealTimers();
  });
});

describe("usePlayback en vivo", () => {
  it("sigue a «ahora» hasta que retrocedes; ahora() vuelve a seguir", () => {
    const { result, rerender } = renderHook(({ d }) => usePlayback(d, true), { initialProps: { d: 1 } });
    expect([result.current.t, result.current.sigue]).toEqual([1, true]);
    rerender({ d: 3 });
    expect(result.current.t).toBe(3);
    act(() => result.current.seek(1));
    expect(result.current.sigue).toBe(false);
    rerender({ d: 5 });
    expect(result.current.t).toBe(1);
    act(() => result.current.ahora());
    expect([result.current.t, result.current.sigue]).toEqual([5, true]);
    // «Replay» lets go of «now» without moving t: new events no longer drag it
    act(() => result.current.soltar());
    rerender({ d: 7 });
    expect([result.current.t, result.current.sigue]).toEqual([5, false]);
  });
});

describe("Player", () => {
  it("botones con nombre, reloj y deslizador etiquetado", async () => {
    const onSeek = vi.fn();
    render(<Player t={12} dur={30.04} unit="segundo" playing={false} speed={1} onSeek={onSeek} onToggle={() => {}}
      onRestart={() => {}} onSpeed={() => {}} onPrev={() => {}} onNext={() => {}} />);
    for (const n of ["Ir al inicio", "Evento anterior", "Reproducir", "Evento siguiente", "Reproducir desde el inicio"])
      expect(screen.getByRole("button", { name: n })).toBeInTheDocument();
    expect(screen.getByText("12.0/30.0 s")).toBeInTheDocument();
    expect(screen.getByRole("slider", { name: "Posición en la partida" })).toHaveAttribute("aria-valuetext", "12.0/30.0 s");
    await userEvent.click(screen.getByRole("button", { name: "Ir al inicio" }));
    expect(onSeek).toHaveBeenCalledWith(0);
  });

  it("en turnos el reloj dice «turno n/N»", () => {
    expect(clockText(2.4, 3, "turno")).toBe("turno 2/3");
  });

  it("al extremo del deslizador t llega a dur y se ve el fin", () => {
    function Harness() {
      const pb = usePlayback(30.04);
      return (
        <>
          <Player t={pb.t} dur={30.04} unit="segundo" playing={pb.playing} speed={pb.speed} onSeek={pb.seek}
            onToggle={pb.toggle} onRestart={pb.restart} onSpeed={pb.setSpeed} onPrev={() => {}} onNext={() => {}} />
          <output>{pb.t >= 30.039 ? "fin visible" : "fin oculto"} · {pb.t}</output>
        </>
      );
    }
    render(<Harness />);
    const slider = screen.getByRole("slider", { name: "Posición en la partida" });
    // browsers snap the range to its step: max must be a step multiple at or past dur (jsdom does not snap)
    const max = Number(slider.getAttribute("max"));
    expect(max).toBeGreaterThanOrEqual(30.04);
    expect(Number.isInteger(Math.round(max * 1e6) / 1e5)).toBe(true);
    fireEvent.change(slider, { target: { value: "0" } });
    fireEvent.change(slider, { target: { value: slider.getAttribute("max") } });
    expect(screen.getByRole("status")).toHaveTextContent("fin visible · 30.04");
  });
});
