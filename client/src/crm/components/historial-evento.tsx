import { useState, type FC } from "react";
import { Link } from "react-router";
import { ArrowDownLeft, ArrowUpRight, Pencil, StickyNote, Target, Trash2 } from "lucide-react";
import { Alert } from "../../ui/components/alert";
import { Button } from "../../ui/components/button";
import { Pill } from "../../ui/components/pill";
import { Textarea } from "../../ui/components/textarea";
import type { EventoHistorial } from "../types/crm";
import { formatFechaHora, formatMoneda } from "../utils/crm-utils";

const CANAL_LABEL: Record<NonNullable<EventoHistorial["canal"]>, string> = {
  whatsapp: "WhatsApp",
  sms: "SMS",
  rcs: "RCS",
};

const CANAL_PILL: Record<NonNullable<EventoHistorial["canal"]>, "wa" | "sms" | "rcs"> = {
  whatsapp: "wa",
  sms: "sms",
  rcs: "rcs",
};

const ESTADO_MENSAJE_LABEL: Record<NonNullable<EventoHistorial["estadoMensaje"]>, string> = {
  enviado: "Enviado",
  entregado: "Entregado",
  leido: "Leído",
  fallido: "Fallido",
};

const ESTADO_OPORTUNIDAD_PILL: Record<
  NonNullable<EventoHistorial["oportunidadEstado"]>,
  "ok" | "err" | "neutral"
> = { ganada: "ok", perdida: "err", abierta: "neutral" };

const ESTADO_OPORTUNIDAD_LABEL: Record<NonNullable<EventoHistorial["oportunidadEstado"]>, string> = {
  ganada: "Ganada",
  perdida: "Perdida",
  abierta: "Abierta",
};

interface HistorialEventoProps {
  evento: EventoHistorial;
  // Acciones de notas (solo las usa el evento de tipo nota). El padre
  // resuelve la promesa y actualiza la línea de tiempo.
  onGuardarNota: (notaPublicId: string, cuerpo: string) => Promise<void>;
  onEliminarNota: (notaPublicId: string) => Promise<void>;
  // true mientras alguna operación de nota está en curso.
  ocupadoNota: boolean;
}

export const HistorialEvento: FC<HistorialEventoProps> = ({
  evento,
  onGuardarNota,
  onEliminarNota,
  ocupadoNota,
}) => {
  const [editando, setEditando] = useState(false);
  const [textoEdicion, setTextoEdicion] = useState("");
  const [confirmandoEliminar, setConfirmandoEliminar] = useState(false);
  const [errorNota, setErrorNota] = useState<string | null>(null);

  const guardarEdicion = async () => {
    if (!textoEdicion.trim()) return;
    setErrorNota(null);
    try {
      await onGuardarNota(evento.publicId, textoEdicion.trim());
      setEditando(false);
    } catch {
      setErrorNota("No se pudo guardar la nota.");
    }
  };

  const eliminar = async () => {
    setErrorNota(null);
    try {
      await onEliminarNota(evento.publicId);
      setConfirmandoEliminar(false);
    } catch {
      setErrorNota("No se pudo eliminar la nota.");
    }
  };

  const icono =
    evento.tipo === "mensaje" ? (
      evento.direccion === "entrante" ? (
        <ArrowDownLeft className="size-4" aria-hidden />
      ) : (
        <ArrowUpRight className="size-4" aria-hidden />
      )
    ) : evento.tipo === "nota" ? (
      <StickyNote className="size-4" aria-hidden />
    ) : (
      <Target className="size-4" aria-hidden />
    );

  const editada =
    evento.tipo === "nota" &&
    evento.notaActualizadoEn !== null &&
    evento.notaActualizadoEn !== evento.creadoEn;

  return (
    <li className="flex gap-3">
      <span
        className="flex-none w-9 h-9 rounded-full grid place-items-center bg-surface-2 border border-border text-ink-2"
        aria-hidden
      >
        {icono}
      </span>
      <div className="min-w-0 flex-1 bg-surface border border-border rounded-xl px-4 py-3">
        {evento.tipo === "mensaje" && (
          <>
            <div className="flex items-center gap-2 flex-wrap">
              {evento.canal && <Pill variant={CANAL_PILL[evento.canal]}>{CANAL_LABEL[evento.canal]}</Pill>}
              <span className="text-sm font-semibold">
                {evento.direccion === "entrante" ? "Mensaje recibido" : "Mensaje enviado"}
              </span>
              {evento.estadoMensaje && (
                <span className="text-ink-3 text-xs">{ESTADO_MENSAJE_LABEL[evento.estadoMensaje]}</span>
              )}
            </div>
            <p className="text-sm leading-relaxed whitespace-pre-wrap break-words mt-2">{evento.cuerpo}</p>
            {evento.conversacionPublicId && (
              <Link
                to={`/crm/bandeja/${evento.conversacionPublicId}`}
                className="inline-block text-[13px] text-brand font-medium mt-2 hover:underline"
              >
                Ver en la conversación
              </Link>
            )}
          </>
        )}

        {evento.tipo === "nota" && (
          <>
            <div className="flex items-center gap-2 flex-wrap">
              <Pill variant="brand">Nota</Pill>
              {editada && <span className="text-ink-3 text-xs">Editada</span>}
            </div>
            {editando ? (
              <div className="mt-2">
                <Textarea
                  value={textoEdicion}
                  onChange={(event) => setTextoEdicion(event.target.value)}
                  aria-label="Editar nota"
                />
                <div className="flex gap-2 mt-2">
                  <Button
                    type="button"
                    size="sm"
                    disabled={!textoEdicion.trim() || ocupadoNota}
                    loading={ocupadoNota}
                    onClick={() => void guardarEdicion()}
                  >
                    Guardar
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={ocupadoNota}
                    onClick={() => setEditando(false)}
                  >
                    Cancelar
                  </Button>
                </div>
              </div>
            ) : (
              <>
                <p className="text-sm leading-relaxed whitespace-pre-wrap break-words mt-2">{evento.cuerpo}</p>
                <div className="flex items-center gap-1 mt-2">
                  <button
                    type="button"
                    disabled={ocupadoNota}
                    onClick={() => {
                      setTextoEdicion(evento.cuerpo ?? "");
                      setEditando(true);
                    }}
                    className="inline-flex items-center gap-1 text-xs text-ink-2 hover:text-ink px-1.5 py-1 rounded-md disabled:opacity-50"
                  >
                    <Pencil className="size-3.5" aria-hidden />
                    Editar
                  </button>
                  {confirmandoEliminar ? (
                    <span className="inline-flex items-center gap-1.5 text-xs ml-1">
                      <span className="text-ink-2">¿Eliminar esta nota?</span>
                      <button
                        type="button"
                        disabled={ocupadoNota}
                        onClick={() => void eliminar()}
                        className="font-semibold text-err-ink hover:underline disabled:opacity-50"
                      >
                        Eliminar
                      </button>
                      <button
                        type="button"
                        disabled={ocupadoNota}
                        onClick={() => setConfirmandoEliminar(false)}
                        className="text-ink-2 hover:text-ink hover:underline disabled:opacity-50"
                      >
                        Cancelar
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={ocupadoNota}
                      onClick={() => setConfirmandoEliminar(true)}
                      className="inline-flex items-center gap-1 text-xs text-ink-2 hover:text-err-ink px-1.5 py-1 rounded-md disabled:opacity-50"
                    >
                      <Trash2 className="size-3.5" aria-hidden />
                      Eliminar
                    </button>
                  )}
                </div>
              </>
            )}
            {errorNota && (
              <div className="mt-2">
                <Alert variant="err" title="Algo salió mal" onClose={() => setErrorNota(null)}>
                  {errorNota}
                </Alert>
              </div>
            )}
          </>
        )}

        {evento.tipo === "oportunidad" && (
          <>
            <div className="flex items-center gap-2 flex-wrap">
              {evento.oportunidadEstado && (
                <Pill variant={ESTADO_OPORTUNIDAD_PILL[evento.oportunidadEstado]}>
                  {ESTADO_OPORTUNIDAD_LABEL[evento.oportunidadEstado]}
                </Pill>
              )}
              <span className="text-sm font-semibold">
                Oportunidad {evento.esCreacion ? "creada" : "actualizada"}
              </span>
            </div>
            <p className="text-sm font-medium mt-2 break-words">{evento.oportunidadNombre}</p>
            <p className="text-ink-2 text-[13px] mt-0.5">
              {evento.oportunidadValor !== null &&
                evento.oportunidadMoneda !== null &&
                formatMoneda(evento.oportunidadValor, evento.oportunidadMoneda)}
              {evento.etapaNombre && ` · ${evento.etapaNombre}`}
              {evento.embudoNombre && ` · ${evento.embudoNombre}`}
            </p>
            {evento.embudoPublicId && (
              <Link
                to={`/crm/embudos/${evento.embudoPublicId}`}
                className="inline-block text-[13px] text-brand font-medium mt-2 hover:underline"
              >
                Ver en el embudo
              </Link>
            )}
          </>
        )}

        <p className="text-ink-3 text-xs mt-2">{formatFechaHora(evento.creadoEn)}</p>
      </div>
    </li>
  );
};
