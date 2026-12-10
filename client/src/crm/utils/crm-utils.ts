import type { ContactoResumen, Mensaje } from "../types/crm";

// Nombre a mostrar del contacto: variable "nombre"/"name" o el teléfono.
export const nombreContacto = (contacto: ContactoResumen | null): string =>
  contacto?.variables?.["nombre"] || contacto?.variables?.["name"] || contacto?.telefono || "Sin contacto";

// Nombre de negocio del contacto, si alguna variable lo trae.
export const nombreNegocio = (contacto: ContactoResumen | null): string | null =>
  contacto?.variables?.["empresa"] ||
  contacto?.variables?.["business_name"] ||
  contacto?.variables?.["negocio"] ||
  contacto?.variables?.["company"] ||
  null;

export const inicialesDeNombre = (nombre: string): string => {
  const partes = nombre.trim().split(/\s+/).filter(Boolean);
  if (partes.length === 0) return "--";
  if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
  return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
};

// El asignado solo viene como publicId, sin nombre.
export const etiquetaAsignado = (asignadoUsuarioPublicId: string | null, usuarioPublicId?: string | null): string => {
  if (!asignadoUsuarioPublicId) return "Sin asignar";
  if (usuarioPublicId && asignadoUsuarioPublicId === usuarioPublicId) return "Tú";
  return "Asignado";
};

// Ventana de servicio al cliente de WhatsApp: 24 h desde el último
// mensaje ENTRANTE (solo el contacto abre la ventana; una respuesta
// propia no la extiende). El backend es la autoridad y devuelve 422 si
// el texto llega fuera de ventana; esto solo decide qué muestra la caja
// de respuesta antes de enviar.
export const VENTANA_WHATSAPP_SEGUNDOS = 24 * 60 * 60;

export const dentroDeVentana = (mensajes: Mensaje[]): boolean => {
  const ultimoEntrante = [...mensajes]
    .reverse()
    .find((mensaje) => mensaje.direccion === "entrante");
  if (!ultimoEntrante) return false;
  const haceSegundos = (Date.now() - new Date(ultimoEntrante.creadoEn).getTime()) / 1000;
  return haceSegundos <= VENTANA_WHATSAPP_SEGUNDOS;
};

// Los montos llegan como string desde la API (nunca float). `Number()`
// aquí es solo para presentación, no para calcular.
export const formatMoneda = (valor: string, moneda: string): string =>
  new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: moneda,
    maximumFractionDigits: 0,
  }).format(Number(valor));

export const formatFechaHora = (iso: string): string =>
  new Date(iso).toLocaleString("es-CO", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
