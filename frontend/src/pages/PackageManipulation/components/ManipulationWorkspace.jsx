import { useEffect, useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBoxesStacked, faFileLines } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import { PROTOCOLS } from '@constants';
import PacketList from '@pages/PackageManipulation/components/PacketList';
import { PacketEditor } from '@pages/PackageManipulation/components/PacketEditor';
import ManipulationNotice from '@pages/PackageManipulation/components/ManipulationNotice';
import SaveBar from '@pages/PackageManipulation/components/SaveBar';
import SaveResult from '@pages/PackageManipulation/components/SaveResult';
import { useApiGet } from '@pages/PackageManipulation/hooks/useApiGet';
import { useDownloadCapture } from '@pages/PackageManipulation/hooks/useDownloadCapture';
import { useForwardJob } from '@pages/PackageManipulation/hooks/useForwardJob';
import { ForwardDialog } from '@pages/PackageManipulation/components/ForwardDialog';
import { usePacketEdits } from '@pages/PackageManipulation/hooks/usePacketEdits';
import { usePacketPreview } from '@pages/PackageManipulation/hooks/usePacketPreview';
import { useSaveCapture } from '@pages/PackageManipulation/hooks/useSaveCapture';
import { PAGE_SIZE, PROTOCOL_LAYER } from '@pages/PackageManipulation/layers';

import './ManipulationWorkspace.css';

/**
 * Componente que renderiza el área de trabajo de una captura: un resumen
 * de la captura, la lista paginada de sus paquetes y el editor del
 * paquete elegido, por capas.
 *
 * Al cambiar de página se elige el primer paquete de la nueva página. La
 * pestaña de capa elegida se conserva al pasar de un paquete a otro, y
 * los cambios de cada paquete se conservan al cambiar de paquete o de
 * página (se pierden al cambiar de captura).
 *
 * «Guardar cambios» crea un PCAP derivado con los cambios de todos los
 * paquetes; al lograrlo, los cambios se quitan de esta vista (ya están
 * en el derivado) y se ofrece abrir el derivado. «Descargar PCAP» baja
 * el archivo guardado de la captura abierta; si hay cambios sin guardar,
 * avisa que no van incluidos. «Reenviar a GNS3» abre la ventana del
 * reenvío; mientras uno corre, el botón muestra su avance. Mientras haya cambios
 * sin guardar, el navegador pide confirmación antes de cerrar o recargar
 * la página.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.captureId - ID de la captura en MongoDB.
 * @param {function} props.onOpenFilter - Abre el filtro de capturas.
 * @param {function} props.onOpenCapture - Recibe el ID de una captura para abrirla.
 * @param {function} props.onDirtyChange - Recibe `true` si hay cambios sin guardar.
 * @returns {React.JSX.Element}
 */
function ManipulationWorkspace({ captureId, onOpenFilter, onOpenCapture, onDirtyChange }) {
    const [offset, setOffset] = useState(0);
    const [selectedNumber, setSelectedNumber] = useState(1);
    const [activeLayer, setActiveLayer] = useState(null);

    const baseUrl = `/api/manipulation/captures/${encodeURIComponent(captureId)}`;
    const list = useApiGet(`${baseUrl}/packets?offset=${offset}&limit=${PAGE_SIZE}`);
    const page = list.data ?? list.previousData;

    // una captura sin paquetes no tiene nada que pedir
    const isEmpty = page?.total === 0;
    const detail = useApiGet(isEmpty ? null : `${baseUrl}/packets/${selectedNumber}`);
    const shownPacket = detail.data ?? detail.previousData;

    // los cambios y la vista previa son del paquete que se ve
    const shownNumber = shownPacket?.number ?? null;
    const edits = usePacketEdits();
    const changes = edits.changesOf(shownNumber);
    const preview = usePacketPreview(baseUrl, shownNumber, changes);

    // un paquete restablecido deja de contar como inválido
    const invalidNumbers = new Set(
        [...preview.invalidNumbers].filter((number) => edits.editedNumbers.has(number)),
    );

    const saving = useSaveCapture(baseUrl);
    const isDirty = edits.editedNumbers.size > 0;

    const downloading = useDownloadCapture(baseUrl);
    // el aviso de «cambios no incluidos» solo vale mientras haya cambios
    const [downloadedDirty, setDownloadedDirty] = useState(false);
    const showsDownloadNote = downloadedDirty && isDirty;

    const forwarding = useForwardJob();
    const [isForwardOpen, setIsForwardOpen] = useState(false);
    const forwardLabel = forwarding.isActive
        ? `Reenviando… ${forwarding.job.sent}/${forwarding.job.total}`
        : 'Reenviar a GNS3';

    // la vista avisa a la página para confirmar antes de cambiar de captura
    useEffect(() => {
        onDirtyChange(isDirty);
        return () => onDirtyChange(false);
    }, [isDirty, onDirtyChange]);

    // al cerrar o recargar la pestaña con cambios, el navegador pide confirmación
    useEffect(() => {
        if (!isDirty) return undefined;
        const warn = (event) => event.preventDefault();
        window.addEventListener('beforeunload', warn);
        return () => window.removeEventListener('beforeunload', warn);
    }, [isDirty]);

    if (list.error && !page) {
        return (
            <ManipulationNotice
                title='No se pudo abrir la captura'
                message={list.error}
                isError
                onOpenFilter={onOpenFilter}
            />
        );
    }

    if (!page) {
        return <p className='manipulation-workspace__loading'>Cargando la captura…</p>;
    }

    if (isEmpty) {
        return (
            <ManipulationNotice
                title='La captura no tiene paquetes'
                message='No hay nada que manipular en esta captura; elige otra.'
                onOpenFilter={onOpenFilter}
            />
        );
    }

    const protocolInfo = PROTOCOLS.find((item) => item.id === page.protocol);

    const changePage = (newOffset) => {
        setOffset(newOffset);
        setSelectedNumber(newOffset + 1);
    };

    // muestra un paquete de cualquier página (p. ej. uno con errores)
    const goToPacket = (number) => {
        setOffset(Math.floor((number - 1) / PAGE_SIZE) * PAGE_SIZE);
        setSelectedNumber(number);
    };

    const saveChanges = async () => {
        const { ok, invalidNumbers: rejected } = await saving.save(edits.toSaveEdits());
        if (ok) edits.clearAll();
        else preview.markInvalid(rejected);
    };

    const discardChanges = () => {
        const count = edits.editedNumbers.size;
        const question = count === 1
            ? '¿Descartar los cambios del paquete modificado?'
            : `¿Descartar los cambios de los ${count} paquetes modificados?`;
        if (!window.confirm(question)) return;
        edits.clearAll();
        saving.dismiss();
    };

    const downloadCapture = async () => {
        const ok = await downloading.download(page.filename);
        setDownloadedDirty(ok && isDirty);
    };

    const sortedNumbers = (numbers) => [...numbers].sort((a, b) => a - b);

    // el error del último guardado deja de valer en cuanto el usuario edita
    const clearSaveError = () => {
        if (saving.error) saving.dismiss();
    };

    return (
        <div className='manipulation-workspace'>
            <div className='manipulation-workspace__summary'>
                <span className='manipulation-workspace__protocol'>
                    {protocolInfo && <img src={protocolInfo.icon} alt='' width={24} height={24} />}
                    {page.protocol.toUpperCase()}
                </span>
                <span className='manipulation-workspace__filename' title={page.filename}>
                    <FontAwesomeIcon icon={faFileLines} />
                    {/* en su propio span: los «…» no funcionan en un contenedor flex */}
                    <span className='manipulation-workspace__filename-text'>{page.filename}</span>
                </span>
                <span className='manipulation-workspace__count'>
                    <FontAwesomeIcon icon={faBoxesStacked} />
                    {page.total} {page.total === 1 ? 'paquete' : 'paquetes'}
                </span>
                <div className='manipulation-workspace__download'>
                    <Button
                        buttonText={downloading.isDownloading ? 'Descargando…' : 'Descargar PCAP'}
                        rol='download_capture'
                        position='before'
                        background_color='elevated'
                        onClick={downloadCapture}
                        disable={downloading.isDownloading}
                    />
                    <Button
                        buttonText={forwardLabel}
                        rol='forward_capture'
                        position='before'
                        background_color='elevated'
                        onClick={() => setIsForwardOpen(true)}
                    />
                </div>
            </div>
            {isForwardOpen && (
                <ForwardDialog
                    captureId={captureId}
                    total={page.total}
                    isDirty={isDirty}
                    forwarding={forwarding}
                    onClose={() => setIsForwardOpen(false)}
                />
            )}
            {downloading.error && (
                <p className='manipulation-workspace__notice manipulation-workspace__notice--error' role='alert'>
                    No se pudo descargar la captura: {downloading.error}
                </p>
            )}
            {showsDownloadNote && (
                <p className='manipulation-workspace__notice' role='status'>
                    Se descargó la captura guardada: tus cambios sin guardar no van incluidos.
                    Para incluirlos, presiona «Guardar cambios» y descarga la captura nueva.
                </p>
            )}
            {saving.derived && (
                <SaveResult
                    derived={saving.derived}
                    onOpen={() => onOpenCapture(saving.derived.id)}
                    onDismiss={saving.dismiss}
                />
            )}
            {isDirty && (
                <SaveBar
                    editedNumbers={sortedNumbers(edits.editedNumbers)}
                    invalidNumbers={sortedNumbers(invalidNumbers)}
                    isSaving={saving.isSaving}
                    error={saving.error}
                    onSave={saveChanges}
                    onDiscard={discardChanges}
                    onGoToPacket={goToPacket}
                />
            )}
            <div className='manipulation-workspace__grid'>
                <PacketList
                    page={page}
                    isLoading={list.isLoading}
                    error={list.error}
                    selectedNumber={selectedNumber}
                    onSelect={setSelectedNumber}
                    onPageChange={changePage}
                    editedNumbers={edits.editedNumbers}
                    invalidNumbers={invalidNumbers}
                />
                <PacketEditor
                    packet={shownPacket}
                    isLoading={detail.isLoading}
                    error={detail.error}
                    activeLayer={activeLayer ?? PROTOCOL_LAYER[page.protocol] ?? 'link'}
                    onLayerChange={setActiveLayer}
                    changes={changes}
                    preview={preview}
                    onFieldChange={(change) => {
                        clearSaveError();
                        edits.setChange(shownNumber, change);
                    }}
                    onFieldRemove={(header, field) => {
                        clearSaveError();
                        edits.removeChange(shownNumber, header, field);
                    }}
                    onOptionAdd={(owner, kind) => {
                        clearSaveError();
                        edits.addOption(shownNumber, owner, kind);
                    }}
                    onOptionRemove={(header) => {
                        clearSaveError();
                        edits.removeOption(shownNumber, header);
                    }}
                    onOptionRestore={(header) => {
                        clearSaveError();
                        edits.restoreOption(shownNumber, header);
                    }}
                    onReset={() => {
                        clearSaveError();
                        edits.resetPacket(shownNumber);
                    }}
                />
            </div>
        </div>
    );
}

ManipulationWorkspace.propTypes = {
    /** ID de la captura en MongoDB */
    captureId: PropTypes.string.isRequired,

    /** Abre el filtro de capturas */
    onOpenFilter: PropTypes.func.isRequired,

    /** Recibe el ID de una captura para abrirla */
    onOpenCapture: PropTypes.func.isRequired,

    /** Recibe `true` si hay cambios sin guardar */
    onDirtyChange: PropTypes.func.isRequired,
};

export default ManipulationWorkspace;
