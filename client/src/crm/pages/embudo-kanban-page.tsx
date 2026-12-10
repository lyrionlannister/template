import { useCallback, useEffect, useMemo, useRef, useState, type FC } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ArrowLeft, ChevronLeft, ChevronRight, Columns3, Plus, Search } from "lucide-react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { Plan } from "../../auth/types/plan";
import type { Usuario } from "../../auth/types/usuario";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { AppShell } from "../../ui/components/app-shell";
import { Button } from "../../ui/components/button";
import { EmptyState } from "../../ui/components/empty-state";
import { Input } from "../../ui/components/input";
import { Pill } from "../../ui/components/pill";
import { Select } from "../../ui/components/select";
import { Spinner } from "../../ui/components/spinner";
import { Tabs } from "../../ui/components/tabs";
import { cn } from "../../shared/utils/cn";
import { OportunidadCard } from "../components/oportunidad-card";
import { OportunidadDrawer } from "../components/oportunidad-drawer";
import { OportunidadFormModal } from "../components/oportunidad-form-modal";
import { OportunidadesLista } from "../components/oportunidades-lista";
import { useCrm } from "../hooks/use-crm";
import type {
  Embudo,
  FiltrosOportunidades,
  FiltroAsignado,
  Oportunidad,
  OrdenOportunidad,
  TotalEtapa,
} from "../types/crm";
import { formatMoneda } from "../utils/crm-utils";

const POR_PAGINA_KANBAN = 100;
const POR_PAGINA_LISTA = 20;

const ORDEN_OPCIONES: { value: OrdenOportunidad; label: string }[] = [
  { value: "actualizado_desc", label: "Más recientes" },
  { value: "creado_desc", label: "Creadas recientemente" },
  { value: "valor_desc", label: "Valor mayor" },
  { value: "valor_asc", label: "Valor menor" },
  { value: "nombre_asc", label: "Nombre A-Z" },
  { value: "nombre_desc", label: "Nombre Z-A" },
  { value: "cierre_asc", label: "Cierre más próximo" },
  { value: "cierre_desc", label: "Cierre más lejano" },
];

const ASIGNADO_OPCIONES: { value: FiltroAsignado; label: string }[] = [
  { value: "todos", label: "Todos" },
  { value: "sin_asignar", label: "Sin asignar" },
  { value: "con_asignado", label: "Con asignado" },
  { value: "mios", label: "Mis oportunidades" },
];

const inicialesDe = (email: string): string => email.slice(0, 2).toUpperCase();
const ROL_LABEL: Record<Usuario["rol"], string> = { administrador: "Administrador", miembro: "Miembro" };

// Ajuste optimista de los totales al mover una tarjeta, solo para
// presentación; el servidor es la autoridad y se recarga tras el drop.
const ajustarTotales = (
  totales: TotalEtapa[],
  desdeEtapaPublicId: string,
  haciaEtapaPublicId: string | null,
  valor: string,
): TotalEtapa[] =>
  totales.map((total) => {
    if (total.etapaPublicId === desdeEtapaPublicId) {
      return {
        ...total,
        cantidad: Math.max(0, total.cantidad - 1),
        sumaValores: String(Math.max(0, Number(total.sumaValores) - Number(valor))),
      };
    }
    if (haciaEtapaPublicId && total.etapaPublicId === haciaEtapaPublicId) {
      return {
        ...total,
        cantidad: total.cantidad + 1,
        sumaValores: String(Number(total.sumaValores) + Number(valor)),
      };
    }
    return total;
  });

export const EmbudoKanbanPage: FC = () => {
  const { embudoPublicId } = useParams<{ embudoPublicId: string }>();
  const navigate = useNavigate();
  const { obtenerSesionActual, obtenerMiPlan, cerrarSesion } = useAuth();
  const {
    listarEmbudos,
    listarOportunidades,
    moverOportunidadEtapa,
    obtenerConversacionDeContacto,
  } = useCrm();

  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [embudo, setEmbudo] = useState<Embudo | null>(null);
  const [embudos, setEmbudos] = useState<Embudo[]>([]);
  const [oportunidades, setOportunidades] = useState<Oportunidad[]>([]);
  const [totales, setTotales] = useState<TotalEtapa[]>([]);
  const [totalOportunidades, setTotalOportunidades] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [accionError, setAccionError] = useState<string | null>(null);

  const [vista, setVista] = useState<"kanban" | "lista">("kanban");
  const [busqueda, setBusqueda] = useState("");
  const [busquedaAplicada, setBusquedaAplicada] = useState("");
  const [filtroEtapa, setFiltroEtapa] = useState("");
  const [filtroAsignado, setFiltroAsignado] = useState<FiltroAsignado>("todos");
  const [orden, setOrden] = useState<OrdenOportunidad>("actualizado_desc");
  const [columnasColapsadas, setColumnasColapsadas] = useState<Set<string>>(new Set());
  const [arrastrandoPublicId, setArrastrandoPublicId] = useState<string | null>(null);
  const [columnaDestino, setColumnaDestino] = useState<string | null>(null);
  const [moviendo, setMoviendo] = useState(false);

  const [drawerOportunidad, setDrawerOportunidad] = useState<Oportunidad | null>(null);
  const [drawerEnNotas, setDrawerEnNotas] = useState(false);
  const [modalCrearAbierto, setModalCrearAbierto] = useState(false);
  // Embudo ya cargado en pantalla: sus recargas (filtros, página, vista)
  // son silenciosas y no muestran el spinner de página completa.
  const embudoCargadoRef = useRef<string | null>(null);

  useEffect(() => {
    Promise.all([obtenerSesionActual(), obtenerMiPlan()])
      .then(([sesion, miPlan]) => {
        setUsuario(sesion);
        setPlan(miPlan);
      })
      .catch(() => setUsuario(null));
  }, [obtenerSesionActual, obtenerMiPlan]);

  // Búsqueda con debounce: el texto se aplica 400 ms después de teclear.
  useEffect(() => {
    const timer = window.setTimeout(() => setBusquedaAplicada(busqueda.trim()), 400);
    return () => window.clearTimeout(timer);
  }, [busqueda]);

  // Al cambiar de embudo se resetean la página y el filtro de etapa
  // (las etapas son distintas en cada embudo).
  useEffect(() => {
    setPagina(1);
    setFiltroEtapa("");
  }, [embudoPublicId]);

  const filtrosApi: FiltrosOportunidades = useMemo(
    () => ({
      ...(busquedaAplicada ? { busqueda: busquedaAplicada } : {}),
      ...(filtroEtapa ? { etapaPublicId: filtroEtapa } : {}),
      ...(filtroAsignado === "sin_asignar"
        ? { asignado: false }
        : filtroAsignado === "con_asignado"
          ? { asignado: true }
          : {}),
      ...(filtroAsignado === "mios" && usuario ? { asignadoUsuarioPublicId: usuario.publicId } : {}),
      orden,
    }),
    [busquedaAplicada, filtroEtapa, filtroAsignado, usuario, orden],
  );

  const porPagina = vista === "kanban" ? POR_PAGINA_KANBAN : POR_PAGINA_LISTA;

  const cargar = useCallback(
    async (silencioso = false) => {
      if (!embudoPublicId) return;
      if (!silencioso) setCargando(true);
      setError(null);
      try {
        const embudos = await listarEmbudos();
        setEmbudos(embudos);
        const actual = embudos.find((item) => item.publicId === embudoPublicId) ?? null;
        setEmbudo(actual);
        embudoCargadoRef.current = actual ? actual.publicId : null;
        if (!actual) return;
        const resultado = await listarOportunidades(embudoPublicId, pagina, porPagina, filtrosApi);
        setOportunidades(resultado.oportunidades);
        setTotales(resultado.totalesPorEtapa);
        setTotalOportunidades(resultado.total);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "No se pudo cargar el embudo.");
      } finally {
        if (!silencioso) setCargando(false);
      }
    },
    [embudoPublicId, pagina, porPagina, filtrosApi, listarEmbudos, listarOportunidades],
  );

  useEffect(() => {
    // Primera carga o cambio de embudo: spinner de página completa.
    // Cambios de filtros, página o vista: recarga silenciosa.
    void cargar(embudoCargadoRef.current === embudoPublicId);
  }, [cargar, embudoPublicId]);

  const salir = async () => {
    await cerrarSesion();
    navigate("/login");
  };

  const mover = useCallback(
    async (oportunidad: Oportunidad, etapaPublicId: string) => {
      if (oportunidad.etapaPublicId === etapaPublicId || moviendo || !embudo) return;
      const aOtroEmbudo = !embudo.etapas.some((etapa) => etapa.publicId === etapaPublicId);
      // Actualización optimista: la tarjeta se mueve en el estado local
      // de inmediato; si el backend falla, se revierte.
      const prevOportunidades = oportunidades;
      const prevTotales = totales;
      const prevTotal = totalOportunidades;
      setOportunidades(
        aOtroEmbudo
          ? prevOportunidades.filter((item) => item.publicId !== oportunidad.publicId)
          : prevOportunidades.map((item) =>
              item.publicId === oportunidad.publicId ? { ...item, etapaPublicId } : item,
            ),
      );
      setTotales(ajustarTotales(prevTotales, oportunidad.etapaPublicId, aOtroEmbudo ? null : etapaPublicId, oportunidad.valor));
      if (aOtroEmbudo) setTotalOportunidades((total) => Math.max(0, total - 1));
      setMoviendo(true);
      setAccionError(null);
      try {
        await moverOportunidadEtapa(oportunidad.publicId, etapaPublicId);
        // Recarga para que los totales por etapa vengan del servidor.
        if (embudoPublicId) {
          const resultado = await listarOportunidades(embudoPublicId, pagina, porPagina, filtrosApi);
          setOportunidades(resultado.oportunidades);
          setTotales(resultado.totalesPorEtapa);
          setTotalOportunidades(resultado.total);
        }
      } catch (err) {
        setOportunidades(prevOportunidades);
        setTotales(prevTotales);
        setTotalOportunidades(prevTotal);
        setAccionError(err instanceof ApiError ? err.message : "No se pudo mover la oportunidad.");
      } finally {
        setMoviendo(false);
        setColumnaDestino(null);
        setArrastrandoPublicId(null);
      }
    },
    [moviendo, embudo, oportunidades, totales, totalOportunidades, moverOportunidadEtapa, embudoPublicId, pagina, porPagina, filtrosApi, listarOportunidades],
  );

  const irAConversacion = useCallback(
    async (oportunidad: Oportunidad) => {
      const contacto = oportunidad.contacto;
      if (!contacto) return;
      try {
        const conversacion = await obtenerConversacionDeContacto(contacto.publicId);
        navigate(`/crm/bandeja/${conversacion.publicId}`);
      } catch (err) {
        // 404: el contacto no tiene conversación; se va a la bandeja.
        if (err instanceof ApiError && err.status === 404) {
          navigate("/crm/bandeja");
          return;
        }
        setAccionError(err instanceof ApiError ? err.message : "No se pudo abrir la conversación.");
      }
    },
    [navigate, obtenerConversacionDeContacto],
  );

  const abrirDrawer = useCallback((oportunidad: Oportunidad, enNotas = false) => {
    setDrawerEnNotas(enNotas);
    setDrawerOportunidad(oportunidad);
  }, []);

  const alActualizarDrawer = useCallback(
    (actualizada: Oportunidad) => {
      setOportunidades((actuales) =>
        actuales.map((item) => (item.publicId === actualizada.publicId ? actualizada : item)),
      );
      setDrawerOportunidad(actualizada);
      // Los totales pueden haber cambiado (otra etapa): recarga silenciosa.
      void cargar(true);
    },
    [cargar],
  );

  const totalesPorEtapa = new Map(totales.map((total) => [total.etapaPublicId, total]));
  // La moneda es la del tenant: todas las oportunidades del tablero la
  // comparten; si el tablero está vacío se asume COP.
  const monedaTablero = oportunidades[0]?.moneda ?? "COP";
  const totalPaginas = Math.max(1, Math.ceil(totalOportunidades / POR_PAGINA_LISTA));

  const alternarColumna = (etapaPublicId: string) => {
    setColumnasColapsadas((actuales) => {
      const siguientes = new Set(actuales);
      if (siguientes.has(etapaPublicId)) siguientes.delete(etapaPublicId);
      else siguientes.add(etapaPublicId);
      return siguientes;
    });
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
          <div className="flex items-end justify-between gap-3 flex-wrap mb-4">
            <div className="flex items-center gap-3 flex-wrap min-w-0">
              <Select
                value={embudo.publicId}
                onChange={(event) => navigate(`/crm/embudos/${event.target.value}`)}
                options={embudos.map((item) => ({ value: item.publicId, label: item.nombre }))}
                aria-label="Embudo"
                className="w-64 max-w-full font-semibold"
              />
              <Pill variant="brand">
                {totalOportunidades} {totalOportunidades === 1 ? "oportunidad" : "oportunidades"}
              </Pill>
            </div>
            <Button type="button" onClick={() => setModalCrearAbierto(true)}>
              <Plus className="size-4" aria-hidden />
              Agregar oportunidad
            </Button>
          </div>

          <Tabs
            options={[
              { value: "kanban", label: "Kanban" },
              { value: "lista", label: "Lista" },
            ]}
            value={vista}
            onChange={(value) => {
              setVista(value as "kanban" | "lista");
              setPagina(1);
            }}
          />

          <div className="flex gap-2.5 items-center flex-wrap mt-4 mb-4">
            <div className="relative flex-1 min-w-52">
              <Search className="size-4 text-ink-3 absolute left-3.75 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden />
              <Input
                className="pl-10"
                value={busqueda}
                onChange={(event) => {
                  setBusqueda(event.target.value);
                  setPagina(1);
                }}
                placeholder="Buscar por nombre o teléfono…"
                aria-label="Buscar oportunidades"
              />
            </div>
            <Select
              value={filtroEtapa}
              onChange={(event) => {
                setFiltroEtapa(event.target.value);
                setPagina(1);
              }}
              options={[
                { value: "", label: "Todas las etapas" },
                ...embudo.etapas.map((etapa) => ({ value: etapa.publicId, label: etapa.nombre })),
              ]}
              aria-label="Filtrar por etapa"
              className="w-48 max-w-full"
            />
            <Select
              value={filtroAsignado}
              onChange={(event) => {
                setFiltroAsignado(event.target.value as FiltroAsignado);
                setPagina(1);
              }}
              options={ASIGNADO_OPCIONES}
              aria-label="Filtrar por asignado"
              className="w-48 max-w-full"
            />
            <Select
              value={orden}
              onChange={(event) => setOrden(event.target.value as OrdenOportunidad)}
              options={ORDEN_OPCIONES}
              aria-label="Ordenar"
              className="w-48 max-w-full"
            />
          </div>

          {accionError && (
            <div className="mb-4.5">
              <Alert variant="err" title="Algo salió mal" onClose={() => setAccionError(null)}>
                {accionError}
              </Alert>
            </div>
          )}

          {vista === "kanban" ? (
            /* Móvil/tablet: columnas en scroll horizontal (se desliza entre
               etapas). Laptop/desktop: todas las columnas en una rejilla;
               una columna colapsada ocupa 48px. */
            <div
              className="flex gap-3 overflow-x-auto pb-2 lg:grid lg:overflow-x-visible"
              style={{
                gridTemplateColumns: embudo.etapas
                  .map((etapa) => (columnasColapsadas.has(etapa.publicId) ? "48px" : "minmax(0, 1fr)"))
                  .join(" "),
              }}
            >
              {embudo.etapas.map((etapa) => {
                const total = totalesPorEtapa.get(etapa.publicId);
                const deLaEtapa = oportunidades.filter(
                  (oportunidad) => oportunidad.etapaPublicId === etapa.publicId,
                );
                const esDestino = columnaDestino === etapa.publicId;
                const colapsada = columnasColapsadas.has(etapa.publicId);
                if (colapsada) {
                  return (
                    <button
                      key={etapa.publicId}
                      type="button"
                      onClick={() => alternarColumna(etapa.publicId)}
                      className="w-12 min-w-12 shrink-0 lg:w-auto lg:min-w-0 rounded-xl border border-border bg-surface-2/60 p-2 flex flex-col items-center gap-2 self-stretch hover:border-border-strong transition-colors duration-fast ease-out"
                      aria-label={`Expandir ${etapa.nombre}`}
                      title={`Expandir ${etapa.nombre}`}
                    >
                      <ChevronRight className="size-4 text-ink-3 flex-none" aria-hidden />
                      <span
                        className="text-sm font-semibold break-words"
                        style={{ writingMode: "vertical-rl" }}
                      >
                        {etapa.nombre}
                      </span>
                      <span className="text-ink-3 text-xs flex-none">{total?.cantidad ?? 0}</span>
                    </button>
                  );
                }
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
                      "transition-colors duration-fast ease-out",
                      esDestino ? "border-brand bg-brand-soft/40" : "border-border bg-surface-2/60",
                    )}
                  >
                    <header className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h2 className="font-semibold text-sm break-words">
                          {etapa.nombre}
                          {etapa.esGanada && " · Ganada"}
                          {etapa.esPerdida && " · Perdida"}
                        </h2>
                        <p className="text-ink-3 text-xs mt-0.5">
                          {total?.cantidad ?? 0}{" "}
                          {(total?.cantidad ?? 0) === 1 ? "opportunity" : "opportunities"} ·{" "}
                          {formatMoneda(total?.sumaValores ?? "0", monedaTablero)}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => alternarColumna(etapa.publicId)}
                        className="w-7 h-7 grid place-items-center rounded-lg text-ink-3 hover:bg-surface-2 hover:text-ink flex-none"
                        aria-label={`Colapsar ${etapa.nombre}`}
                        title="Colapsar columna"
                      >
                        <ChevronLeft className="size-4" aria-hidden />
                      </button>
                    </header>
                    {deLaEtapa.length === 0 ? (
                      <p className="text-ink-3 text-xs py-4 text-center">Sin oportunidades aquí.</p>
                    ) : (
                      deLaEtapa.map((oportunidad) => (
                        <OportunidadCard
                          key={oportunidad.publicId}
                          oportunidad={oportunidad}
                          embudoNombre={embudo.nombre}
                          etapas={embudo.etapas}
                          embudos={embudos}
                          arrastrando={arrastrandoPublicId === oportunidad.publicId}
                          onArrastrarInicio={(item) => setArrastrandoPublicId(item.publicId)}
                          onArrastrarFin={() => setArrastrandoPublicId(null)}
                          onMover={(item, etapaDestino) => void mover(item, etapaDestino)}
                          onAbrir={(item) => abrirDrawer(item)}
                          onMensaje={(item) => void irAConversacion(item)}
                          onNota={(item) => abrirDrawer(item, true)}
                        />
                      ))
                    )}
                  </section>
                );
              })}
            </div>
          ) : (
            <OportunidadesLista
              oportunidades={oportunidades}
              embudo={embudo}
              cargando={false}
              pagina={pagina}
              totalPaginas={totalPaginas}
              total={totalOportunidades}
              usuarioPublicId={usuario?.publicId ?? null}
              onPagina={setPagina}
              onAbrir={(item) => abrirDrawer(item)}
            />
          )}

          {vista === "kanban" && totalOportunidades > POR_PAGINA_KANBAN && (
            <p className="text-ink-3 text-xs mt-2">
              Mostrando las {POR_PAGINA_KANBAN} más recientes de {totalOportunidades}.
            </p>
          )}
        </>
      )}

      <OportunidadDrawer
        oportunidad={drawerOportunidad}
        embudo={embudo}
        usuarioPublicId={usuario?.publicId ?? null}
        abrirEnNotas={drawerEnNotas}
        onClose={() => setDrawerOportunidad(null)}
        onActualizada={alActualizarDrawer}
      />

      <OportunidadFormModal
        open={modalCrearAbierto}
        embudos={embudos}
        embudoActualPublicId={embudoPublicId ?? null}
        onClose={() => setModalCrearAbierto(false)}
        onCreada={() => void cargar()}
      />
    </AppShell>
  );
};
