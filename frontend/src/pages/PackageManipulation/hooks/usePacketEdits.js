import { useCallback, useMemo, useState } from 'react';

import { changeKey, optionChangeKey, sameValue, toApiChanges } from '@pages/PackageManipulation/fieldValues';

/** Sin cambios; referencia estable para no provocar renders de más. */
const NO_CHANGES = Object.freeze({});

/**
 * Hook que acumula los cambios del usuario sobre los paquetes de una
 * captura, por número de paquete.
 *
 * Cada cambio es `{header, field, kind, value, manual}`, con la forma que
 * pide la API (`kind` solo se usa en el navegador). Un cambio que deja el
 * campo con su valor original se descarta, salvo que fije a mano un campo
 * automático: fijarlo con su mismo valor evita que se recalcule.
 *
 * Agregar o quitar una opción de IPv4 o TCP también es un cambio:
 * `{header, action: 'add' | 'remove', value}`. Una opción agregada se
 * identifica con una clave nueva (`tcp_new0`, `tcp_new1`…) y las de la
 * captura conservan la suya aunque se quiten otras.
 *
 * @returns {{
 *   changesOf: function(number): Object,
 *   setChange: function(number, Object): void,
 *   removeChange: function(number, string, string): void,
 *   addOption: function(number, string, number): void,
 *   removeOption: function(number, string): void,
 *   restoreOption: function(number, string): void,
 *   resetPacket: function(number): void,
 *   clearAll: function(): void,
 *   editedNumbers: Set<number>,
 *   toSaveEdits: function(): Array<Object>,
 * }}
 * @example
 * const edits = usePacketEdits();
 * edits.setChange(7, { header: 'ipv4', field: 'ttl', kind: 'uint', value: '5', original: 64 });
 */
export function usePacketEdits() {
    // { [número de paquete]: { ['encabezado.campo']: cambio } }
    const [edits, setEdits] = useState({});

    const changesOf = useCallback((number) => edits[number] ?? NO_CHANGES, [edits]);

    const updatePacket = useCallback((number, update) => {
        setEdits((previous) => {
            const changes = update({ ...(previous[number] ?? {}) });
            const next = { ...previous };
            if (Object.keys(changes).length === 0) delete next[number];
            else next[number] = changes;
            return next;
        });
    }, []);

    /**
     * Guarda el valor de un campo.
     *
     * @param {number} number - Paquete (desde 1).
     * @param {Object} change - `{header, field, kind, value, manual, original}`;
     *     `original` es el valor del campo en la captura.
     */
    const setChange = useCallback((number, { header, field, kind, value, manual = false, original }) => {
        updatePacket(number, (changes) => {
            const key = changeKey(header, field);
            if (!manual && sameValue(kind, value, original)) delete changes[key];
            else changes[key] = { header, field, kind, value, manual };
            return changes;
        });
    }, [updatePacket]);

    /** Quita el cambio de un campo; vuelve a su valor original (o a recalcularse). */
    const removeChange = useCallback((number, header, field) => {
        updatePacket(number, (changes) => {
            delete changes[changeKey(header, field)];
            return changes;
        });
    }, [updatePacket]);

    /**
     * Agrega una opción al final de la lista de IPv4 o TCP.
     *
     * @param {number} number - Paquete (desde 1).
     * @param {string} owner - Encabezado dueño de la lista (`ipv4` o `tcp`).
     * @param {number} kind - Tipo de la opción, del catálogo del encabezado.
     */
    const addOption = useCallback((number, owner, kind) => {
        updatePacket(number, (changes) => {
            const prefix = `${owner}_new`;
            const used = Object.values(changes)
                .filter((change) => change.header.startsWith(prefix))
                .map((change) => Number(change.header.slice(prefix.length)));
            const header = `${prefix}${used.length ? Math.max(...used) + 1 : 0}`;
            changes[optionChangeKey(header)] = { header, action: 'add', value: kind };
            return changes;
        });
    }, [updatePacket]);

    /**
     * Quita una opción con los cambios de sus campos. Una opción agregada
     * simplemente deja de agregarse.
     */
    const removeOption = useCallback((number, header) => {
        updatePacket(number, (changes) => {
            const wasAdded = changes[optionChangeKey(header)]?.action === 'add';
            for (const [key, change] of Object.entries(changes)) {
                if (change.header === header) delete changes[key];
            }
            if (!wasAdded) changes[optionChangeKey(header)] = { header, action: 'remove' };
            return changes;
        });
    }, [updatePacket]);

    /** Devuelve a la lista una opción de la captura que se había quitado. */
    const restoreOption = useCallback((number, header) => {
        updatePacket(number, (changes) => {
            delete changes[optionChangeKey(header)];
            return changes;
        });
    }, [updatePacket]);

    /** Descarta todos los cambios de un paquete. */
    const resetPacket = useCallback((number) => {
        updatePacket(number, () => ({}));
    }, [updatePacket]);

    /** Descarta los cambios de todos los paquetes. */
    const clearAll = useCallback(() => setEdits({}), []);

    /** Cuerpo `edits` de `POST .../save`: un elemento por paquete, en orden. */
    const toSaveEdits = useCallback(() => Object.entries(edits)
        .map(([number, changes]) => ({ number: Number(number), changes: toApiChanges(changes) }))
        .sort((a, b) => a.number - b.number), [edits]);

    const editedNumbers = useMemo(
        () => new Set(Object.keys(edits).map(Number)),
        [edits],
    );

    return {
        changesOf,
        setChange,
        removeChange,
        addOption,
        removeOption,
        restoreOption,
        resetPacket,
        clearAll,
        editedNumbers,
        toSaveEdits,
    };
}
