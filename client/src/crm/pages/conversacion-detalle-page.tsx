import { useCallback, useEffect, useRef, useState, type FC } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ArrowLeft, CheckCheck, History, UserMinus, UserPlus } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { Button } from "../../ui/components/button";
import { EmptyState } from "../../ui/components/empty-state";
import { Pill } from "../../ui/components/pill";
import { Spinner } from "../../ui/components/spinner";
import { MensajeBurbuja } from "../components/mensaje-burbuja";
import { RespuestaConversacion } from "../components/respuesta-conversacion";
import { useCrm } from "../hooks/use-crm";
import type { Conversacion, Mensaje } from "../types/crm";
import { dentroDeVentana } from "../utils/crm-utils";

const POR_PAGINA_MENSAJES = 50;

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

const CANAL_LABEL: Record<Conversacion["canal"], string> = {
  whatsapp: "WhatsApp",
  sms: "SMS",
  rcs: "RCS",
};

const CANAL_PILL: Record<Conversacion["canal"], "wa" | "sms" | "rcs"> = {
  whatsapp: "wa",
  sms: "sms",
  rcs: "rcs",
};

export const ConversacionDetallePage: FC = () => {
  const { conversacionPublicId } = useParams<{ conversacionPublicId: string }>();
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const {
    obtenerConversacion,
    asignarConversacion,
    cambiarEstadoConversacion,
    marcarConversacionLeida,
  } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [conversacion, setConversacion] = useState<Conversacion | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [totalMensajes, setTotalMensajes] = useState(0);
  const [paginaMasAntigua, setPaginaMasAntigua] = useState(1);
  const [cargando, setCargando] = useState(true);
  const [cargandoAnteriores, setCargandoAnteriores] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accionError, setAccionError] = useState<string | null>(null);
  const leidoMarcado = useRef(false);

  const cargar = useCallback(async () => {
    if (!conversacionPublicId) return;
    setCargando(true);
    setError(null);
    try {
      const primera = await obtenerConversacion(conversacionPublicId, 1, POR_PAGINA_MENSAJES);
      setTotalMensajes(primera.totalMensajes);
      if (primera.totalMensajes <= POR_PAGINA_MENSAJES) {
        setConversacion(primera.conversacion);
        setMensajes(primera.mensajes);
        setPaginaMasAntigua(1);
      } else {
        // Los mensajes vienen en orden ascendente: la última página trae
        // los más recientes, que son los que el agente quiere ver.
        const ultimaPagina = Math.ceil(primera.totalMensajes / POR_PAGINA_MENSAJES);
        const ultima = await obtenerConversacion(conversacionPublicId, ultimaPagina, POR_PAGINA_MENSAJES);
        setConversacion(ultima.conversacion);
        setMensajes(ultima.mensajes);
        setPaginaMasAntigua(ultimaPagina);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cargar la conversación.");
    } finally {
      setCargando(false);
    }
  }, [conversacionPublicId, obtenerConversacion]);

  useEffect(() => {
    Promise.all([obtenerSesionActual(), obtenerMiPlan()])
      .then(([sesion, miPlan]) => {
        setUsuario(sesion);
        setPlan(miPlan);
      })
      .catch(() => setUsuario(null));
  }, [obtenerSesionActual, obtenerMiPlan]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  // Al abrir el hilo se marca como leído (no_leidos a 0). El GET de
  // detalle no lo hace solo.
  useEffect(() => {
    if (!conversacionPublicId || leidoMarcado.current) return;
    leidoMarcado.current = true;
    marcarConversacionLeida(conversacionPublicId)
      .then((actualizada) => setConversacion(actualizada))
      .catch(() => undefined);
  }, [conversacionPublicId, marcarConversacionLeida]);

  const salir = async () => {
    await cerrarSesion();
    navigate("/login");
  };

  const cargarAnteriores = async () => {
    if (!conversacionPublicId || paginaMasAntigua <= 1) return;
    setCargandoAnteriores(true);
    try {
      const anterior = await obtenerConversacion(
        conversacionPublicId,
        paginaMasAntigua - 1,
        POR_PAGINA_MENSAJES,
      );
      setMensajes((actuales) => [...anterior.mensajes, ...actuales]);
      setPaginaMasAntigua((pagina) => pagina - 1);
    } catch {
      setAccionError("No se pudieron cargar los mensajes anteriores.");
    } finally {
      setCargandoAnteriores(false);
    }
  };

  const alEnviarMensaje = useCallback((mensaje: Mensaje) => {
    setMensajes((actuales) => [...actuales, mensaje]);
    setTotalMensajes((total) => total + 1);
    setConversacion((actual) =>
      actual ? { ...actual, ultimoMensajeEn: mensaje.creadoEn } : actual,
    );
  }, []);

  const asignar = async (asignadoUsuarioPublicId: string | null) => {
    if (!conversacion) return;
    setAccionError(null);
    try {
      const actualizada = await asignarConversacion(conversacion.publicId, asignadoUsuarioPublicId);
      setConversacion(actualizada);
    } catch (err) {
      setAccionError(err instanceof ApiError ? err.message : "No se pudo asignar la conversación.");
    }
  };

  const cambiarEstado = async () => {
    if (!conversacion) return;
    setAccionError(null);
    try {
      const actualizada = await cambiarEstadoConversacion(
        conversacion.publicId,
        conversacion.estado === "abierta" ? "cerrada" : "abierta",
      );
      setConversacion(actualizada);
    } catch (err) {
      setAccionError(err instanceof ApiError ? err.message : "No se pudo cambiar el estado.");
    }
  };

  const telefono = conversacion?.contacto?.telefono ?? "Sin contacto";
  const asignadaAMi =
    !!usuario && !!conversacion?.asignadoUsuarioPublicId && conversacion.asignadoUsuarioPublicId === usuario.publicId;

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
      ) : !conversacion ? (
        <EmptyState icon={CheckCheck} title="Conversación no encontrada" description="Puede que no exista o no sea de tu organización." />
      ) : (
        <div className="bg-surface border border-border rounded-xl overflow-hidden flex flex-col min-h-[60vh]">
          <div className="border-b border-border px-4 py-3 flex items-start justify-between gap-3 flex-wrap">
            <div className="min-w-0">
              <h1 className="text-[17px] font-semibold truncate">{telefono}</h1>
              <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                <Pill variant={CANAL_PILL[conversacion.canal]}>{CANAL_LABEL[conversacion.canal]}</Pill>
                <Pill variant={conversacion.estado === "abierta" ? "ok" : "neutral"}>
                  {conversacion.estado === "abierta" ? "Abierta" : "Cerrada"}
                </Pill>
                <span className="text-ink-3 text-xs">
                  {asignadaAMi ? "Asignada a ti" : conversacion.asignadoUsuarioPublicId ? "Asignada" : "Sin asignar"}
                </span>
                <span className="text-ink-3 text-xs">
                  {totalMensajes} {totalMensajes === 1 ? "mensaje" : "mensajes"}
                </span>
                {conversacion.contacto && (
                  <Link
                    to={`/crm/contactos/${conversacion.contacto.publicId}`}
                    className="inline-flex items-center gap-1 text-xs text-brand font-medium hover:underline"
                  >
                    <History className="size-3.5" aria-hidden />
                    Historial del contacto
                  </Link>
                )}
              </div>
            </div>
            <div className="flex gap-2 flex-wrap">
              {asignadaAMi ? (
                <Button type="button" variant="secondary" size="sm" onClick={() => asignar(null)}>
                  <UserMinus className="size-4" aria-hidden />
                  Quitar asignación
                </Button>
              ) : (
                <Button type="button" variant="secondary" size="sm" onClick={() => usuario && asignar(usuario.publicId)}>
                  <UserPlus className="size-4" aria-hidden />
                  Asignarme
                </Button>
              )}
              <Button type="button" variant="secondary" size="sm" onClick={cambiarEstado}>
                {conversacion.estado === "abierta" ? "Cerrar" : "Reabrir"}
              </Button>
            </div>
          </div>

          {accionError && (
            <div className="px-4 pt-3">
              <Alert variant="err" title="Algo salió mal" onClose={() => setAccionError(null)}>
                {accionError}
              </Alert>
            </div>
          )}

          <div className="flex-1 overflow-y-auto px-3 md:px-4 py-4 flex flex-col gap-2.5">
            {paginaMasAntigua > 1 && (
              <div className="flex justify-center">
                <Button type="button" variant="ghost" size="sm" onClick={cargarAnteriores} loading={cargandoAnteriores}>
                  Cargar mensajes anteriores
                </Button>
              </div>
            )}
            {mensajes.length === 0 ? (
              <p className="text-ink-2 text-sm text-center py-8">Todavía no hay mensajes en este hilo.</p>
            ) : (
              mensajes.map((mensaje) => <MensajeBurbuja key={mensaje.publicId} mensaje={mensaje} />)
            )}
          </div>

          <RespuestaConversacion
            conversacionPublicId={conversacion.publicId}
            canal={conversacion.canal}
            dentroDeVentana={dentroDeVentana(mensajes)}
            onMensajeEnviado={alEnviarMensaje}
          />
        </div>
      )}
    </AppShell>
  );
};
