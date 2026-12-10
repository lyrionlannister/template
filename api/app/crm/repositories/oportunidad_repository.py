"""Acceso a datos puro de `Oportunidad`. Tenant-scoped: toda
oportunidad pertenece a un tenant y se lee siempre en su contexto.

`totales_por_etapa` agrega por etapa con un LEFT JOIN desde las etapas:
una etapa sin oportunidades aparece con cantidad 0 y suma 0, no se
omite. La suma es Decimal (Numeric); el `coalesce` evita NULL en
etapas vacías.

Los filtros del tablero (`FiltrosOportunidad`) se aplican igual en el
listado, el conteo y los totales por etapa: las condiciones sobre
`Oportunidad` van en el ON del LEFT JOIN de los totales, no en el
WHERE, para que una etapa sin coincidencias siga apareciendo con 0.
"""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, or_, select

from app.core.database.tenant_context import get_current_tenant_id
from app.core.database.tenant_repository import TenantScopedRepository
from app.crm.enums.crm_enums import OrdenOportunidad
from app.crm.models.etapa_embudo_model import EtapaEmbudo
from app.crm.models.oportunidad_model import Oportunidad


@dataclass
class TotalEtapa:
    etapa_public_id: UUID
    cantidad: int
    suma_valores: Decimal


@dataclass
class FiltrosOportunidad:
    """Filtros del tablero de oportunidades. `busqueda` casa con el
    nombre (ILIKE) o con el teléfono del contacto: el service resuelve
    el teléfono a `contacto_ids` vía `ContactsService` y aquí se filtra
    por esos ids. `orden` inválido no llega: el controlador lo valida
    como `OrdenOportunidad` (422)."""

    busqueda: str | None = None
    contacto_ids: list[int] | None = None
    etapa_id: int | None = None
    asignado: bool | None = None
    asignado_usuario_id: int | None = None
    orden: OrdenOportunidad = OrdenOportunidad.actualizado_desc


class OportunidadRepository(TenantScopedRepository[Oportunidad]):
    model = Oportunidad

    def _condiciones_oportunidad(self, filtros: FiltrosOportunidad | None) -> list:
        """Condiciones sobre `Oportunidad` (sin el embudo): las usan el
        listado, el conteo y el ON del LEFT JOIN de los totales."""
        if filtros is None:
            return []
        condiciones = []
        if filtros.busqueda:
            por_nombre = Oportunidad.nombre.ilike(f"%{filtros.busqueda}%")
            if filtros.contacto_ids:
                condiciones.append(
                    or_(
                        por_nombre,
                        Oportunidad.contacto_id.in_(filtros.contacto_ids),
                    )
                )
            else:
                condiciones.append(por_nombre)
        if filtros.etapa_id is not None:
            condiciones.append(Oportunidad.etapa_id == filtros.etapa_id)
        if filtros.asignado is True:
            condiciones.append(Oportunidad.asignado_usuario_id.is_not(None))
        elif filtros.asignado is False:
            condiciones.append(Oportunidad.asignado_usuario_id.is_(None))
        if filtros.asignado_usuario_id is not None:
            condiciones.append(
                Oportunidad.asignado_usuario_id == filtros.asignado_usuario_id
            )
        return condiciones

    @staticmethod
    def _ordenar(consulta, orden: OrdenOportunidad):
        """Orden del listado. En cierre los nulos van al final en ambos
        sentidos; el `id` desempata para un orden estable."""
        if orden == OrdenOportunidad.valor_desc:
            criterio = [Oportunidad.valor.desc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.valor_asc:
            criterio = [Oportunidad.valor.asc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.creado_desc:
            criterio = [Oportunidad.creado_en.desc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.creado_asc:
            criterio = [Oportunidad.creado_en.asc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.nombre_asc:
            criterio = [Oportunidad.nombre.asc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.nombre_desc:
            criterio = [Oportunidad.nombre.desc(), Oportunidad.id.desc()]
        elif orden == OrdenOportunidad.cierre_asc:
            criterio = [
                Oportunidad.fecha_cierre_esperada.asc().nulls_last(),
                Oportunidad.id.desc(),
            ]
        elif orden == OrdenOportunidad.cierre_desc:
            criterio = [
                Oportunidad.fecha_cierre_esperada.desc().nulls_last(),
                Oportunidad.id.desc(),
            ]
        else:  # actualizado_desc, el orden por defecto
            criterio = [Oportunidad.actualizado_en.desc(), Oportunidad.id.desc()]
        return consulta.order_by(*criterio)

    async def obtener_por_public_id(self, public_id: UUID) -> Oportunidad | None:
        resultado = await self.session.execute(
            self.scoped().where(Oportunidad.public_id == public_id)
        )
        return resultado.scalars().first()

    async def listar_por_embudo(
        self,
        embudo_id: int,
        limite: int,
        desplazamiento: int,
        filtros: FiltrosOportunidad | None = None,
    ) -> list[Oportunidad]:
        orden = (
            filtros.orden if filtros is not None else OrdenOportunidad.actualizado_desc
        )
        consulta = self._ordenar(
            self.scoped().where(
                Oportunidad.embudo_id == embudo_id,
                *self._condiciones_oportunidad(filtros),
            ),
            orden,
        )
        resultado = await self.session.execute(
            consulta.limit(limite).offset(desplazamiento)
        )
        return list(resultado.scalars().all())

    async def contar_por_embudo(
        self, embudo_id: int, filtros: FiltrosOportunidad | None = None
    ) -> int:
        resultado = await self.session.execute(
            self.scoped()
            .where(
                Oportunidad.embudo_id == embudo_id,
                *self._condiciones_oportunidad(filtros),
            )
            .with_only_columns(func.count())
        )
        return resultado.scalar_one()

    async def contar_por_etapa(self, etapa_id: int) -> int:
        """Oportunidades en una etapa: lo usa el borrado de etapas (una
        etapa con oportunidades no se puede eliminar)."""
        resultado = await self.session.execute(
            self.scoped()
            .where(Oportunidad.etapa_id == etapa_id)
            .with_only_columns(func.count())
        )
        return resultado.scalar_one()

    async def totales_por_etapa(
        self, embudo_id: int, filtros: FiltrosOportunidad | None = None
    ) -> list[TotalEtapa]:
        tenant_id = get_current_tenant_id()
        condicion_union = Oportunidad.etapa_id == EtapaEmbudo.id
        condiciones = self._condiciones_oportunidad(filtros)
        if condiciones:
            condicion_union = and_(condicion_union, *condiciones)
        consulta = (
            select(
                EtapaEmbudo.public_id,
                func.count(Oportunidad.id).label("cantidad"),
                func.coalesce(func.sum(Oportunidad.valor), 0).label("suma_valores"),
            )
            .select_from(EtapaEmbudo)
            .outerjoin(Oportunidad, condicion_union)
            .where(
                EtapaEmbudo.embudo_id == embudo_id,
                EtapaEmbudo.tenant_id == tenant_id,
            )
            .group_by(EtapaEmbudo.public_id, EtapaEmbudo.posicion)
            .order_by(EtapaEmbudo.posicion)
        )
        resultado = await self.session.execute(consulta)
        return [
            TotalEtapa(
                etapa_public_id=fila[0],
                cantidad=fila[1],
                suma_valores=fila[2],
            )
            for fila in resultado.all()
        ]
