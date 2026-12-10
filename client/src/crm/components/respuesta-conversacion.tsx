import { useCallback, useEffect, useState, type FC } from "react";
import { Send } from "lucide-react";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { Button } from "../../ui/components/button";
import { Select } from "../../ui/components/select";
import { Textarea } from "../../ui/components/textarea";
import { useTemplates } from "../../templates/hooks/use-templates";
import type { Plantilla } from "../../templates/types/plantilla";
import { useCrm } from "../hooks/use-crm";
import type { CanalConversacion, Mensaje } from "../types/crm";

interface RespuestaConversacionProps {
  conversacionPublicId: string;
  canal: CanalConversacion;
  dentroDeVentana: boolean;
  onMensajeEnviado: (mensaje: Mensaje) => void;
}

export const RespuestaConversacion: FC<RespuestaConversacionProps> = ({
  conversacionPublicId,
  canal,
  dentroDeVentana,
  onMensajeEnviado,
}) => {
  const { responderConversacion } = useCrm();
  const { listarPlantillas } = useTemplates();

  const [modo, setModo] = useState<"texto" | "plantilla">("texto");
  const [cuerpo, setCuerpo] = useState("");
  const [plantillaPublicId, setPlantillaPublicId] = useState("");
  const [plantillas, setPlantillas] = useState<Plantilla[]>([]);
  const [cargandoPlantillas, setCargandoPlantillas] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Fuera de la ventana de 24 h solo vale plantilla: se fuerza el modo.
  const modoEfectivo = dentroDeVentana ? modo : "plantilla";

  useEffect(() => {
    if (modoEfectivo !== "plantilla" || plantillas.length > 0) return;
    setCargandoPlantillas(true);
    listarPlantillas(1, 100)
      .then((resultado) =>
        setPlantillas(resultado.plantillas.filter((plantilla) => plantilla.canal === canal)),
      )
      .catch(() => setPlantillas([]))
      .finally(() => setCargandoPlantillas(false));
  }, [modoEfectivo, plantillas.length, listarPlantillas, canal]);

  const enviar = useCallback(async () => {
    setError(null);
    setEnviando(true);
    try {
      const mensaje =
        modoEfectivo === "plantilla"
          ? await responderConversacion(conversacionPublicId, { plantillaPublicId })
          : await responderConversacion(conversacionPublicId, { cuerpo: cuerpo.trim() });
      setCuerpo("");
      onMensajeEnviado(mensaje);
    } catch (err) {
      const mensajeError =
        err instanceof ApiError ? err.message : "No se pudo enviar el mensaje.";
      setError(mensajeError);
      // El backend es la autoridad de la ventana: si rechazó el texto
      // (422), se ofrece la plantilla.
      if (err instanceof ApiError && err.status === 422 && modoEfectivo === "texto") {
        setModo("plantilla");
      }
    } finally {
      setEnviando(false);
    }
  }, [modoEfectivo, responderConversacion, conversacionPublicId, plantillaPublicId, cuerpo, onMensajeEnviado]);

  const puedeEnviar =
    modoEfectivo === "plantilla" ? plantillaPublicId !== "" : cuerpo.trim() !== "";

  return (
    <div className="border-t border-border bg-surface p-3 md:p-4">
      {!dentroDeVentana && (
        <div className="mb-3">
          <Alert variant="warn" title="Fuera de la ventana de 24 h">
            El contacto no escribió en las últimas 24 horas: solo se puede responder con una
            plantilla aprobada.
          </Alert>
        </div>
      )}
      {error && (
        <div className="mb-3">
          <Alert variant="err" title="No se pudo enviar" onClose={() => setError(null)}>
            {error}
          </Alert>
        </div>
      )}
      {dentroDeVentana && (
        <div className="flex gap-2 mb-3">
          <Button
            type="button"
            variant={modo === "texto" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setModo("texto")}
          >
            Texto
          </Button>
          <Button
            type="button"
            variant={modo === "plantilla" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setModo("plantilla")}
          >
            Plantilla
          </Button>
        </div>
      )}
      {modoEfectivo === "plantilla" ? (
        <div className="flex flex-col sm:flex-row gap-2">
          <div className="flex-1 min-w-0">
            <Select
              aria-label="Plantilla"
              value={plantillaPublicId}
              onChange={(event) => setPlantillaPublicId(event.target.value)}
              options={[
                { value: "", label: cargandoPlantillas ? "Cargando plantillas…" : "Elige una plantilla" },
                ...plantillas.map((plantilla) => ({ value: plantilla.publicId, label: plantilla.nombre })),
              ]}
            />
          </div>
          <Button type="button" onClick={enviar} disabled={!puedeEnviar || enviando} loading={enviando}>
            <Send className="size-4" aria-hidden />
            Enviar
          </Button>
        </div>
      ) : (
        <div className="flex flex-col sm:flex-row gap-2 items-stretch sm:items-end">
          <div className="flex-1 min-w-0">
            <Textarea
              aria-label="Mensaje"
              placeholder="Escribe tu respuesta…"
              value={cuerpo}
              onChange={(event) => setCuerpo(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  if (puedeEnviar && !enviando) void enviar();
                }
              }}
            />
          </div>
          <Button type="button" onClick={enviar} disabled={!puedeEnviar || enviando} loading={enviando}>
            <Send className="size-4" aria-hidden />
            Enviar
          </Button>
        </div>
      )}
      {modoEfectivo === "plantilla" && plantillas.length === 0 && !cargandoPlantillas && (
        <p className="text-ink-2 text-xs mt-2">
          No hay plantillas de este canal. Crea una en Plantillas para poder responder.
        </p>
      )}
    </div>
  );
};
