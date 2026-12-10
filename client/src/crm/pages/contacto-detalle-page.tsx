import { useCallback, useEffect, useState, type FC } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ArrowLeft, History, MessageSquare, Phone } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { useContacts } from "../../contacts/hooks/use-contacts";
import type { Contacto } from "../../contacts/types/contacto";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { Avatar } from "../../ui/components/avatar";
import { Button } from "../../ui/components/button";
import { EmptyState } from "../../ui/components/empty-state";
import { Spinner } from "../../ui/components/spinner";
import { Textarea } from "../../ui/components/textarea";
import { HistorialEvento } from "../components/historial-evento";
import { useCrm } from "../hooks/use-crm";
import type { EventoHistorial } from "../types/crm";
import { formatFechaHora, inicialesDeNombre, nombreContacto, nombreNegocio } from "../utils/crm-utils";

const POR_PAGINA = 20;

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

export const ContactoDetallePage: FC = () => {
  const { contactoPublicId } = useParams<{ contactoPublicId: string }>();
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const { obtenerContacto } = useContacts();
  const {
    obtenerHistorialContacto,
    crearNotaContacto,
    actualizarNotaContacto,
    eliminarNotaContacto,
    obtenerConversacionDeContacto,
  } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [contacto, setContacto] = useState<Contacto | null>(null);
  const [eventos, setEventos] = useState<EventoHistorial[]>([]);
  const [total, setTotal] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [hayMas, setHayMas] = useState(false);
  const [cargando, setCargando] = useState(true);
  const [cargandoMas, setCargandoMas] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accionError, setAccionError] = useState<string | null>(null);

  const [notaNueva, setNotaNueva] = useState("");
  const [guardandoNota, setGuardandoNota] = useState(false);
  const [ocupadoNota, setOcupadoNota] = useState(false);
  const [sinConversacion, setSinConversacion] = useState(false);

  const cargarHistorial = useCallback(
    async (paginaACargar: number, reemplazar: boolean) => {
      if (!contactoPublicId) return;
      if (reemplazar) {
        setCargando(true);
        setError(null);
      } else {
        setCargandoMas(true);
      }
      try {
        const resultado = await obtenerHistorialContacto(contactoPublicId, paginaACargar, POR_PAGINA);
        setContacto((actual) =>
          actual ?? {
            publicId: resultado.contacto.publicId,
            telefono: resultado.contacto.telefono,
            variables: resultado.contacto.variables,
            creadoEn: "",
          },
        );
        setEventos((actuales) => (reemplazar ? resultado.eventos : [...actuales, ...resultado.eventos]));
        setTotal(resultado.total);
        setPagina(paginaACargar);
        setHayMas(paginaACargar * POR_PAGINA < resultado.total);
      } catch (err) {
        if (reemplazar) {
          setError(err instanceof ApiError ? err.message : "No se pudo cargar el historial.");
        } else {
          setAccionError(err instanceof ApiError ? err.message : "No se pudieron cargar más eventos.");
        }
      } finally {
        setCargando(false);
        setCargandoMas(false);
      }
    },
    [contactoPublicId, obtenerHistorialContacto],
  );

  useEffect(() => {
    Promise.all([obtenerSesionActual(), obtenerMiPlan()])
      .then(([sesion, miPlan]) => {
        setUsuario(sesion);
        setPlan(miPlan);
      })
      .catch(() => setUsuario(null));
  }, [obtenerSesionActual, obtenerMiPlan]);

  useEffect(() => {
    if (!contactoPublicId) return;
    // El historial ya trae teléfono y variables; el detalle del contacto
    // solo suma la fecha de creación. Si falla, la página sigue con el
    // historial.
    obtenerContacto(contactoPublicId)
      .then((detalle) => setContacto(detalle))
      .catch(() => undefined);
    void cargarHistorial(1, true);
  }, [contactoPublicId, obtenerContacto, cargarHistorial]);

  const salir = async () => {
    await cerrarSesion();
    navigate("/login");
  };

  const agregarNota = async () => {
    if (!contactoPublicId || !notaNueva.trim()) return;
    setGuardandoNota(true);
    setOcupadoNota(true);
    setAccionError(null);
    try {
      await crearNotaContacto(contactoPublicId, notaNueva.trim());
      setNotaNueva("");
      // La nota nueva es el evento más reciente: recargar desde la
      // primera página.
      await cargarHistorial(1, true);
    } catch (err) {
      setAccionError(err instanceof ApiError ? err.message : "No se pudo agregar la nota.");
    } finally {
      setGuardandoNota(false);
      setOcupadoNota(false);
    }
  };

  const guardarNota = async (notaPublicId: string, cuerpo: string) => {
    if (!contactoPublicId) return;
    setOcupadoNota(true);
    try {
      const actualizada = await actualizarNotaContacto(contactoPublicId, notaPublicId, cuerpo);
      setEventos((actuales) =>
        actuales.map((evento) =>
          evento.tipo === "nota" && evento.publicId === notaPublicId
            ? { ...evento, cuerpo: actualizada.cuerpo, notaActualizadoEn: actualizada.actualizadoEn }
            : evento,
        ),
      );
    } finally {
      setOcupadoNota(false);
    }
  };

  const eliminarNota = async (notaPublicId: string) => {
    if (!contactoPublicId) return;
    setOcupadoNota(true);
    try {
      await eliminarNotaContacto(contactoPublicId, notaPublicId);
      setEventos((actuales) =>
        actuales.filter((evento) => !(evento.tipo === "nota" && evento.publicId === notaPublicId)),
      );
      setTotal((valor) => Math.max(0, valor - 1));
    } finally {
      setOcupadoNota(false);
    }
  };

  const irAConversacion = async () => {
    if (!contactoPublicId) return;
    setSinConversacion(false);
    setAccionError(null);
    try {
      const conversacion = await obtenerConversacionDeContacto(contactoPublicId);
      navigate(`/crm/bandeja/${conversacion.publicId}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setSinConversacion(true);
      } else {
        setAccionError(err instanceof ApiError ? err.message : "No se pudo abrir la conversación.");
      }
    }
  };

  const nombreMostrar = contacto ? nombreContacto(contacto) : "Contacto";
  const negocio = contacto ? nombreNegocio(contacto) : null;

  return (
    <AppShell
      activeHref="/crm/bandeja"
      pageTitle="Bandeja"
      logoLabel="Pulso"
      tenantNombre={usuario?.tenantNombre ?? ""}
      planNombre={plan?.nombre ?? ""}
      userName={usuario?.email ?? ""}
      userInitials={usuario ? inicialesDe(usuario.email) : "--"}
      userRolLabel={usuario ? ROL_LABEL[usuario.rol] : ""}
      onCerrarSesion={salir}
    >
      <Link to="/crm/bandeja" className="inline-flex items-center gap-1.5 text-sm text-ink-2 hover:text-ink mb-4">
        <ArrowLeft className="size-4" aria-hidden />
        Volver a la bandeja
      </Link>

      {error && (
        <div className="mb-4.5">
          <Alert variant="err" title="Algo salió mal" onClose={() => setError(null)}>
            {error}
          </Alert>
        </div>
      )}

      {cargando ? (
        <div className="grid place-items-center py-16">
          <Spinner />
        </div>
      ) : !contacto ? (
        <EmptyState
          icon={History}
          title="Contacto no encontrado"
          description="Puede que no exista o no sea de tu organización."
        />
      ) : (
        <div className="max-w-3xl">
          <div className="bg-surface border border-border rounded-xl px-4 py-4 md:px-5">
            <div className="flex items-start gap-3">
              <Avatar initials={inicialesDeNombre(nombreMostrar)} variant="brand" className="w-12 h-12 text-base" />
              <div className="min-w-0 flex-1">
                <h1 className="text-[19px] font-semibold leading-snug break-words">{nombreMostrar}</h1>
                <a
                  href={`tel:${contacto.telefono}`}
                  className="flex items-center gap-1.5 text-ink-2 text-sm mt-0.5 hover:text-ink"
                >
                  <Phone className="size-3.5 flex-none" aria-hidden />
                  {contacto.telefono}
                </a>
                {negocio && <p className="text-ink-2 text-sm mt-0.5 truncate">{negocio}</p>}
                {contacto.creadoEn && (
                  <p className="text-ink-3 text-xs mt-1.5">Contacto desde {formatFechaHora(contacto.creadoEn)}</p>
                )}
              </div>
            </div>
            <div className="flex gap-2 mt-4 flex-wrap">
              <Button type="button" variant="secondary" size="sm" onClick={() => void irAConversacion()}>
                <MessageSquare className="size-4" aria-hidden />
                Ir a la conversación
              </Button>
            </div>
            {sinConversacion && (
              <p className="text-ink-2 text-[13px] mt-3">Este contacto todavía no tiene conversaciones.</p>
            )}
          </div>

          {accionError && (
            <div className="mt-4">
              <Alert variant="err" title="Algo salió mal" onClose={() => setAccionError(null)}>
                {accionError}
              </Alert>
            </div>
          )}

          <div className="bg-surface border border-border rounded-xl px-4 py-4 md:px-5 mt-4">
            <h2 className="font-semibold text-[15px] mb-3">Agregar nota</h2>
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
          </div>

          <div className="mt-6">
            <div className="flex items-baseline justify-between gap-3 mb-3">
              <h2 className="font-semibold text-[15px]">Historial</h2>
              <p className="text-ink-2 text-xs">
                {total} {total === 1 ? "evento" : "eventos"}
              </p>
            </div>
            {eventos.length === 0 ? (
              <EmptyState
                icon={History}
                title="Todavía no hay historial"
                description="Los mensajes, las notas y los movimientos de oportunidades de este contacto aparecen aquí."
              />
            ) : (
              <>
                <ul className="space-y-3">
                  {eventos.map((evento) => (
                    <HistorialEvento
                      key={`${evento.tipo}-${evento.publicId}`}
                      evento={evento}
                      onGuardarNota={guardarNota}
                      onEliminarNota={eliminarNota}
                      ocupadoNota={ocupadoNota}
                    />
                  ))}
                </ul>
                {hayMas && (
                  <div className="flex justify-center mt-4">
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      loading={cargandoMas}
                      onClick={() => void cargarHistorial(pagina + 1, false)}
                    >
                      Cargar más eventos
                    </Button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
};
