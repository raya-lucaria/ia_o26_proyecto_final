import * as React from "react";
import { Activity, BookOpen, LayoutGrid, Play } from "lucide-react";
import { IdeShell } from "@/components/arena/ide-shell";
import { Rail, RailButton } from "@/components/ui/rail";
import { ThemeSelect } from "@/components/ui/theme-select";
import { Topbar } from "@/components/ui/topbar";
import { ir, useRuta, type Pagina } from "./comun";

const RIEL: Array<[Exclude<Pagina, "partida" | "lanzar">, string, React.ReactNode]> = [
  ["partidas", "Historial", <LayoutGrid aria-hidden />],
  ["escenarios", "Lanzar", <Play aria-hidden />],
  ["agentes", "Definiciones", <BookOpen aria-hidden />],
  ["sandbox", "Estado", <Activity aria-hidden />],
];

/** Frame of every page: topbar (title, page actions, theme), rail and the IDE screen. */
export function Marco({
  titulo = "Arena CTF",
  acciones,
  console: consola,
  inspector,
  children,
}: {
  titulo?: string;
  acciones?: React.ReactNode;
  console?: React.ReactNode;
  inspector?: React.ReactNode;
  children: React.ReactNode;
}) {
  const ruta = useRuta();
  const actual = ruta.pagina === "partida" ? "partidas" : ruta.pagina === "lanzar" ? "escenarios" : ruta.pagina;
  return (
    <IdeShell
      topbar={<Topbar title={titulo} sticky>{acciones}<ThemeSelect /></Topbar>}
      rail={
        <Rail aria-label="Pantallas de la arena">
          {RIEL.map(([p, label, icon]) => (
            <RailButton key={p} label={label} current={actual === p} onClick={() => ir({ pagina: p })}>{icon}</RailButton>
          ))}
        </Rail>
      }
      console={consola}
      inspector={inspector}
    >
      {children}
    </IdeShell>
  );
}
