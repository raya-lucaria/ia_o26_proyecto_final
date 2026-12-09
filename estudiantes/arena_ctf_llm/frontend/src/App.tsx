import * as React from "react";
import { useRuta } from "@/pages/comun";
import { Partidas } from "@/pages/partidas";
import { Partida } from "@/pages/partida";
import { Escenarios } from "@/pages/escenarios";
import { Lanzar } from "@/pages/lanzar";
import { Agentes } from "@/pages/agentes";
import { Sandbox } from "@/pages/sandbox";

/** Navigation with the URL hash (#/partidas/<id>, #/agentes/ad-rojo…); no router. */
export default function App() {
  const ruta = useRuta();
  React.useEffect(() => {
    window.scrollTo(0, 0);
  }, [ruta.pagina, ruta.id, ruta.familia]);
  switch (ruta.pagina) {
    case "partida":
      return <Partida key={ruta.id} id={ruta.id!} tab={ruta.tab ?? "repeticion"} />;
    case "escenarios":
      return <Escenarios />;
    case "lanzar":
      return <Lanzar key={ruta.familia} familia={ruta.familia!} />;
    case "agentes":
      return <Agentes ancla={ruta.ancla} />;
    case "sandbox":
      return <Sandbox />;
    default:
      return <Partidas filtro={ruta.filtro} />;
  }
}
