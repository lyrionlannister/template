export type RolUsuario = "administrador" | "miembro";

export interface Usuario {
  publicId: string;
  email: string;
  rol: RolUsuario;
  mfaHabilitado: boolean;
  tenantNombre: string;
  esSuperadmin: boolean;
}

// Usuario del tenant para asignar conversaciones y oportunidades:
// solo lo necesario para elegirlo. No hay nombre en el modelo, así
// que el correo es lo que se muestra.
export interface UsuarioAsignable {
  publicId: string;
  email: string;
  rol: RolUsuario;
}
