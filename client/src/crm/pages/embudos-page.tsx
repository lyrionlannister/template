import { useCallback, useEffect, useState, type FC } from "react";
import { useNavigate } from "react-router";
import { Columns3, Plus, Settings2 } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { Button } from "../../ui/components/button";
import { EmptyState } from "../../ui/components/empty-state";
import { Field } from "../../ui/components/field";
import { Input } from "../../ui/components/input";
import { Modal } from "../../ui/components/modal";
import { Pill } from "../../ui/components/pill";
import { Spinner } from "../../ui/components/spinner";
import { GestionarEtapasModal } from "../components/gestionar-etapas-modal";
import { useCrm } from "../hooks/use-crm";
import type { Embudo } from "../types/crm";

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

export const EmbudosPage: FC = () => {
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const { listarEmbudos, crearEmbudo } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [embudos, setEmbudos] = useState<Embudo[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalNuevoAbierto, setModalNuevoAbierto] = useState(false);
  const [nombreNuevo, setNombreNuevo] = useState("");
  const [creando, setCreando] = useState(false);
  const [errorCrear, setErrorCrear] = useState<string | null>(null);
  const [embudoGestionar, setEmbudoGestionar] = useState<Embudo | null>(null);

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

  const crear = async () => {
    const nombre = nombreNuevo.trim();
    if (!nombre) return;
    setCreando(true);
    setErrorCrear(null);
    try {
      const creado = await crearEmbudo({ nombre });
      setEmbudos((actuales) => [...actuales, creado]);
      setNombreNuevo("");
      setModalNuevoAbierto(false);
      navigate(`/crm/embudos/${creado.publicId}`);
    } catch (err) {
      setErrorCrear(err instanceof ApiError ? err.message : "No se pudo crear el embudo.");
    } finally {
      setCreando(false);
    }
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
      <div className="flex items-end justify-between gap-3 flex-wrap mb-5">
        <div>
          <h1 className="text-[22px] mb-1">Embudos de ventas</h1>
          <p className="text-ink-2 text-sm">Tus oportunidades, por etapa, en un tablero Kanban.</p>
        </div>
        <Button
          type="button"
          onClick={() => {
            setNombreNuevo("");
            setErrorCrear(null);
            setModalNuevoAbierto(true);
          }}
        >
          <Plus className="size-4" aria-hidden />
          Nuevo embudo
        </Button>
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
            <div
              key={embudo.publicId}
              className="bg-surface border border-border rounded-xl p-4.25 flex flex-col hover:border-border-strong transition-colors duration-fast ease-out"
            >
              <button
                type="button"
                onClick={() => navigate(`/crm/embudos/${embudo.publicId}`)}
                className="text-left flex-1 min-w-0"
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
              <div className="flex justify-end mt-3 pt-3 border-t border-border/70">
                <Button type="button" variant="secondary" size="sm" onClick={() => setEmbudoGestionar(embudo)}>
                  <Settings2 className="size-4" aria-hidden />
                  Gestionar etapas
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={modalNuevoAbierto}
        onClose={() => setModalNuevoAbierto(false)}
        title="Nuevo embudo"
        icon={Plus}
        description="Se crea con las 6 etapas por defecto; luego puedes renombrarlas, crear más o reordenarlas."
        footer={
          <>
            <Button type="button" variant="secondary" onClick={() => setModalNuevoAbierto(false)}>
              Cancelar
            </Button>
            <Button type="button" onClick={() => void crear()} loading={creando} disabled={!nombreNuevo.trim()}>
              Crear embudo
            </Button>
          </>
        }
      >
        {errorCrear && (
          <div className="mb-4.5">
            <Alert variant="err" title="Algo salió mal" onClose={() => setErrorCrear(null)}>
              {errorCrear}
            </Alert>
          </div>
        )}
        <Field label="Nombre del embudo" htmlFor="nuevo-embudo-nombre">
          <Input
            id="nuevo-embudo-nombre"
            value={nombreNuevo}
            onChange={(event) => setNombreNuevo(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void crear();
            }}
            placeholder="Ej. Ventas"
            autoFocus
          />
        </Field>
      </Modal>

      <GestionarEtapasModal
        open={embudoGestionar !== null}
        embudo={embudoGestionar}
        onClose={() => setEmbudoGestionar(null)}
        onActualizado={() => void cargar()}
      />
    </AppShell>
  );
};
