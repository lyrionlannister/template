import { useCallback, useEffect, useRef, useState, type FC } from "react";
import { Link } from "react-router";
import { History, Phone, StickyNote, UserMinus, UserPlus, X } from "lucide-react";
import { ApiError } from "../../shared/types/api-error";
import { formatFecha } from "../../shared/utils/format-fecha";
import { cn } from "../../shared/utils/cn";
import { Alert } from "../../ui/components/alert";
import { Avatar } from "../../ui/components/avatar";
import { Button } from "../../ui/components/button";
import { Field } from "../../ui/components/field";
import { Input } from "../../ui/components/input";
import { Pill } from "../../ui/components/pill";
import { Select } from "../../ui/components/select";
import { Spinner } from "../../ui/components/spinner";
import { Textarea } from "../../ui/components/textarea";
import { useCrm } from "../hooks/use-crm";
import type { Embudo, NotaContacto, Oportunidad } from "../types/crm";
import {
  etiquetaAsignado,
  formatFechaHora,
  formatMoneda,
  inicialesDeNombre,
  nombreContacto,
  nombreNegocio,
} from "../utils/crm-utils";

const ESTADO_PILL: Record<Oportunidad["estado"], "ok" | "err" | "neutral"> = {
  ganada: "ok",
  perdida: "err",
  abierta: "neutral",
};

const ESTADO_LABEL: Record<Oportunidad["estado"], string> = {
  ganada: "Ganada",
  perdida: "Perdida",
  abierta: "Abierta",
};

interface OportunidadDrawerProps {
  oportunidad: Oportunidad | null;
  embudo: Embudo | null;
  usuarioPublicId: string | null;
  abrirEnNotas: boolean;
  onClose: () => void;
  onActualizada: (oportunidad: Oportunidad) => void;
}

export const OportunidadDrawer: FC<OportunidadDrawerProps> = ({
  oportunidad,
  embudo,
  usuarioPublicId,
  abrirEnNotas,
  onClose,
  onActualizada,
}) => {
  const { obtenerOportunidad, actualizarOportunidad, listarNotasContacto, crearNotaContacto } = useCrm();

  const [visible, setVisible] = useState(false);
  const [detalle, setDetalle] = useState<Oportunidad | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [guardadoOk, setGuardadoOk] = useState(false);

  const [nombre, setNombre] = useState("");
  const [valor, setValor] = useState("");
  const [probabilidad, setProbabilidad] = useState(0);
  const [fechaCierre, setFechaCierre] = useState("");
  const [proximoPaso, setProximoPaso] = useState("");
  const [etapaPublicId, setEtapaPublicId] = useState("");

  const [notas, setNotas] = useState<NotaContacto[]>([]);
  const [cargandoNotas, setCargandoNotas] = useState(false);
  const [notaNueva, setNotaNueva] = useState("");
  const [guardandoNota, setGuardandoNota] = useState(false);
  const [notasError, setNotasError] = useState<string | null>(null);

  const notasRef = useRef<HTMLDivElement>(null);
  const timeoutCierre = useRef<number | null>(null);
  // Id de la oportunidad cuya animación de entrada ya se hizo: si el padre
  // reemplaza el objeto tras guardar, no se re-anima el panel.
  const animadaPublicId = useRef<string | null>(null);

  // Entrada/salida con transición: se monta al abrir y se desmonta 200 ms
  // después de iniciar el cierre, para que el deslizamiento se vea.
  useEffect(() => {
    if (!oportunidad) {
      animadaPublicId.current = null;
      return;
    }
    if (animadaPublicId.current === oportunidad.publicId) return;
    animadaPublicId.current = oportunidad.publicId;
    setDetalle(oportunidad);
    setVisible(false);
    const raf = requestAnimationFrame(() => setVisible(true));
    return () => cancelAnimationFrame(raf);
  }, [oportunidad]);

  useEffect(
    () => () => {
      if (timeoutCierre.current !== null) window.clearTimeout(timeoutCierre.current);
    },
    [],
  );

  const cerrar = useCallback(() => {
    setVisible(false);
    timeoutCierre.current = window.setTimeout(onClose, 200);
  }, [onClose]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") cerrar();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [cerrar]);

  // Al abrir: detalle fresco + notas del contacto.
  useEffect(() => {
    if (!oportunidad) return;
    setCargando(true);
    setError(null);
    setGuardadoOk(false);
    obtenerOportunidad(oportunidad.publicId)
      .then((fresca) => {
        setDetalle(fresca);
        setNombre(fresca.nombre);
        setValor(fresca.valor);
        setProbabilidad(fresca.probabilidad);
        setFechaCierre(fresca.fechaCierreEsperada ?? "");
        setProximoPaso(fresca.proximoPaso ?? "");
        setEtapaPublicId(fresca.etapaPublicId);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "No se pudo cargar la oportunidad.");
        setNombre(oportunidad.nombre);
        setValor(oportunidad.valor);
        setProbabilidad(oportunidad.probabilidad);
        setFechaCierre(oportunidad.fechaCierreEsperada ?? "");
        setProximoPaso(oportunidad.proximoPaso ?? "");
        setEtapaPublicId(oportunidad.etapaPublicId);
      })
      .finally(() => setCargando(false));
  }, [oportunidad, obtenerOportunidad]);

  useEffect(() => {
    if (!oportunidad?.contacto) {
      setNotas([]);
      return;
    }
    setCargandoNotas(true);
    setNotasError(null);
    listarNotasContacto(oportunidad.contacto.publicId, 1, 50)
      .then((resultado) => setNotas(resultado.notas))
      .catch((err) =>
        setNotasError(err instanceof ApiError ? err.message : "No se pudieron cargar las notas."),
      )
      .finally(() => setCargandoNotas(false));
  }, [oportunidad, listarNotasContacto]);

  // Si se abrió desde el icono de notas, baja hasta esa sección.
  useEffect(() => {
    if (visible && abrirEnNotas) {
      const timer = window.setTimeout(() => notasRef.current?.scrollIntoView({ behavior: "smooth" }), 250);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [visible, abrirEnNotas]);

  if (!oportunidad || !detalle) return null;

  const contacto = detalle.contacto;
  const nombreMostrar = nombreContacto(contacto);
  const negocio = nombreNegocio(contacto);
  const asignadaAMi =
    !!usuarioPublicId && !!detalle.asignadoUsuarioPublicId && detalle.asignadoUsuarioPublicId === usuarioPublicId;

  const guardar = async () => {
    setGuardando(true);
    setError(null);
    setGuardadoOk(false);
    try {
      const actualizada = await actualizarOportunidad(detalle.publicId, {
        nombre: nombre.trim() || detalle.nombre,
        valor: valor.trim() || "0",
        probabilidad,
        fechaCierreEsperada: fechaCierre || null,
        proximoPaso: proximoPaso.trim() || null,
        etapaPublicId,
      });
      setDetalle(actualizada);
      setGuardadoOk(true);
      onActualizada(actualizada);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar la oportunidad.");
    } finally {
      setGuardando(false);
    }
  };

  const asignar = async (asignadoUsuarioPublicId: string | null) => {
    setGuardando(true);
    setError(null);
    try {
      const actualizada = await actualizarOportunidad(detalle.publicId, { asignadoUsuarioPublicId });
      setDetalle(actualizada);
      onActualizada(actualizada);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo asignar la oportunidad.");
    } finally {
      setGuardando(false);
    }
  };

  const agregarNota = async () => {
    if (!contacto || !notaNueva.trim()) return;
    setGuardandoNota(true);
    setNotasError(null);
    try {
      const nota = await crearNotaContacto(contacto.publicId, notaNueva.trim());
      setNotas((actuales) => [nota, ...actuales]);
      setNotaNueva("");
    } catch (err) {
      setNotasError(err instanceof ApiError ? err.message : "No se pudo agregar la nota.");
    } finally {
      setGuardandoNota(false);
    }
  };

  return (
    <div className="fixed inset-0 z-110" aria-modal="true" role="dialog" aria-label={`Oportunidad ${nombreMostrar}`}>
      <div
        className={cn(
          "absolute inset-0 bg-[rgba(24,22,38,.48)] backdrop-blur-[3px] transition-opacity duration-200 ease-out",
          visible ? "opacity-100" : "opacity-0",
        )}
        onClick={cerrar}
      />
      <aside
        className={cn(
          "absolute top-0 right-0 h-full w-full max-w-105 bg-surface shadow-lg flex flex-col",
          "transition-transform duration-200 ease-out",
          visible ? "translate-x-0" : "translate-x-full",
        )}
      >
        <header className="flex items-start justify-between gap-3 px-5 py-4 border-b border-border flex-none">
          <div className="flex items-start gap-3 min-w-0">
            <Avatar initials={inicialesDeNombre(nombreMostrar)} variant="brand" />
            <div className="min-w-0">
              <h2 className="font-semibold text-[17px] leading-snug break-words">{nombreMostrar}</h2>
              {contacto?.telefono && (
                <a
                  href={`tel:${contacto.telefono}`}
                  className="flex items-center gap-1.5 text-ink-2 text-[13px] mt-0.5 hover:text-ink"
                >
                  <Phone className="size-3.5 flex-none" aria-hidden />
                  {contacto.telefono}
                </a>
              )}
              {negocio && <p className="text-ink-2 text-[13px] mt-0.5 truncate">{negocio}</p>}
              {contacto && (
                <Link
                  to={`/crm/contactos/${contacto.publicId}`}
                  className="inline-flex items-center gap-1.5 text-brand text-[13px] font-medium mt-1.5 hover:underline"
                >
                  <History className="size-3.5" aria-hidden />
                  Ver historial del contacto
                </Link>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={cerrar}
            className="w-9 h-9 grid place-items-center rounded-lg text-ink-3 hover:bg-surface-2 hover:text-ink flex-none"
            aria-label="Cerrar"
          >
            <X className="size-5" aria-hidden />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {error && (
            <div className="mb-4">
              <Alert variant="err" title="Algo salió mal" onClose={() => setError(null)}>
                {error}
              </Alert>
            </div>
          )}

          {cargando ? (
            <div className="grid place-items-center py-12">
              <Spinner />
            </div>
          ) : (
            <>
              <div className="flex items-center gap-2 flex-wrap mb-4">
                <Pill variant={ESTADO_PILL[detalle.estado]}>{ESTADO_LABEL[detalle.estado]}</Pill>
                <span className="text-ink-3 text-xs">
                  Creada el {detalle.creadoEn ? formatFecha(detalle.creadoEn.slice(0, 10)) : "—"}
                </span>
              </div>

              <Field label="Nombre de la oportunidad" htmlFor="drawer-nombre">
                <Input
                  id="drawer-nombre"
                  value={nombre}
                  onChange={(event) => setNombre(event.target.value)}
                />
              </Field>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Valor" htmlFor="drawer-valor">
                  <Input
                    id="drawer-valor"
                    type="number"
                    min="0"
                    step="1"
                    inputMode="decimal"
                    value={valor}
                    onChange={(event) => setValor(event.target.value)}
                  />
                </Field>
                <Field label="Moneda" htmlFor="drawer-moneda">
                  <Input id="drawer-moneda" value={detalle.moneda} disabled />
                </Field>
              </div>
              <p className="-mt-3 mb-4.5 text-ink-3 text-xs">
                {formatMoneda(valor || "0", detalle.moneda)}
              </p>

              <Field label="Etapa" htmlFor="drawer-etapa">
                <Select
                  id="drawer-etapa"
                  value={etapaPublicId}
                  onChange={(event) => setEtapaPublicId(event.target.value)}
                  options={(embudo?.etapas ?? []).map((etapa) => ({ value: etapa.publicId, label: etapa.nombre }))}
                />
              </Field>

              <Field label="Pipeline" htmlFor="drawer-pipeline">
                <Input id="drawer-pipeline" value={embudo?.nombre ?? "—"} disabled />
              </Field>
              <p className="-mt-3 mb-4.5 text-ink-3 text-xs">
                Para cambiar de embudo usa el menú «Mover» de la tarjeta.
              </p>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Probabilidad (%)" htmlFor="drawer-probabilidad">
                  <Input
                    id="drawer-probabilidad"
                    type="number"
                    min="0"
                    max="100"
                    step="1"
                    value={String(probabilidad)}
                    onChange={(event) => setProbabilidad(Number(event.target.value))}
                  />
                </Field>
                <Field label="Cierre esperado" htmlFor="drawer-cierre">
                  <Input
                    id="drawer-cierre"
                    type="date"
                    value={fechaCierre}
                    onChange={(event) => setFechaCierre(event.target.value)}
                  />
                </Field>
              </div>

              <Field label="Próximo paso" htmlFor="drawer-proximo-paso">
                <Input
                  id="drawer-proximo-paso"
                  value={proximoPaso}
                  onChange={(event) => setProximoPaso(event.target.value)}
                  placeholder="Ej. Llamar para confirmar la demo"
                />
              </Field>

              <div className="mb-4.5">
                <p className="block text-[13.5px] font-semibold mb-1.75">Asignado</p>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm text-ink-2">{etiquetaAsignado(detalle.asignadoUsuarioPublicId, usuarioPublicId)}</span>
                  {asignadaAMi ? (
                    <Button type="button" variant="secondary" size="sm" onClick={() => void asignar(null)}>
                      <UserMinus className="size-4" aria-hidden />
                      Quitar asignación
                    </Button>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={!usuarioPublicId}
                      onClick={() => usuarioPublicId && void asignar(usuarioPublicId)}
                    >
                      <UserPlus className="size-4" aria-hidden />
                      Asignarme
                    </Button>
                  )}
                </div>
              </div>

              <div className="flex gap-2.5 flex-wrap">
                <Button type="button" onClick={() => void guardar()} loading={guardando}>
                  Guardar cambios
                </Button>
                {guardadoOk && <span className="text-sm text-ok-ink self-center">Guardado.</span>}
              </div>

              <div ref={notasRef} className="mt-6 pt-5 border-t border-border">
                <h3 className="flex items-center gap-2 font-semibold text-[15px] mb-3">
                  <StickyNote className="size-4 text-ink-3" aria-hidden />
                  Notas
                </h3>
                {contacto ? (
                  <>
                    {notasError && (
                      <div className="mb-3">
                        <Alert variant="err" title="Algo salió mal" onClose={() => setNotasError(null)}>
                          {notasError}
                        </Alert>
                      </div>
                    )}
                    {cargandoNotas ? (
                      <div className="grid place-items-center py-6">
                        <Spinner />
                      </div>
                    ) : notas.length === 0 ? (
                      <p className="text-ink-3 text-sm mb-3">Todavía no hay notas para este contacto.</p>
                    ) : (
                      <ul className="space-y-2.5 mb-3">
                        {notas.map((nota) => (
                          <li key={nota.publicId} className="bg-surface-2/60 border border-border rounded-xl px-3.5 py-3">
                            <p className="text-sm leading-relaxed whitespace-pre-wrap break-words">{nota.cuerpo}</p>
                            <p className="text-ink-3 text-xs mt-1.5">{formatFechaHora(nota.creadoEn)}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                    <Textarea
                      value={notaNueva}
                      onChange={(event) => setNotaNueva(event.target.value)}
                      placeholder="Escribe una nota sobre este contacto…"
                      aria-label="Nueva nota"
                    />
                    <div className="flex justify-end mt-2.5">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        disabled={!notaNueva.trim()}
                        loading={guardandoNota}
                        onClick={() => void agregarNota()}
                      >
                        Agregar nota
                      </Button>
                    </div>
                  </>
                ) : (
                  <p className="text-ink-3 text-sm">Esta oportunidad no tiene contacto asociado.</p>
                )}
              </div>
            </>
          )}
        </div>
      </aside>
    </div>
  );
};
