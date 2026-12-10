import { useState, type FC } from "react";
import { Check, Columns3 } from "lucide-react";
import { formatFecha } from "../../shared/utils/format-fecha";
import { Button } from "../../ui/components/button";
import { Dropdown } from "../../ui/components/dropdown";
import type { DropdownItemData } from "../../ui/props/dropdown-props";
import { EmptyState } from "../../ui/components/empty-state";
import { Spinner } from "../../ui/components/spinner";
import { Table } from "../../ui/components/table";
import { TableCell } from "../../ui/components/table-cell";
import { TableHeadCell } from "../../ui/components/table-head-cell";
import type { Embudo, Oportunidad } from "../types/crm";
import { etiquetaAsignado, formatMoneda, nombreContacto, nombreNegocio } from "../utils/crm-utils";

type ColumnaClave = "negocio" | "valor" | "etapa" | "pipeline" | "asignado" | "cierre" | "creado";

const COLUMNAS: { clave: ColumnaClave; label: string }[] = [
  { clave: "negocio", label: "Negocio" },
  { clave: "valor", label: "Valor" },
  { clave: "etapa", label: "Etapa" },
  { clave: "pipeline", label: "Pipeline" },
  { clave: "asignado", label: "Asignado" },
  { clave: "cierre", label: "Cierre esperado" },
  { clave: "creado", label: "Creado" },
];

interface OportunidadesListaProps {
  oportunidades: Oportunidad[];
  embudo: Embudo;
  cargando: boolean;
  pagina: number;
  totalPaginas: number;
  total: number;
  usuarioPublicId: string | null;
  onPagina: (pagina: number) => void;
  onAbrir: (oportunidad: Oportunidad) => void;
}

export const OportunidadesLista: FC<OportunidadesListaProps> = ({
  oportunidades,
  embudo,
  cargando,
  pagina,
  totalPaginas,
  total,
  usuarioPublicId,
  onPagina,
  onAbrir,
}) => {
  const [columnasVisibles, setColumnasVisibles] = useState<Set<ColumnaClave>>(
    () => new Set(COLUMNAS.map((columna) => columna.clave)),
  );

  const alternarColumna = (clave: ColumnaClave) => {
    setColumnasVisibles((actuales) => {
      const siguientes = new Set(actuales);
      if (siguientes.has(clave)) siguientes.delete(clave);
      else siguientes.add(clave);
      return siguientes;
    });
  };

  const itemsPersonalizar: DropdownItemData[] = [
    { kind: "header", label: "Columnas visibles" },
    ...COLUMNAS.map((columna) => ({
      label: columna.label,
      icon: columnasVisibles.has(columna.clave) ? Check : undefined,
      onClick: () => alternarColumna(columna.clave),
    })),
  ];

  const etapaDe = (oportunidad: Oportunidad) =>
    embudo.etapas.find((etapa) => etapa.publicId === oportunidad.etapaPublicId);

  return (
    <div className="bg-surface border border-border rounded-xl overflow-hidden">
      <div className="flex items-center justify-end px-4 py-3 border-b border-border">
        <Dropdown
          trigger={
            <span className="inline-flex items-center gap-2 text-sm font-semibold text-ink-2 hover:text-ink px-2.5 py-2 rounded-lg hover:bg-surface-2 transition-colors duration-fast ease-out">
              <Columns3 className="size-4" aria-hidden />
              Personalizar
            </span>
          }
          items={itemsPersonalizar}
        />
      </div>

      {cargando ? (
        <div className="grid place-items-center py-16">
          <Spinner />
        </div>
      ) : oportunidades.length === 0 ? (
        <div className="p-4">
          <EmptyState
            icon={Columns3}
            title="Sin oportunidades"
            description="Ninguna oportunidad coincide con los filtros actuales."
          />
        </div>
      ) : (
        <Table>
          <thead>
            <tr>
              <TableHeadCell>Oportunidad</TableHeadCell>
              {columnasVisibles.has("negocio") && <TableHeadCell>Negocio</TableHeadCell>}
              {columnasVisibles.has("valor") && <TableHeadCell>Valor</TableHeadCell>}
              {columnasVisibles.has("etapa") && <TableHeadCell>Etapa</TableHeadCell>}
              {columnasVisibles.has("pipeline") && <TableHeadCell>Pipeline</TableHeadCell>}
              {columnasVisibles.has("asignado") && <TableHeadCell>Asignado</TableHeadCell>}
              {columnasVisibles.has("cierre") && <TableHeadCell>Cierre esperado</TableHeadCell>}
              {columnasVisibles.has("creado") && <TableHeadCell>Creado</TableHeadCell>}
            </tr>
          </thead>
          <tbody>
            {oportunidades.map((oportunidad) => {
              const etapa = etapaDe(oportunidad);
              return (
                <tr
                  key={oportunidad.publicId}
                  onClick={() => onAbrir(oportunidad)}
                  className="cursor-pointer hover:bg-surface-2/60 transition-colors duration-fast ease-out"
                >
                  <TableCell>
                    <p className="font-semibold">{oportunidad.nombre}</p>
                    <p className="text-ink-2 text-xs mt-0.5">
                      {nombreContacto(oportunidad.contacto)}
                      {oportunidad.contacto?.telefono ? ` · ${oportunidad.contacto.telefono}` : ""}
                    </p>
                  </TableCell>
                  {columnasVisibles.has("negocio") && (
                    <TableCell>{nombreNegocio(oportunidad.contacto) ?? "—"}</TableCell>
                  )}
                  {columnasVisibles.has("valor") && (
                    <TableCell className="font-medium whitespace-nowrap">
                      {formatMoneda(oportunidad.valor, oportunidad.moneda)}
                    </TableCell>
                  )}
                  {columnasVisibles.has("etapa") && (
                    <TableCell>
                      <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
                        {etapa?.color && (
                          <i
                            className="w-2 h-2 rounded-full flex-none"
                            style={{ backgroundColor: etapa.color }}
                            aria-hidden
                          />
                        )}
                        {etapa?.nombre ?? oportunidad.etapaNombre}
                      </span>
                    </TableCell>
                  )}
                  {columnasVisibles.has("pipeline") && <TableCell>{embudo.nombre}</TableCell>}
                  {columnasVisibles.has("asignado") && (
                    <TableCell>{etiquetaAsignado(oportunidad.asignadoUsuarioPublicId, usuarioPublicId)}</TableCell>
                  )}
                  {columnasVisibles.has("cierre") && (
                    <TableCell className="whitespace-nowrap">
                      {oportunidad.fechaCierreEsperada ? formatFecha(oportunidad.fechaCierreEsperada) : "—"}
                    </TableCell>
                  )}
                  {columnasVisibles.has("creado") && (
                    <TableCell className="whitespace-nowrap">
                      {formatFecha(oportunidad.creadoEn.slice(0, 10))}
                    </TableCell>
                  )}
                </tr>
              );
            })}
          </tbody>
        </Table>
      )}

      <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-border flex-wrap">
        <p className="text-ink-2 text-[13px]">
          {total} {total === 1 ? "oportunidad" : "oportunidades"}
        </p>
        <div className="flex items-center gap-2">
          <Button type="button" variant="secondary" size="sm" disabled={pagina <= 1} onClick={() => onPagina(pagina - 1)}>
            Anterior
          </Button>
          <span className="text-ink-2 text-[13px] whitespace-nowrap">
            Página {pagina} de {Math.max(totalPaginas, 1)}
          </span>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={pagina >= totalPaginas}
            onClick={() => onPagina(pagina + 1)}
          >
            Siguiente
          </Button>
        </div>
      </div>
    </div>
  );
};
