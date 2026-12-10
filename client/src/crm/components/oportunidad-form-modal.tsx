import { useEffect, useMemo, useState, type FC } from "react";
import { Plus, Search } from "lucide-react";
import { ApiError } from "../../shared/types/api-error";
import { Alert } from "../../ui/components/alert";
import { Button } from "../../ui/components/button";
import { Field } from "../../ui/components/field";
import { Input } from "../../ui/components/input";
import { Modal } from "../../ui/components/modal";
import { Select } from "../../ui/components/select";
import { Spinner } from "../../ui/components/spinner";
import { useContacts } from "../../contacts/hooks/use-contacts";
import type { Contacto } from "../../contacts/types/contacto";
import { useCrm } from "../hooks/use-crm";
import type { Embudo } from "../types/crm";
import { nombreContacto, nombreNegocio } from "../utils/crm-utils";

interface OportunidadFormModalProps {
  open: boolean;
  embudos: Embudo[];
  embudoActualPublicId: string | null;
  onClose: () => void;
  onCreada: () => void;
}

export const OportunidadFormModal: FC<OportunidadFormModalProps> = ({
  open,
  embudos,
  embudoActualPublicId,
  onClose,
  onCreada,
}) => {
  const { crearOportunidad } = useCrm();
  const { listarContactos } = useContacts();

  const [busquedaContacto, setBusquedaContacto] = useState("");
  const [resultados, setResultados] = useState<Contacto[]>([]);
  const [buscando, setBuscando] = useState(false);
  const [contacto, setContacto] = useState<Contacto | null>(null);

  const [embudoPublicId, setEmbudoPublicId] = useState(embudoActualPublicId ?? "");
  const [etapaPublicId, setEtapaPublicId] = useState("");
  const [nombre, setNombre] = useState("");
  const [valor, setValor] = useState("0");
  const [moneda, setMoneda] = useState("COP");
  const [probabilidad, setProbabilidad] = useState(0);
  const [fechaCierre, setFechaCierre] = useState("");
  const [proximoPaso, setProximoPaso] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [creando, setCreando] = useState(false);

  const embudoElegido = useMemo(
    () => embudos.find((embudo) => embudo.publicId === embudoPublicId) ?? null,
    [embudos, embudoPublicId],
  );

  // Al abrir: valores por defecto (embudo actual, primera etapa).
  useEffect(() => {
    if (!open) return;
    setBusquedaContacto("");
    setResultados([]);
    setContacto(null);
    setEmbudoPublicId(embudoActualPublicId ?? embudos[0]?.publicId ?? "");
    setNombre("");
    setValor("0");
    setMoneda("COP");
    setProbabilidad(0);
    setFechaCierre("");
    setProximoPaso("");
    setError(null);
  }, [open, embudoActualPublicId, embudos]);

  // La etapa por defecto es la primera del embudo elegido.
  useEffect(() => {
    setEtapaPublicId(embudoElegido?.etapas[0]?.publicId ?? "");
  }, [embudoElegido]);

  // Búsqueda de contactos por teléfono, con debounce.
  useEffect(() => {
    if (!open || contacto) return;
    const texto = busquedaContacto.trim();
    if (texto.length < 3) {
      setResultados([]);
      return;
    }
    setBuscando(true);
    const timer = window.setTimeout(() => {
      listarContactos(1, 10, texto)
        .then((resultado) => setResultados(resultado.contactos))
        .catch(() => setResultados([]))
        .finally(() => setBuscando(false));
    }, 400);
    return () => window.clearTimeout(timer);
  }, [open, busquedaContacto, contacto, listarContactos]);

  const crear = async () => {
    if (!contacto || !embudoPublicId) return;
    setCreando(true);
    setError(null);
    try {
      await crearOportunidad({
        contactoPublicId: contacto.publicId,
        embudoPublicId,
        etapaPublicId: etapaPublicId || null,
        nombre: nombre.trim() || null,
        valor: valor.trim() || "0",
        moneda,
        probabilidad,
        fechaCierreEsperada: fechaCierre || null,
        proximoPaso: proximoPaso.trim() || null,
        asignadoUsuarioPublicId: null,
      });
      onCreada();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear la oportunidad.");
    } finally {
      setCreando(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Agregar oportunidad"
      icon={Plus}
      description="Crea una oportunidad en el embudo para un contacto que ya existe."
      footer={
        <>
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button type="button" onClick={() => void crear()} loading={creando} disabled={!contacto || !embudoPublicId}>
            Crear oportunidad
          </Button>
        </>
      }
    >
      {error && (
        <div className="mb-4.5">
          <Alert variant="err" title="Algo salió mal" onClose={() => setError(null)}>
            {error}
          </Alert>
        </div>
      )}

      <Field label="Contacto" htmlFor="nueva-oportunidad-contacto" hint="Busca por teléfono (mínimo 3 caracteres).">
        {contacto ? (
          <div className="flex items-center justify-between gap-2 bg-surface-2 border border-border rounded-[13px] px-3.75 h-11.5">
            <span className="text-sm min-w-0 truncate">
              <b>{nombreContacto(contacto)}</b>
              {nombreNegocio(contacto) && ` · ${nombreNegocio(contacto)}`}
              <span className="text-ink-2"> · {contacto.telefono}</span>
            </span>
            <Button type="button" variant="ghost" size="sm" onClick={() => setContacto(null)}>
              Cambiar
            </Button>
          </div>
        ) : (
          <>
            <div className="relative">
              <Search className="size-4 text-ink-3 absolute left-3.75 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden />
              <Input
                id="nueva-oportunidad-contacto"
                className="pl-10"
                value={busquedaContacto}
                onChange={(event) => setBusquedaContacto(event.target.value)}
                placeholder="Ej. 573001112233"
                inputMode="tel"
                autoComplete="off"
              />
            </div>
            {buscando ? (
              <div className="grid place-items-center py-4">
                <Spinner />
              </div>
            ) : busquedaContacto.trim().length >= 3 && resultados.length === 0 ? (
              <p className="text-ink-3 text-[13px] mt-2">No se encontró ningún contacto con ese teléfono.</p>
            ) : (
              resultados.length > 0 && (
                <ul className="mt-2 border border-border rounded-xl overflow-hidden divide-y divide-border/70">
                  {resultados.map((resultado) => (
                    <li key={resultado.publicId}>
                      <button
                        type="button"
                        onClick={() => setContacto(resultado)}
                        className="w-full text-left px-3.5 py-2.5 hover:bg-surface-2 transition-colors duration-fast ease-out"
                      >
                        <span className="block text-sm font-semibold truncate">
                          {nombreContacto(resultado)}
                        </span>
                        <span className="block text-ink-2 text-xs mt-0.5 truncate">
                          {nombreNegocio(resultado) ? `${nombreNegocio(resultado)} · ` : ""}
                          {resultado.telefono}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )
            )}
          </>
        )}
      </Field>

      <Field label="Embudo" htmlFor="nueva-oportunidad-embudo">
        <Select
          id="nueva-oportunidad-embudo"
          value={embudoPublicId}
          onChange={(event) => setEmbudoPublicId(event.target.value)}
          options={embudos.map((embudo) => ({ value: embudo.publicId, label: embudo.nombre }))}
        />
      </Field>

      <Field label="Etapa" htmlFor="nueva-oportunidad-etapa">
        <Select
          id="nueva-oportunidad-etapa"
          value={etapaPublicId}
          onChange={(event) => setEtapaPublicId(event.target.value)}
          options={(embudoElegido?.etapas ?? []).map((etapa) => ({ value: etapa.publicId, label: etapa.nombre }))}
        />
      </Field>

      <Field label="Nombre de la oportunidad (opcional)" htmlFor="nueva-oportunidad-nombre">
        <Input
          id="nueva-oportunidad-nombre"
          value={nombre}
          onChange={(event) => setNombre(event.target.value)}
          placeholder="Si se deja vacío, se usa el nombre del contacto"
        />
      </Field>

      <div className="grid grid-cols-2 gap-3">
        <Field label="Valor" htmlFor="nueva-oportunidad-valor">
          <Input
            id="nueva-oportunidad-valor"
            type="number"
            min="0"
            step="1"
            inputMode="decimal"
            value={valor}
            onChange={(event) => setValor(event.target.value)}
          />
        </Field>
        <Field label="Moneda" htmlFor="nueva-oportunidad-moneda">
          <Select
            id="nueva-oportunidad-moneda"
            value={moneda}
            onChange={(event) => setMoneda(event.target.value)}
            options={[
              { value: "COP", label: "COP" },
              { value: "MXN", label: "MXN" },
            ]}
          />
        </Field>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Field label="Probabilidad (%)" htmlFor="nueva-oportunidad-probabilidad">
          <Input
            id="nueva-oportunidad-probabilidad"
            type="number"
            min="0"
            max="100"
            step="1"
            value={String(probabilidad)}
            onChange={(event) => setProbabilidad(Number(event.target.value))}
          />
        </Field>
        <Field label="Cierre esperado" htmlFor="nueva-oportunidad-cierre">
          <Input
            id="nueva-oportunidad-cierre"
            type="date"
            value={fechaCierre}
            onChange={(event) => setFechaCierre(event.target.value)}
          />
        </Field>
      </div>

      <Field label="Próximo paso (opcional)" htmlFor="nueva-oportunidad-proximo-paso">
        <Input
          id="nueva-oportunidad-proximo-paso"
          value={proximoPaso}
          onChange={(event) => setProximoPaso(event.target.value)}
          placeholder="Ej. Llamar para confirmar la demo"
        />
      </Field>
    </Modal>
  );
};
