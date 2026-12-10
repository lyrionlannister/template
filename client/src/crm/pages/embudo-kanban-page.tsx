import { useCallback, useEffect, useState, type FC } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ArrowLeft, Columns3 } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { EmptyState } from "../../ui/components/empty-state";
import { Spinner } from "../../ui/components/spinner";
import { cn } from "../../shared/utils/cn";
import { OportunidadCard } from "../components/oportunidad-card";
import { useCrm } from "../hooks/use-crm";
import type { Embudo, Oportunidad, TotalEtapa } from "../types/crm";
import { formatMoneda } from "../utils/crm-utils";

const POR_PAGINA_OPORTUNIDADES = 100;

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

export const EmbudoKanbanPage: FC = () => {
  const { embudoPublicId } = useParams<{ embudoPublicId: string }>();
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const { listarEmbudos, listarOportunidades, moverOportunidadEtapa } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [embudo, setEmbudo] = useState<Embudo | null>(null);
  const [embudos, setEmbudos] = useState<Embudo[]>([]);
  const [oportunidades, setOportunidades] = useState<Oportunidad[]>([]);
  const [totales, setTotales] = useState<TotalEtapa[]>([]);
  const [totalOportunidades, setTotalOportunidades] = useState(0);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [accionError, setAccionError] = useState<string | null>(null);
  const [moviendo, setMoviendo] = useState(false);
  const [columnaDestino, setColumnaDestino] = useState<string | null>(null);

  const cargar = useCallback(async () => {
    if (!embudoPublicId) return;
    setCargando(true);
    setError(null);
    try {
      const embudos = await listarEmbudos();
      setEmbudos(embudos);
      const actual = embudos.find((item) => item.publicId === embudoPublicId) ?? null;
      setEmbudo(actual);
      if (!actual) return;
      const resultado = await listarOportunidades(
        embudoPublicId,
        1,
        POR_PAGINA_OPORTUNIDADES,
      );
      setOportunidades(resultado.oportunidades);
      setTotales(resultado.totalesPorEtapa);
      setTotalOportunidades(resultado.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cargar el embudo.");
    } finally {
      setCargando(false);
    }
  }, [embudoPublicId, listarEmbudos, listarOportunidades]);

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

  const mover = useCallback(
    async (oportunidad: Oportunidad, etapaPublicId: string) => {
      if (oportunidad.etapaPublicId === etapaPublicId || moviendo) return;
      setMoviendo(true);
      setAccionError(null);
      try {
        await moverOportunidadEtapa(oportunidad.publicId, etapaPublicId);
        // Recarga para que los totales por etapa vengan del servidor.
        if (!embudoPublicId) return;
        const resultado = await listarOportunidades(
          embudoPublicId,
          1,
          POR_PAGINA_OPORTUNIDADES,
        );
        setOportunidades(resultado.oportunidades);
        setTotales(resultado.totalesPorEtapa);
        setTotalOportunidades(resultado.total);
      } catch (err) {
        setAccionError(err instanceof ApiError ? err.message : "No se pudo mover la oportunidad.");
      } finally {
        setMoviendo(false);
        setColumnaDestino(null);
      }
    },
    [moviendo, moverOportunidadEtapa, embudoPublicId, listarOportunidades],
  );

  const totalesPorEtapa = new Map(totales.map((total) => [total.etapaPublicId, total]));
  // La moneda es la del tenant: todas las oportunidades del tablero la
  // comparten; si el tablero está vacío se asume COP.
  const monedaTablero = oportunidades[0]?.moneda ?? "COP";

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
      <Link to="/crm/embudos" className="inline-flex items-center gap-1.5 text-sm text-ink-2 hover:text-ink mb-4">
        <ArrowLeft className="size-4" aria-hidden />
        Volver a los embudos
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
      ) : !embudo ? (
        <EmptyState icon={Columns3} title="Embudo no encontrado" description="Puede que no exista o no sea de tu organización." />
      ) : (
        <>
          <div className="mb-5">
            <h1 className="text-[22px] mb-1">{embudo.nombre}</h1>
            <p className="text-ink-2 text-sm">
              {totalOportunidades} {totalOportunidades === 1 ? "oportunidad" : "oportunidades"}
              {totalOportunidades > POR_PAGINA_OPORTUNIDADES &&
                ` · mostrando las ${POR_PAGINA_OPORTUNIDADES} más recientes`}
            </p>
          </div>

          {accionError && (
            <div className="mb-4.5">
              <Alert variant="err" title="Algo salió mal" onClose={() => setAccionError(null)}>
                {accionError}
              </Alert>
            </div>
          )}

          {/* Móvil/tablet: columnas en scroll horizontal (se desliza entre
              etapas). Laptop/desktop: todas las columnas en una rejilla. */}
          <div
            className="flex gap-3 overflow-x-auto pb-2 lg:grid lg:overflow-x-visible"
            style={{ gridTemplateColumns: `repeat(${embudo.etapas.length}, minmax(0, 1fr))` }}
          >
            {embudo.etapas.map((etapa) => {
              const total = totalesPorEtapa.get(etapa.publicId);
              const deLaEtapa = oportunidades.filter(
                (oportunidad) => oportunidad.etapaPublicId === etapa.publicId,
              );
              const esDestino = columnaDestino === etapa.publicId;
              return (
                <section
                  key={etapa.publicId}
                  onDragOver={(event) => {
                    event.preventDefault();
                    event.dataTransfer.dropEffect = "move";
                    setColumnaDestino(etapa.publicId);
                  }}
                  onDragLeave={() => setColumnaDestino((actual) => (actual === etapa.publicId ? null : actual))}
                  onDrop={(event) => {
                    event.preventDefault();
                    const oportunidadPublicId = event.dataTransfer.getData("text/plain");
                    const oportunidad = oportunidades.find((item) => item.publicId === oportunidadPublicId);
                    setColumnaDestino(null);
                    if (oportunidad) void mover(oportunidad, etapa.publicId);
                  }}
                  className={cn(
                    "w-[280px] min-w-[280px] shrink-0 lg:w-auto lg:min-w-0 rounded-xl border p-3 flex flex-col gap-2.5 self-start",
                    esDestino ? "border-brand bg-brand-soft/40" : "border-border bg-surface-2/60",
                  )}
                >
                  <header className="flex items-start justify-between gap-2">
                    <h2 className="font-semibold text-sm min-w-0 break-words">
                      {etapa.nombre}
                      {etapa.esGanada && " · Ganada"}
                      {etapa.esPerdida && " · Perdida"}
                    </h2>
                    <span className="text-ink-3 text-xs flex-none">
                      {total?.cantidad ?? 0} · {formatMoneda(total?.sumaValores ?? "0", monedaTablero)}
                    </span>
                  </header>
                  {deLaEtapa.length === 0 ? (
                    <p className="text-ink-3 text-xs py-4 text-center">Sin oportunidades aquí.</p>
                  ) : (
                    deLaEtapa.map((oportunidad) => (
                      <OportunidadCard
                        key={oportunidad.publicId}
                        oportunidad={oportunidad}
                        etapas={embudo.etapas}
                        embudos={embudos}
                        onMover={(item, etapaDestino) => void mover(item, etapaDestino)}
                      />
                    ))
                  )}
                </section>
              );
            })}
          </div>
        </>
      )}
    </AppShell>
  );
};
