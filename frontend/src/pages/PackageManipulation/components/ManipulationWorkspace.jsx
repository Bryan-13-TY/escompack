import { useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBoxesStacked, faFileLines } from '@fortawesome/free-solid-svg-icons';

import { PROTOCOLS } from '@constants';
import PacketList from '@pages/PackageManipulation/components/PacketList';
import { PacketEditor } from '@pages/PackageManipulation/components/PacketEditor';
import ManipulationNotice from '@pages/PackageManipulation/components/ManipulationNotice';
import { useApiGet } from '@pages/PackageManipulation/hooks/useApiGet';
import { usePacketEdits } from '@pages/PackageManipulation/hooks/usePacketEdits';
import { usePacketPreview } from '@pages/PackageManipulation/hooks/usePacketPreview';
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
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.captureId - ID de la captura en MongoDB.
 * @param {function} props.onOpenFilter - Abre el filtro de capturas.
 * @returns {React.JSX.Element}
 */
function ManipulationWorkspace({ captureId, onOpenFilter }) {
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

    return (
        <div className='manipulation-workspace'>
            <div className='manipulation-workspace__summary'>
                <span className='manipulation-workspace__protocol'>
                    {protocolInfo && <img src={protocolInfo.icon} alt='' width={24} height={24} />}
                    {page.protocol.toUpperCase()}
                </span>
                <span className='manipulation-workspace__filename' title={page.filename}>
                    <FontAwesomeIcon icon={faFileLines} />
                    {page.filename}
                </span>
                <span className='manipulation-workspace__count'>
                    <FontAwesomeIcon icon={faBoxesStacked} />
                    {page.total} {page.total === 1 ? 'paquete' : 'paquetes'}
                </span>
            </div>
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
                    onFieldChange={(change) => edits.setChange(shownNumber, change)}
                    onFieldRemove={(header, field) => edits.removeChange(shownNumber, header, field)}
                    onReset={() => edits.resetPacket(shownNumber)}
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
};

export default ManipulationWorkspace;
