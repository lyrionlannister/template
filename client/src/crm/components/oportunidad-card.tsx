import type { FC } from "react";
import { MessageSquare, MoreVertical, Phone, StickyNote } from "lucide-react";
import { Avatar } from "../../ui/components/avatar";
import { Dropdown } from "../../ui/components/dropdown";
import type { DropdownItemData } from "../../ui/props/dropdown-props";
import { cn } from "../../shared/utils/cn";
import type { Embudo, EtapaEmbudo, Oportunidad } from "../types/crm";
import { formatMoneda, inicialesDeNombre, nombreContacto, nombreNegocio } from "../utils/crm-utils";

interface OportunidadCardProps {
  oportunidad: Oportunidad;
  embudoNombre: string;
  etapas: EtapaEmbudo[];
  embudos: Embudo[];
  arrastrando: boolean;
  onArrastrarInicio: (oportunidad: Oportunidad) => void;
  onArrastrarFin: () => void;
  onMover: (oportunidad: Oportunidad, etapaPublicId: string) => void;
  onAbrir: (oportunidad: Oportunidad) => void;
  onMensaje: (oportunidad: Oportunidad) => void;
  onNota: (oportunidad: Oportunidad) => void;
}

const CLASE_ICONO_ACCION =
  "w-8 h-8 grid place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-brand-ink transition-colors duration-fast ease-out";

export const OportunidadCard: FC<OportunidadCardProps> = ({
  oportunidad,
  embudoNombre,
  etapas,
  embudos,
  arrastrando,
  onArrastrarInicio,
  onArrastrarFin,
  onMover,
  onAbrir,
  onMensaje,
  onNota,
}) => {
  const contacto = oportunidad.contacto;
  const nombre = nombreContacto(contacto);
  const negocio = nombreNegocio(contacto);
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
        onArrastrarInicio(oportunidad);
      }}
      onDragEnd={onArrastrarFin}
      onClick={() => onAbrir(oportunidad)}
      className={cn(
        "bg-surface border border-border rounded-xl p-3.5 cursor-grab active:cursor-grabbing hover:border-border-strong",
        "transition-all duration-fast ease-out",
        arrastrando && "scale-[1.03] shadow-lg opacity-70 rotate-[0.5deg]",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <h4 className="font-semibold text-sm min-w-0 break-words leading-snug">{nombre}</h4>
        <div className="flex items-center gap-1 flex-none">
          <Avatar initials={inicialesDeNombre(nombre)} variant="brand" className="w-8 h-8 text-[11px]" />
          <span onClick={(event) => event.stopPropagation()}>
            <Dropdown
              trigger={
                <span
                  className="w-8 h-8 grid place-items-center rounded-lg text-ink-3 hover:bg-surface-2 hover:text-ink"
                  aria-label={`Mover ${nombre}`}
                >
                  <MoreVertical className="size-4" aria-hidden />
                </span>
              }
              items={itemsMenu}
            />
          </span>
        </div>
      </div>

      {oportunidad.nombre && oportunidad.nombre !== nombre && (
        <p className="text-ink-2 text-xs mt-1 truncate">{oportunidad.nombre}</p>
      )}

      <dl className="mt-2.5 space-y-1.5 text-[13px]">
        {negocio && (
          <div className="flex gap-2">
            <dt className="text-ink-2 flex-none">Business name:</dt>
            <dd className="min-w-0 truncate font-medium">{negocio}</dd>
          </div>
        )}
        <div className="flex gap-2">
          <dt className="text-ink-2 flex-none">Value:</dt>
          <dd className="min-w-0 truncate font-medium">{formatMoneda(oportunidad.valor, oportunidad.moneda)}</dd>
        </div>
        <div className="flex gap-2">
          <dt className="text-ink-2 flex-none">Pipeline:</dt>
          <dd className="min-w-0 truncate">{embudoNombre}</dd>
        </div>
      </dl>

      <div className="flex items-center gap-0.5 mt-3 pt-2.5 border-t border-border/70">
        {contacto?.telefono ? (
          <a
            href={`tel:${contacto.telefono}`}
            onClick={(event) => event.stopPropagation()}
            className={CLASE_ICONO_ACCION}
            aria-label={`Llamar a ${nombre}`}
            title="Llamar"
          >
            <Phone className="size-4" aria-hidden />
          </a>
        ) : (
          <span className={cn(CLASE_ICONO_ACCION, "opacity-40")} title="Sin teléfono">
            <Phone className="size-4" aria-hidden />
          </span>
        )}
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onMensaje(oportunidad);
          }}
          className={CLASE_ICONO_ACCION}
          aria-label={`Escribir a ${nombre}`}
          title="Mensaje"
        >
          <MessageSquare className="size-4" aria-hidden />
        </button>
        <button
          type="button"
          onClick={(event) => {
            event.stopPropagation();
            onNota(oportunidad);
          }}
          className={CLASE_ICONO_ACCION}
          aria-label={`Notas de ${nombre}`}
          title="Notas"
        >
          <StickyNote className="size-4" aria-hidden />
        </button>
        <span className="ml-auto text-ink-3 text-xs">{oportunidad.probabilidad}% prob.</span>
      </div>
    </article>
  );
};
