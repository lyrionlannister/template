import { useCallback } from "react";
import { useApiClient } from "../../shared/hooks/use-api-client";
import type {
  Conversacion,
  ConversacionDetalle,
  ConversacionesPaginadas,
  Embudo,
  EstadoConversacion,
  Mensaje,
  Oportunidad,
  OportunidadesPaginadas,
} from "../types/crm";

export const useCrm = () => {
  const { apiClient } = useApiClient();

  const listarConversaciones = useCallback(
    (pagina: number, porPagina: number, estado?: EstadoConversacion | null, asignado?: boolean | null) => {
      const query = new URLSearchParams({ pagina: String(pagina), porPagina: String(porPagina) });
      if (estado) query.set("estado", estado);
      if (asignado !== null && asignado !== undefined) query.set("asignado", String(asignado));
      return apiClient<ConversacionesPaginadas>(`/crm/conversaciones?${query.toString()}`);
    },
    [apiClient],
  );

  const obtenerConversacion = useCallback(
    (publicId: string, pagina: number, porPagina: number) =>
      apiClient<ConversacionDetalle>(`/crm/conversaciones/${publicId}?pagina=${pagina}&porPagina=${porPagina}`),
    [apiClient],
  );

  const responderConversacion = useCallback(
    (publicId: string, datos: { cuerpo?: string; plantillaPublicId?: string }) =>
      apiClient<Mensaje>(`/crm/conversaciones/${publicId}/mensajes`, {
        method: "POST",
        body: JSON.stringify(datos),
      }),
    [apiClient],
  );

  const asignarConversacion = useCallback(
    (publicId: string, asignadoUsuarioPublicId: string | null) =>
      apiClient<Conversacion>(`/crm/conversaciones/${publicId}/asignar`, {
        method: "PATCH",
        body: JSON.stringify({ asignadoUsuarioPublicId }),
      }),
    [apiClient],
  );

  const cambiarEstadoConversacion = useCallback(
    (publicId: string, estado: EstadoConversacion) =>
      apiClient<Conversacion>(`/crm/conversaciones/${publicId}/estado`, {
        method: "PATCH",
        body: JSON.stringify({ estado }),
      }),
    [apiClient],
  );

  const marcarConversacionLeida = useCallback(
    (publicId: string) =>
      apiClient<Conversacion>(`/crm/conversaciones/${publicId}/leido`, { method: "PATCH" }),
    [apiClient],
  );

  const listarEmbudos = useCallback(() => apiClient<Embudo[]>("/crm/embudos"), [apiClient]);

  const listarOportunidades = useCallback(
    (embudoPublicId: string, pagina: number, porPagina: number) =>
      apiClient<OportunidadesPaginadas>(
        `/crm/embudos/${embudoPublicId}/oportunidades?pagina=${pagina}&porPagina=${porPagina}`,
      ),
    [apiClient],
  );

  const moverOportunidadEtapa = useCallback(
    (oportunidadPublicId: string, etapaPublicId: string) =>
      apiClient<Oportunidad>(`/crm/oportunidades/${oportunidadPublicId}/etapa`, {
        method: "PATCH",
        body: JSON.stringify({ etapaPublicId }),
      }),
    [apiClient],
  );

  return {
    listarConversaciones,
    obtenerConversacion,
    responderConversacion,
    asignarConversacion,
    cambiarEstadoConversacion,
    marcarConversacionLeida,
    listarEmbudos,
    listarOportunidades,
    moverOportunidadEtapa,
  };
};
