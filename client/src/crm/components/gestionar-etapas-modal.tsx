import { useEffect, useState, type FC } from "react";
import { ArrowDown, ArrowUp, Columns3, Plus, Trash2 } from "lucide-react";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { Button } from "../../ui/components/button";
import { Input } from "../../ui/components/input";
import { Modal } from "../../ui/components/modal";
import { Pill } from "../../ui/components/pill";
import { useCrm } from "../hooks/use-crm";
import type { Embudo, EtapaEmbudo } from "../types/crm";

interface GestionarEtapasModalProps {
  open: boolean;
  embudo: Embudo | null;
  onClose: () => void;
  onActualizado: () => void;
}

export const GestionarEtapasModal: FC<GestionarEtapasModalProps> = ({
  open,
  embudo,
  onClose,
  onActualizado,
}) => {
  const { crearEtapa, actualizarEtapa, reordenarEtapas, eliminarEtapa } = useCrm();

  const [etapas, setEtapas] = useState<EtapaEmbudo[]>([]);
  const [nombreNuevo, setNombreNuevo] = useState("");
  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [nombreEditado, setNombreEditado] = useState("");
  const [confirmandoEliminarId, setConfirmandoEliminarId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    if (!open || !embudo) return;
    setEtapas([...embudo.etapas].sort((a, b) => a.posicion - b.posicion));
    setNombreNuevo("");
    setEditandoId(null);
    setConfirmandoEliminarId(null);
    setError(null);
  }, [open, embudo]);

  if (!embudo) return null;

  const crear = async () => {
    const nombre = nombreNuevo.trim();
    if (!nombre) return;
    setOcupado(true);
    setError(null);
    try {
      const creada = await crearEtapa(embudo.publicId, { nombre });
      setEtapas((actuales) => [...actuales, creada]);
      setNombreNuevo("");
      onActualizado();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear la etapa.");
    } finally {
      setOcupado(false);
    }
  };

  const renombrar = async (etapa: EtapaEmbudo) => {
    const nombre = nombreEditado.trim();
    setEditandoId(null);
    if (!nombre || nombre === etapa.nombre) return;
    setOcupado(true);
    setError(null);
    try {
      const actualizada = await actualizarEtapa(etapa.publicId, { nombre });
      setEtapas((actuales) => actuales.map((item) => (item.publicId === etapa.publicId ? actualizada : item)));
      onActualizado();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo renombrar la etapa.");
    } finally {
      setOcupado(false);
    }
  };

  const mover = async (indice: number, direccion: -1 | 1) => {
    const destino = indice + direccion;
    if (destino < 0 || destino >= etapas.length) return;
    const siguientes = [...etapas];
    [siguientes[indice], siguientes[destino]] = [siguientes[destino], siguientes[indice]];
    setEtapas(siguientes);
    setError(null);
    try {
      const ordenadas = await reordenarEtapas(
        embudo.publicId,
        siguientes.map((etapa) => etapa.publicId),
      );
      setEtapas(ordenadas);
      onActualizado();
    } catch (err) {
      // Revierte el orden local si el backend no lo aceptó.
      setEtapas([...embudo.etapas].sort((a, b) => a.posicion - b.posicion));
      setError(err instanceof ApiError ? err.message : "No se pudo reordenar las etapas.");
    }
  };

  const eliminar = async (etapa: EtapaEmbudo) => {
    setOcupado(true);
    setError(null);
    try {
      await eliminarEtapa(etapa.publicId);
      setEtapas((actuales) => actuales.filter((item) => item.publicId !== etapa.publicId));
      setConfirmandoEliminarId(null);
      onActualizado();
    } catch (err) {
      // 409: la etapa tiene oportunidades o es la última; el backend
      // explica el motivo en el mensaje y se muestra tal cual.
      setError(err instanceof ApiError ? err.message : "No se pudo eliminar la etapa.");
      setConfirmandoEliminarId(null);
    } finally {
      setOcupado(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Etapas de ${embudo.nombre}`}
      icon={Columns3}
      description="Renombra, crea, reordena o elimina las etapas de este embudo."
      footer={
        <Button type="button" variant="secondary" onClick={onClose}>
          Cerrar
        </Button>
      }
    >
      {error && (
        <div className="mb-4.5">
          <Alert variant="err" title="Algo salió mal" onClose={() => setError(null)}>
            {error}
          </Alert>
        </div>
      )}

      <ul className="space-y-2 mb-4">
        {etapas.map((etapa, indice) => (
          <li
            key={etapa.publicId}
            className="flex items-center gap-2 bg-surface-2/60 border border-border rounded-xl px-3 py-2"
          >
            <span className="flex flex-col flex-none">
              <button
                type="button"
                onClick={() => void mover(indice, -1)}
                disabled={indice === 0 || ocupado}
                className="w-7 h-6 grid place-items-center rounded-md text-ink-3 hover:bg-surface-2 hover:text-ink disabled:opacity-35"
                aria-label={`Subir ${etapa.nombre}`}
              >
                <ArrowUp className="size-3.5" aria-hidden />
              </button>
              <button
                type="button"
                onClick={() => void mover(indice, 1)}
                disabled={indice === etapas.length - 1 || ocupado}
                className="w-7 h-6 grid place-items-center rounded-md text-ink-3 hover:bg-surface-2 hover:text-ink disabled:opacity-35"
                aria-label={`Bajar ${etapa.nombre}`}
              >
                <ArrowDown className="size-3.5" aria-hidden />
              </button>
            </span>

            {editandoId === etapa.publicId ? (
              <Input
                value={nombreEditado}
                autoFocus
                onChange={(event) => setNombreEditado(event.target.value)}
                onBlur={() => void renombrar(etapa)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void renombrar(etapa);
                  if (event.key === "Escape") setEditandoId(null);
                }}
                aria-label="Nombre de la etapa"
              />
            ) : (
              <button
                type="button"
                onClick={() => {
                  setEditandoId(etapa.publicId);
                  setNombreEditado(etapa.nombre);
                }}
                className="flex-1 min-w-0 text-left text-sm font-medium truncate px-1 py-2 hover:text-brand-ink"
                title="Clic para renombrar"
              >
                {etapa.nombre}
              </button>
            )}

            {etapa.esGanada && <Pill variant="ok">Ganada</Pill>}
            {etapa.esPerdida && <Pill variant="err">Perdida</Pill>}

            {confirmandoEliminarId === etapa.publicId ? (
              <span className="flex items-center gap-1.5 flex-none">
                <Button type="button" variant="danger" size="sm" onClick={() => void eliminar(etapa)} loading={ocupado}>
                  Eliminar
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => setConfirmandoEliminarId(null)}>
                  No
                </Button>
              </span>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmandoEliminarId(etapa.publicId)}
                className="w-8 h-8 grid place-items-center rounded-lg text-ink-3 hover:bg-err-soft hover:text-err-ink flex-none"
                aria-label={`Eliminar ${etapa.nombre}`}
              >
                <Trash2 className="size-4" aria-hidden />
              </button>
            )}
          </li>
        ))}
      </ul>

      <div className="flex gap-2">
        <Input
          value={nombreNuevo}
          onChange={(event) => setNombreNuevo(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") void crear();
          }}
          placeholder="Nombre de la nueva etapa"
          aria-label="Nombre de la nueva etapa"
        />
        <Button type="button" variant="secondary" onClick={() => void crear()} loading={ocupado} disabled={!nombreNuevo.trim()}>
          <Plus className="size-4" aria-hidden />
          Agregar
        </Button>
      </div>
    </Modal>
  );
};
