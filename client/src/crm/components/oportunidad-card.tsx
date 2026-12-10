import type { FC } from "react";
import { CalendarDays, MoreVertical } from "lucide-react";
import { Dropdown } from "../../ui/components/dropdown";
import type { DropdownItemData } from "../../ui/props/dropdown-props";
import { Pill } from "../../ui/components/pill";
import { formatFecha } from "../../shared/utils/format-fecha";
import type { Embudo, EtapaEmbudo, Oportunidad } from "../types/crm";
import { formatMoneda } from "../utils/crm-utils";

interface OportunidadCardProps {
  oportunidad: Oportunidad;
  etapas: EtapaEmbudo[];
  embudos: Embudo[];
  onMover: (oportunidad: Oportunidad, etapaPublicId: string) => void;
}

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

export const OportunidadCard: FC<OportunidadCardProps> = ({
  oportunidad,
  etapas,
  embudos,
  onMover,
}) => {
  const otrasEtapas = etapas.filter((etapa) => etapa.publicId !== oportunidad.etapaPublicId);
  // Mover a otro embudo: los demás embudos del tenant con sus etapas.
  // El arrastre del Kanban se queda dentro del mismo embudo; el cambio
  // de embudo es solo por este menú.
  const otrosEmbudos = embudos.filter((embudo) => embudo.publicId !== oportunidad.embudoPublicId);
  const itemsMenu: DropdownItemData[] = [
    { kind: "header", label: "Mover a" },
    ...otrasEtapas.map((etapa) => ({
      label: etapa.nombre,
      onClick: () => onMover(oportunidad, etapa.publicId),
    })),
    ...(otrosEmbudos.length > 0
      ? [
          { kind: "separator" as const },
          { kind: "header" as const, label: "Mover a otro embudo" },
          ...otrosEmbudos.flatMap((embudo) => [
            { kind: "header" as const, label: embudo.nombre },
            ...embudo.etapas.map((etapa) => ({
              label: etapa.nombre,
              onClick: () => onMover(oportunidad, etapa.publicId),
            })),
          ]),
        ]
      : []),
  ];
  return (
    <article
      draggable
      onDragStart={(event) => {
        event.dataTransfer.setData("text/plain", oportunidad.publicId);
        event.dataTransfer.effectAllowed = "move";
      }}
      className="bg-surface border border-border rounded-xl p-3 cursor-grab active:cursor-grabbing hover:border-border-strong transition-colors duration-fast ease-out"
    >
      <div className="flex items-start justify-between gap-2">
        <h4 className="font-semibold text-sm min-w-0 break-words">{oportunidad.nombre}</h4>
        <Dropdown
          trigger={
            <span
              className="w-8 h-8 -mr-1 -mt-0.5 grid place-items-center rounded-lg text-ink-3 hover:bg-surface-2 hover:text-ink flex-none"
              aria-label={`Mover ${oportunidad.nombre}`}
            >
              <MoreVertical className="size-4" aria-hidden />
            </span>
          }
          items={itemsMenu}
        />
      </div>
      <p className="text-[13px] font-semibold mt-1">{formatMoneda(oportunidad.valor, oportunidad.moneda)}</p>
      <p className="text-ink-2 text-xs mt-1 truncate">{oportunidad.contacto?.telefono ?? "Sin contacto"}</p>
      <div className="flex items-center gap-2 mt-2.5 flex-wrap">
        <Pill variant={ESTADO_PILL[oportunidad.estado]}>{ESTADO_LABEL[oportunidad.estado]}</Pill>
        <span className="text-ink-3 text-xs">{oportunidad.probabilidad}% prob.</span>
      </div>
      {oportunidad.fechaCierreEsperada && (
        <p className="flex items-center gap-1.5 text-ink-2 text-xs mt-2">
          <CalendarDays className="size-3.5 flex-none" aria-hidden />
          Cierre: {formatFecha(oportunidad.fechaCierreEsperada)}
        </p>
      )}
      {oportunidad.proximoPaso && (
        <p className="text-ink-2 text-xs mt-1.5 line-clamp-2">Siguiente: {oportunidad.proximoPaso}</p>
      )}
    </article>
  );
};
