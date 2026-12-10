import { useCallback, useEffect, useState, type FC } from "react";
import { useNavigate } from "react-router";
import { Columns3 } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { EmptyState } from "../../ui/components/empty-state";
import { Pill } from "../../ui/components/pill";
import { Spinner } from "../../ui/components/spinner";
import { useCrm } from "../hooks/use-crm";
import type { Embudo } from "../types/crm";

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

export const EmbudosPage: FC = () => {
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const { listarEmbudos } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [embudos, setEmbudos] = useState<Embudo[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([obtenerSesionActual(), obtenerMiPlan()])
      .then(([sesion, miPlan]) => {
        setUsuario(sesion);
        setPlan(miPlan);
      })
      .catch(() => setUsuario(null));
  }, [obtenerSesionActual, obtenerMiPlan]);

  const cargar = useCallback(
    () =>
      listarEmbudos()
        .then(setEmbudos)
        .catch((err) => setError(err instanceof ApiError ? err.message : "No se pudieron cargar los embudos."))
        .finally(() => setCargando(false)),
    [listarEmbudos],
  );

  useEffect(() => {
    cargar();
  }, [cargar]);

  const salir = async () => {
    await cerrarSesion();
    navigate("/login");
  };

  return (
    <AppShell
      activeHref="/crm/embudos"
      pageTitle="Embudos"
      logoLabel="Pulso"
      tenantNombre={usuario?.tenantNombre ?? ""}
      planNombre={plan?.nombre ?? ""}
      userName={usuario?.email ?? ""}
      userInitials={usuario ? inicialesDe(usuario.email) : "--"}
      userRolLabel={usuario ? ROL_LABEL[usuario.rol] : ""}
      onCerrarSesion={salir}
    >
      <div className="mb-5">
        <h1 className="text-[22px] mb-1">Embudos de ventas</h1>
        <p className="text-ink-2 text-sm">Tus oportunidades, por etapa, en un tablero Kanban.</p>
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
      ) : embudos.length === 0 ? (
        <EmptyState
          icon={Columns3}
          title="Todavía no hay embudos"
          description="Cuando crees tu primer embudo con sus etapas, aparece aquí."
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {embudos.map((embudo) => (
            <button
              key={embudo.publicId}
              type="button"
              onClick={() => navigate(`/crm/embudos/${embudo.publicId}`)}
              className="bg-surface border border-border rounded-xl p-4.25 text-left hover:border-border-strong transition-colors duration-fast ease-out"
            >
              <div className="flex items-start justify-between gap-2.5 mb-2.5">
                <h3 className="font-semibold text-[15px] min-w-0 break-words">{embudo.nombre}</h3>
                {embudo.esPredeterminado && <Pill variant="brand">Predeterminado</Pill>}
              </div>
              <div className="flex gap-1.5 flex-wrap">
                {embudo.etapas.map((etapa) => (
                  <Pill key={etapa.publicId} variant="neutral">
                    {etapa.nombre}
                  </Pill>
                ))}
              </div>
              <p className="text-ink-2 text-xs mt-3">
                {embudo.etapas.length} {embudo.etapas.length === 1 ? "etapa" : "etapas"}
              </p>
            </button>
          ))}
        </div>
      )}
    </AppShell>
  );
};
