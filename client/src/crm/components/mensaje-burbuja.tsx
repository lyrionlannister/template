import type { FC } from "react";
import { Check, CheckCheck } from "lucide-react";
import { cn } from "../../shared/utils/cn";
import type { Mensaje } from "../types/crm";
import { formatFechaHora } from "../utils/crm-utils";

const ESTADO_LABEL: Record<string, string> = {
  enviado: "Enviado",
  entregado: "Entregado",
  leido: "Leído",
  fallido: "Fallido",
};

export const MensajeBurbuja: FC<{ mensaje: Mensaje }> = ({ mensaje }) => {
  const entrante = mensaje.direccion === "entrante";
  return (
    <div className={cn("flex", entrante ? "justify-start" : "justify-end")}>
      <div
        className={cn(
          "max-w-[85%] md:max-w-[70%] rounded-2xl px-3.5 py-2.5",
          entrante ? "bg-surface-2 border border-border rounded-tl-md" : "bg-brand text-white rounded-tr-md",
        )}
      >
        <p className="text-sm whitespace-pre-wrap break-words">{mensaje.cuerpo}</p>
        <div
          className={cn(
            "flex items-center gap-1.5 mt-1 text-[11px]",
            entrante ? "text-ink-3" : "text-white/70 justify-end",
          )}
        >
          <span>{formatFechaHora(mensaje.creadoEn)}</span>
          {!entrante && mensaje.estado && (
            <span className="inline-flex items-center gap-1">
              {mensaje.estado === "leido" ? (
                <CheckCheck className="size-3.5" aria-hidden />
              ) : (
                <Check className="size-3.5" aria-hidden />
              )}
              {ESTADO_LABEL[mensaje.estado] ?? mensaje.estado}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
