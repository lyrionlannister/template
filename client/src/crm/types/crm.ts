export type CanalConversacion = "whatsapp" | "sms" | "rcs";
export type EstadoConversacion = "abierta" | "cerrada";
export type DireccionMensaje = "entrante" | "saliente";
export type EstadoMensaje = "enviado" | "entregado" | "leido" | "fallido";
export type EstadoOportunidad = "abierta" | "ganada" | "perdida";

export interface ContactoResumen {
  publicId: string;
  telefono: string;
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
