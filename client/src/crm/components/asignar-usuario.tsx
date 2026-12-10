import { useEffect, useState, type FC } from "react";
import { useAuth } from "../../auth/hooks/use-auth";
import type { UsuarioAsignable } from "../../auth/types/usuario";
import { Select } from "../../ui/components/select";

const ROL_LABEL: Record<UsuarioAsignable["rol"], string> = {
  administrador: "Administrador",
  miembro: "Miembro",
};

interface AsignarUsuarioProps {
  asignadoUsuarioPublicId: string | null;
  usuarioPublicId: string | null;
  onAsignar: (asignadoUsuarioPublicId: string | null) => void;
  disabled?: boolean;
  id?: string;
}

// Desplegable para asignar una conversación o una oportunidad a un
// agente del tenant. Opciones: "Sin asignar" (quita la asignación),
// "Asignarme" (el usuario actual) y el resto de usuarios del tenant
// por correo y rol. La lista se carga aquí mismo, así el mismo control
// sirve en la bandeja y en el drawer de oportunidad.
export const AsignarUsuario: FC<AsignarUsuarioProps> = ({
  asignadoUsuarioPublicId,
  usuarioPublicId,
  onAsignar,
  disabled = false,
  id = "asignar-usuario",
}) => {
  const { listarUsuarios } = useAuth();
  const [usuarios, setUsuarios] = useState<UsuarioAsignable[]>([]);
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    let cancelado = false;
    listarUsuarios()
      .then((lista) => {
        if (!cancelado) setUsuarios(lista);
      })
      .catch(() => {
        if (!cancelado) setUsuarios([]);
      })
      .finally(() => {
        if (!cancelado) setCargando(false);
      });
    return () => {
      cancelado = true;
    };
  }, [listarUsuarios]);

  const opciones = [
    { value: "", label: "Sin asignar" },
    ...(usuarioPublicId ? [{ value: usuarioPublicId, label: "Asignarme" }] : []),
    ...usuarios
      .filter((usuario) => usuario.publicId !== usuarioPublicId)
      .map((usuario) => ({
        value: usuario.publicId,
        label: `${usuario.email} · ${ROL_LABEL[usuario.rol]}`,
      })),
  ];
  // Asignado a alguien que ya no está en la lista (p. ej. inactivo):
  // se muestra igual, para no perder de vista la asignación.
  if (
    asignadoUsuarioPublicId &&
    !opciones.some((opcion) => opcion.value === asignadoUsuarioPublicId)
  ) {
    opciones.push({
      value: asignadoUsuarioPublicId,
      label: "Asignado (usuario no disponible)",
    });
  }

  return (
    <Select
      id={id}
      aria-label="Asignar a"
      value={asignadoUsuarioPublicId ?? ""}
      disabled={disabled || cargando}
      onChange={(event) => onAsignar(event.target.value || null)}
      options={cargando ? [{ value: "", label: "Cargando usuarios…" }] : opciones}
    />
  );
};
