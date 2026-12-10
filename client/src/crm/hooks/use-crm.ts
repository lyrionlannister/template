import { useCallback } from "react";
import { useApiClient } from "../../shared/hooks/use-api-client";
import type {
  ActualizarOportunidad,
  Conversacion,
  ConversacionDetalle,
  ConversacionesPaginadas,
  CrearOportunidad,
  Embudo,
  EstadoConversacion,
  EtapaEmbudo,
  FiltrosOportunidades,
  HistorialContacto,
  Mensaje,
  NotaContacto,
  NotasPaginadas,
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

  const crearEmbudo = useCallback(
    (datos: { nombre: string; esPredeterminado?: boolean }) =>
      apiClient<Embudo>("/crm/embudos", { method: "POST", body: JSON.stringify(datos) }),
    [apiClient],
  );

  const crearEtapa = useCallback(
    (embudoPublicId: string, datos: { nombre: string; color?: string; esGanada?: boolean; esPerdida?: boolean }) =>
      apiClient<EtapaEmbudo>(`/crm/embudos/${embudoPublicId}/etapas`, {
        method: "POST",
        body: JSON.stringify(datos),
      }),
    [apiClient],
  );

  const actualizarEtapa = useCallback(
    (etapaPublicId: string, datos: { nombre?: string; color?: string; esGanada?: boolean; esPerdida?: boolean }) =>
      apiClient<EtapaEmbudo>(`/crm/etapas/${etapaPublicId}`, {
        method: "PATCH",
        body: JSON.stringify(datos),
      }),
    [apiClient],
  );

  const reordenarEtapas = useCallback(
    (embudoPublicId: string, etapaPublicIds: string[]) =>
      apiClient<EtapaEmbudo[]>(`/crm/embudos/${embudoPublicId}/etapas/reordenar`, {
        method: "PATCH",
        body: JSON.stringify({ etapaPublicIds }),
      }),
    [apiClient],
  );

  const eliminarEtapa = useCallback(
    (etapaPublicId: string) =>
      apiClient<null>(`/crm/etapas/${etapaPublicId}`, { method: "DELETE" }),
    [apiClient],
  );

  const listarOportunidades = useCallback(
    (embudoPublicId: string, pagina: number, porPagina: number, filtros?: FiltrosOportunidades) => {
      const query = new URLSearchParams({ pagina: String(pagina), porPagina: String(porPagina) });
      if (filtros?.busqueda) query.set("busqueda", filtros.busqueda);
      if (filtros?.etapaPublicId) query.set("etapaPublicId", filtros.etapaPublicId);
      if (filtros?.asignado !== undefined) query.set("asignado", String(filtros.asignado));
      if (filtros?.asignadoUsuarioPublicId) query.set("asignadoUsuarioPublicId", filtros.asignadoUsuarioPublicId);
      if (filtros?.orden) query.set("orden", filtros.orden);
      return apiClient<OportunidadesPaginadas>(
        `/crm/embudos/${embudoPublicId}/oportunidades?${query.toString()}`,
      );
    },
    [apiClient],
  );

  const obtenerOportunidad = useCallback(
    (oportunidadPublicId: string) =>
      apiClient<Oportunidad>(`/crm/oportunidades/${oportunidadPublicId}`),
    [apiClient],
  );

  const crearOportunidad = useCallback(
    (datos: CrearOportunidad) =>
      apiClient<Oportunidad>("/crm/oportunidades", { method: "POST", body: JSON.stringify(datos) }),
    [apiClient],
  );

  const actualizarOportunidad = useCallback(
    (oportunidadPublicId: string, datos: ActualizarOportunidad) =>
      apiClient<Oportunidad>(`/crm/oportunidades/${oportunidadPublicId}`, {
        method: "PATCH",
        body: JSON.stringify(datos),
      }),
    [apiClient],
  );

  const listarNotasContacto = useCallback(
    (contactoPublicId: string, pagina: number, porPagina: number) =>
      apiClient<NotasPaginadas>(
        `/crm/contactos/${contactoPublicId}/notas?pagina=${pagina}&porPagina=${porPagina}`,
      ),
    [apiClient],
  );

  const crearNotaContacto = useCallback(
    (contactoPublicId: string, cuerpo: string) =>
      apiClient<NotaContacto>(`/crm/contactos/${contactoPublicId}/notas`, {
        method: "POST",
        body: JSON.stringify({ cuerpo }),
      }),
    [apiClient],
  );

  const actualizarNotaContacto = useCallback(
    (contactoPublicId: string, notaPublicId: string, cuerpo: string) =>
      apiClient<NotaContacto>(`/crm/contactos/${contactoPublicId}/notas/${notaPublicId}`, {
        method: "PATCH",
        body: JSON.stringify({ cuerpo }),
      }),
    [apiClient],
  );

  const eliminarNotaContacto = useCallback(
    (contactoPublicId: string, notaPublicId: string) =>
      apiClient<null>(`/crm/contactos/${contactoPublicId}/notas/${notaPublicId}`, {
        method: "DELETE",
      }),
    [apiClient],
  );

  const obtenerHistorialContacto = useCallback(
    (contactoPublicId: string, pagina: number, porPagina: number) =>
      apiClient<HistorialContacto>(
        `/crm/contactos/${contactoPublicId}/historial?pagina=${pagina}&porPagina=${porPagina}`,
      ),
    [apiClient],
  );

  const obtenerConversacionDeContacto = useCallback(
    (contactoPublicId: string) =>
      apiClient<Conversacion>(`/crm/contactos/${contactoPublicId}/conversacion`),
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
    crearEmbudo,
    crearEtapa,
    actualizarEtapa,
    reordenarEtapas,
    eliminarEtapa,
    listarOportunidades,
    obtenerOportunidad,
    crearOportunidad,
    actualizarOportunidad,
    listarNotasContacto,
    crearNotaContacto,
    actualizarNotaContacto,
    eliminarNotaContacto,
    obtenerHistorialContacto,
    obtenerConversacionDeContacto,
    moverOportunidadEtapa,
  };
};
