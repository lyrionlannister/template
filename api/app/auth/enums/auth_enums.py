"""Enumeraciones del dominio auth: estado de tenant, rol de usuario y canal
de envío del OTP de inicio de sesión."""

import enum


class EstadoTenant(enum.StrEnum):
    trial = "trial"
    activo = "activo"
    suspendido = "suspendido"


class RolUsuario(enum.StrEnum):
    administrador = "administrador"
    miembro = "miembro"


class CanalOtp(enum.StrEnum):
    whatsapp = "whatsapp"
    sms = "sms"


class Permiso(enum.StrEnum):
    """Catálogo de permisos del CRM (dimensionamiento §3, patrón RBAC por
    permisos): la bandeja y los embudos se exigen por permiso, no por
    rol directo. El rol solo dice qué permisos tiene cada usuario
    (`PERMISOS_POR_ROL`)."""

    inbox_ver = "inbox.ver"
    inbox_responder = "inbox.responder"
    pipeline_ver = "pipeline.ver"
    pipeline_editar = "pipeline.editar"
    oportunidad_mover = "oportunidad.mover"


# Permisos por rol (dimensionamiento §4): el administrador tiene todos;
# el miembro tiene todos salvo `pipeline.editar` -- crear/editar
# embudos, etapas y oportunidades es solo de admins; el resto solo
# mueve oportunidades.
PERMISOS_POR_ROL: dict[RolUsuario, frozenset[Permiso]] = {
    RolUsuario.administrador: frozenset(
        (
            Permiso.inbox_ver,
            Permiso.inbox_responder,
            Permiso.pipeline_ver,
            Permiso.pipeline_editar,
            Permiso.oportunidad_mover,
        )
    ),
    RolUsuario.miembro: frozenset(
        (
            Permiso.inbox_ver,
            Permiso.inbox_responder,
            Permiso.pipeline_ver,
            Permiso.oportunidad_mover,
        )
    ),
}


def tiene_permiso(rol: RolUsuario, permiso: Permiso) -> bool:
    """Si el rol trae el permiso. Un rol desconocido no tiene ninguno."""
    return permiso in PERMISOS_POR_ROL.get(rol, frozenset())
