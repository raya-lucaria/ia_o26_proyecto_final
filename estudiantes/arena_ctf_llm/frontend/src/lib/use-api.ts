import * as React from "react";

export type Carga<T> = { estado: "cargando" } | { estado: "ok"; datos: T } | { estado: "error"; error: Error };

/** Runs `fn` when `deps` change and keeps loading / data / error; ignores answers after unmount. */
export function useApi<T>(fn: () => Promise<T>, deps: React.DependencyList): Carga<T> {
  const [s, setS] = React.useState<Carga<T>>({ estado: "cargando" });
  React.useEffect(() => {
    let vivo = true;
    setS({ estado: "cargando" });
    fn().then(
      (datos) => vivo && setS({ estado: "ok", datos }),
      (e: unknown) => vivo && setS({ estado: "error", error: e instanceof Error ? e : new Error(String(e)) }),
    );
    return () => {
      vivo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the caller lists what `fn` reads
  }, deps);
  return s;
}
