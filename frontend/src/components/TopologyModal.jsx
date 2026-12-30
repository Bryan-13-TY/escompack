import { useId, useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import { CAPTURE_TOPOLOGIES } from '@constants';
import Button from '@components/Button';
import CommandBlock from '@components/CommandBlock';
import TopologyDiagram from '@components/TopologyDiagram';
import ModalCloseButton from '@components/ModalCloseButton';
import { useModalBehavior } from '@/hooks/useModalBehavior';
import { findTemplate } from '@pages/TopologyBuilder/templates';
import { loadTemplateAsDraft } from '@pages/TopologyBuilder/draft';

import './TopologyModal.css';

/**
 * Componente que renderiza la ventana con la topología de ejemplo para
 * capturar un protocolo: el diagrama, la configuración de los equipos
 * y el comando que genera el tráfico.
 *
 * Si la topología existe como plantilla del constructor (misma clave en
 * `CAPTURE_TOPOLOGIES` y en `TOPOLOGY_TEMPLATES`), el paso 1 muestra
 * también su código de ESCOMPack y «Crear con ESCOMPack», que la deja
 * como borrador del editor y abre Construir topología.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.protocol - Protocolo de `PROTOCOL_CARDS`.
 * @param {function} props.onClose - Función callback que cierra la ventana.
 * @returns {React.JSX.Element}
 */
function TopologyModal({ protocol, onClose }) {
    const navigate = useNavigate();
    const titleId = useId();
    const { dialogRef, initialFocusRef } = useModalBehavior(onClose);
    const [activeNode, setActiveNode] = useState(0);

    const { capture } = protocol;
    const topology = CAPTURE_TOPOLOGIES[capture.topology];
    const node = topology.nodes[activeNode];
    const template = findTemplate(capture.topology);

    const goToCapture = () => {
        onClose();
        navigate('/capture');
    };

    const createWithEscompack = () => {
        // si el usuario no quiere reemplazar su propio texto, se queda aquí
        if (!loadTemplateAsDraft(template.key)) return;
        onClose();
        navigate('/topology');
    };

    return createPortal(
        <div
            className='topology-modal'
            onMouseDown={(event) => {
                if (event.target === event.currentTarget) onClose();
            }}
        >
            <div
                ref={dialogRef}
                className='topology-modal__dialog'
                role='dialog'
                aria-modal='true'
                aria-labelledby={titleId}
            >
                <header className='topology-modal__header'>
                    <img src={protocol.icon} alt='' width={40} height={40} />
                    <div className='topology-modal__heading'>
                        <h2 id={titleId}>Topología para capturar {protocol.acronym}</h2>
                        <p>{topology.title}</p>
                    </div>
                    <ModalCloseButton ref={initialFocusRef} onClick={onClose} />
                </header>

                <div className='topology-modal__body'>
                    <TopologyDiagram nodes={topology.nodes} />

                    <ol className='topology-modal__steps'>
                        <li className='topology-modal__step'>
                            <h3>Arma la topología</h3>
                            <p>{topology.setup}</p>
                            {template && (
                                <div className='topology-modal__escompack'>
                                    <p>
                                        O créala con ESCOMPack, ya cableada y configurada
                                        (incluye el paso 2):
                                    </p>
                                    <CommandBlock code={template.text.trimEnd()} label='ESCOMPack' />
                                    <Button
                                        buttonText='Crear con ESCOMPack'
                                        rol='deploy_topology'
                                        position='before'
                                        onClick={createWithEscompack}
                                        background_color='elevated'
                                    />
                                </div>
                            )}
                        </li>

                        <li className='topology-modal__step'>
                            <h3>Configura los equipos</h3>
                            <div className='topology-modal__tabs' role='tablist' aria-label='Equipos'>
                                {topology.nodes.map((item, index) => (
                                    <button
                                        key={item.name}
                                        type='button'
                                        role='tab'
                                        id={`${titleId}-tab-${index}`}
                                        aria-selected={index === activeNode}
                                        aria-controls={`${titleId}-panel`}
                                        className='topology-modal__tab'
                                        onClick={() => setActiveNode(index)}
                                    >
                                        {item.name}
                                    </button>
                                ))}
                            </div>
                            <div
                                role='tabpanel'
                                id={`${titleId}-panel`}
                                aria-labelledby={`${titleId}-tab-${activeNode}`}
                            >
                                <CommandBlock code={node.config} label={node.name} />
                            </div>
                            {topology.verify && (
                                <>
                                    <p>Antes de capturar, comprueba la configuración:</p>
                                    <CommandBlock code={topology.verify.command} label={topology.verify.device} />
                                    <p>{topology.verify.note}</p>
                                </>
                            )}
                        </li>

                        <li className='topology-modal__step'>
                            <h3>Genera el tráfico durante la captura</h3>
                            {capture.warning && (
                                <p className='topology-modal__warning'>
                                    <FontAwesomeIcon icon={faTriangleExclamation} />
                                    <span>{capture.warning}</span>
                                </p>
                            )}
                            {capture.command && (
                                <CommandBlock code={capture.command} label={capture.device} />
                            )}
                            <p>{capture.note}</p>
                        </li>
                    </ol>
                </div>

                <footer className='topology-modal__footer'>
                    <Button
                        buttonText='Ir a capturar'
                        rol='start_capture'
                        animation='right'
                        onClick={goToCapture}
                        background_color='elevated'
                    />
                </footer>
            </div>
        </div>,
        document.body,
    );
}

TopologyModal.propTypes = {
    /** Protocolo de `PROTOCOL_CARDS` */
    protocol: PropTypes.shape({
        icon: PropTypes.oneOfType([PropTypes.object, PropTypes.string]).isRequired,
        acronym: PropTypes.string.isRequired,
        capture: PropTypes.shape({
            topology: PropTypes.string.isRequired,
            device: PropTypes.string,
            command: PropTypes.string,
            note: PropTypes.string.isRequired,
            warning: PropTypes.string,
        }).isRequired,
    }).isRequired,

    /** Función callback que cierra la ventana */
    onClose: PropTypes.func.isRequired,
};

export default TopologyModal;
