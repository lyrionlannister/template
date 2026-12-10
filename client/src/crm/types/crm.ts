export type CanalConversacion = "whatsapp" | "sms" | "rcs";
export type EstadoConversacion = "abierta" | "cerrada";
export type DireccionMensaje = "entrante" | "saliente";
export type EstadoMensaje = "enviado" | "entregado" | "leido" | "fallido";
export type EstadoOportunidad = "abierta" | "ganada" | "perdida";

export interface ContactoResumen {
  publicId: string;
  telefono: string;
  variables: Record<string, string>;
}

export interface Conversacion {
  publicId: string;
  contacto: ContactoResumen | null;
  canal: CanalConversacion;
  estado: EstadoConversacion;
  asignadoUsuarioPublicId: string | null;
  ultimoMensajeEn: string | null;
  noLeidos: number;
  creadoEn: string;
}

export interface ConversacionesPaginadas {
  conversaciones: Conversacion[];
  total: number;
  pagina: number;
  porPagina: number;
}

export interface Mensaje {
  publicId: string;
  direccion: DireccionMensaje;
  canal: CanalConversacion;
  cuerpo: string;
  estado: EstadoMensaje | null;
  metaMessageId: string | null;
  creadoEn: string;
}

export interface ConversacionDetalle {
  conversacion: Conversacion;
  mensajes: Mensaje[];
  totalMensajes: number;
  pagina: number;
  porPagina: number;
}

export interface EtapaEmbudo {
  publicId: string;
  nombre: string;
  posicion: number;
  color: string | null;
  esGanada: boolean;
  esPerdida: boolean;
}

export interface Embudo {
  publicId: string;
  nombre: string;
  esPredeterminado: boolean;
  etapas: EtapaEmbudo[];
  creadoEn: string;
}

export interface Oportunidad {
  publicId: string;
  embudoPublicId: string;
  etapaPublicId: string;
  etapaNombre: string;
  contacto: ContactoResumen | null;
  nombre: string;
  valor: string;
  moneda: string;
  probabilidad: number;
  fechaCierreEsperada: string | null;
  proximoPaso: string | null;
  estado: EstadoOportunidad;
  asignadoUsuarioPublicId: string | null;
  creadoEn: string;
  actualizadoEn: string;
}

export interface TotalEtapa {
  etapaPublicId: string;
  cantidad: number;
  sumaValores: string;
}

export interface OportunidadesPaginadas {
  oportunidades: Oportunidad[];
  totalesPorEtapa: TotalEtapa[];
  total: number;
  pagina: number;
  porPagina: number;
}

export type OrdenOportunidad =
  | "actualizado_desc"
  | "valor_desc"
  | "valor_asc"
  | "creado_desc"
  | "creado_asc"
  | "nombre_asc"
  | "nombre_desc"
  | "cierre_asc"
  | "cierre_desc";

export type FiltroAsignado = "todos" | "sin_asignar" | "con_asignado" | "mios";

export interface FiltrosOportunidades {
  busqueda?: string;
  etapaPublicId?: string;
  asignado?: boolean;
  asignadoUsuarioPublicId?: string;
  orden?: OrdenOportunidad;
}

export interface CrearOportunidad {
  contactoPublicId: string;
  embudoPublicId: string;
  etapaPublicId: string | null;
  nombre: string | null;
  valor: string;
  moneda: string;
  probabilidad: number;
  fechaCierreEsperada: string | null;
  proximoPaso: string | null;
  asignadoUsuarioPublicId: string | null;
}

export interface ActualizarOportunidad {
  nombre?: string;
  valor?: string;
  probabilidad?: number;
  fechaCierreEsperada?: string | null;
  proximoPaso?: string | null;
  asignadoUsuarioPublicId?: string | null;
  etapaPublicId?: string;
}

export interface NotaContacto {
  publicId: string;
  cuerpo: string;
  autorPublicId: string | null;
  creadoEn: string;
  actualizadoEn: string;
}

export interface NotasPaginadas {
  notas: NotaContacto[];
  total: number;
  pagina: number;
  porPagina: number;
}

export type TipoEventoHistorial = "mensaje" | "nota" | "oportunidad";

export interface EventoHistorial {
  tipo: TipoEventoHistorial;
  publicId: string;
  creadoEn: string;
  // Mensaje: de cualquiera de las conversaciones del contacto.
  direccion: DireccionMensaje | null;
  canal: CanalConversacion | null;
  cuerpo: string | null;
  estadoMensaje: EstadoMensaje | null;
  conversacionPublicId: string | null;
  // Nota: quién la escribió (null si el autor ya no existe).
  autorPublicId: string | null;
  // Nota: última edición; difiere de `creadoEn` cuando se editó.
  notaActualizadoEn: string | null;
  // Oportunidad: evento derivado, sin tabla de movimientos. `creadoEn`
  // es la última actualización; `esCreacion` dice si es la creación o
  // una actualización posterior (cambio de etapa, de valor o de datos).
  oportunidadNombre: string | null;
  oportunidadValor: string | null;
  oportunidadMoneda: string | null;
  oportunidadEstado: EstadoOportunidad | null;
  etapaNombre: string | null;
  embudoNombre: string | null;
  embudoPublicId: string | null;
  esCreacion: boolean | null;
  oportunidadCreadoEn: string | null;
}

export interface HistorialContacto {
  contacto: ContactoResumen;
  eventos: EventoHistorial[];
  total: number;
  pagina: number;
  porPagina: number;
}
