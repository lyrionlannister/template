import { useCallback, useEffect, useState, type FC } from "react";
import { Link, useNavigate } from "react-router";
import { History, Inbox } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { Button } from "../../ui/components/button";
import { EmptyState } from "../../ui/components/empty-state";
import { Pill } from "../../ui/components/pill";
import { SegmentedControl } from "../../ui/components/segmented-control";
import { Select } from "../../ui/components/select";
import { Spinner } from "../../ui/components/spinner";
import { useCrm } from "../hooks/use-crm";
import type { Conversacion, EstadoConversacion } from "../types/crm";
import { formatFechaHora } from "../utils/crm-utils";

const POR_PAGINA = 20;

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

export const BandejaPage: FC = () => {
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const { listarConversaciones } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [conversaciones, setConversaciones] = useState<Conversacion[]>([]);
  const [total, setTotal] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [estado, setEstado] = useState<EstadoConversacion | "todas">("abierta");
  const [asignado, setAsignado] = useState<"todos" | "con" | "sin">("todos");
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const cargar = useCallback(() => {
    setCargando(true);
    setError(null);
    const asignadoFiltro = asignado === "todos" ? null : asignado === "con";
    return listarConversaciones(pagina, POR_PAGINA, estado === "todas" ? null : estado, asignadoFiltro)
      .then((resultado) => {
        setConversaciones(resultado.conversaciones);
        setTotal(resultado.total);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "No se pudo cargar la bandeja."))
      .finally(() => setCargando(false));
  }, [listarConversaciones, pagina, estado, asignado]);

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

  const salir = async () => {
    await cerrarSesion();
    navigate("/login");
  };

  const totalPaginas = Math.max(1, Math.ceil(total / POR_PAGINA));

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
      <div className="mb-5">
        <h1 className="text-[22px] mb-1">Bandeja de entrada</h1>
        <p className="text-ink-2 text-sm">Los hilos de tus contactos, por canal, con sus no leídos.</p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3 sm:items-center mb-4">
        <SegmentedControl
          value={estado}
          onChange={(valor) => {
            setEstado(valor as EstadoConversacion | "todas");
            setPagina(1);
          }}
          options={[
            { value: "abierta", label: "Abiertas" },
            { value: "cerrada", label: "Cerradas" },
            { value: "todas", label: "Todas" },
          ]}
        />
        <div className="sm:w-56">
          <Select
            aria-label="Asignación"
            value={asignado}
            onChange={(event) => {
              setAsignado(event.target.value as "todos" | "con" | "sin");
              setPagina(1);
            }}
            options={[
              { value: "todos", label: "Todas las asignaciones" },
              { value: "con", label: "Con asignado" },
              { value: "sin", label: "Sin asignar" },
            ]}
          />
        </div>
      </div>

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
      ) : conversaciones.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title="Todavía no hay conversaciones"
          description="Cuando un contacto escriba, su hilo aparece aquí."
        />
      ) : (
        <>
          <div className="flex flex-col gap-2">
            {conversaciones.map((conversacion) => (
              <div
                key={conversacion.publicId}
                role="button"
                tabIndex={0}
                onClick={() => navigate(`/crm/bandeja/${conversacion.publicId}`)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    navigate(`/crm/bandeja/${conversacion.publicId}`);
                  }
                }}
                className="bg-surface border border-border rounded-xl p-4 text-left hover:border-border-strong transition-colors duration-fast ease-out cursor-pointer"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold text-[15px] truncate">
                      {conversacion.contacto?.telefono ?? "Sin contacto"}
                    </p>
                    <p className="text-ink-2 text-xs mt-0.5">
                      {conversacion.ultimoMensajeEn
                        ? `Último mensaje: ${formatFechaHora(conversacion.ultimoMensajeEn)}`
                        : "Sin mensajes todavía"}
                    </p>
                  </div>
                  {conversacion.noLeidos > 0 && (
                    <span className="flex-none min-w-6 h-6 px-1.5 rounded-full bg-brand text-white text-xs font-bold grid place-items-center">
                      {conversacion.noLeidos}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 mt-2.5 flex-wrap">
                  <Pill variant={CANAL_PILL[conversacion.canal]}>{CANAL_LABEL[conversacion.canal]}</Pill>
                  <Pill variant={conversacion.estado === "abierta" ? "ok" : "neutral"}>
                    {conversacion.estado === "abierta" ? "Abierta" : "Cerrada"}
                  </Pill>
                  <span className="text-ink-3 text-xs">
                    {conversacion.asignadoUsuarioPublicId ? "Asignada" : "Sin asignar"}
                  </span>
                  {conversacion.contacto && (
                    <Link
                      to={`/crm/contactos/${conversacion.contacto.publicId}`}
                      onClick={(event) => event.stopPropagation()}
                      className="inline-flex items-center gap-1 text-xs text-brand font-medium hover:underline ml-auto"
                    >
                      <History className="size-3.5" aria-hidden />
                      Historial del contacto
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between gap-3 mt-4">
            <p className="text-ink-2 text-xs">
              Página {pagina} de {totalPaginas} · {total} conversaciones
            </p>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={pagina <= 1}
                onClick={() => setPagina((valor) => Math.max(1, valor - 1))}
              >
                Anterior
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={pagina >= totalPaginas}
                onClick={() => setPagina((valor) => Math.min(totalPaginas, valor + 1))}
              >
                Siguiente
              </Button>
            </div>
          </div>
        </>
      )}
    </AppShell>
  );
};
