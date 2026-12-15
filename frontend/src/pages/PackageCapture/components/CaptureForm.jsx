import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faGear, faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import { PROTOCOLS } from '@constants';
import Button from '@components/Button';
import ProtocolInput from '@components/ProtocolInput';
import CapturePanel from '@pages/PackageCapture/components/CapturePanel';
import TopologySelector from '@pages/PackageCapture/components/TopologySelector';

import './CaptureForm.css';

/**
 * Componente que renderiza el formulario para la captura de paquetes
 * de red.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onSubmit - Función que se ejecuta al enviar el formulario.
 * @param {function} props.onStop - Función callback que se ejecuta al hacer clic en el botón de detener la captura.
 * @param {boolean} props.isCapturing - Indica si la captura esta en proceso o ha terminado.
 * @param {string} props.protocolSelected - Protocolo seleccionado en el formulario.
 * @param {function} props.setProtocolSelected - Función callback que se ejecuta el seleccionar el protocolo.
 * @param {string|null} props.error - Mensaje de error de la captura, si lo hay.
 * @param {Object} props.topology - Valor devuelto por `useTopology()`.
 * @returns {React.JSX.Element}
 */
function CaptureForm({
    onSubmit,
    onStop,
    isCapturing,
    protocolSelected,
    setProtocolSelected,
    error = null,
    topology,
}) {
    return (
        <CapturePanel title='Configuración' icon={faGear}>
            <form className='capture-form' onSubmit={onSubmit}>
                <TopologySelector topology={topology} disabled={isCapturing} />
                <fieldset className='capture-form__protocol' data-tour='capture-protocol'>
                    <legend>Protocolo objetivo</legend>
                    <div className='capture-form__protocol-grid'>
                        {PROTOCOLS.map((protocol_input) => (
                            <ProtocolInput
                                key={protocol_input.id}
                                id={protocol_input.id}
                                icon={protocol_input.icon}
                                label={protocol_input.label}
                                isSelected={protocolSelected === protocol_input.id}
                                onSelect={setProtocolSelected}
                            />
                        ))}
                    </div>
                </fieldset>
                <div className='capture-form__packets'>
                    <div className='capture-form__field' data-tour='capture-packets'>
                        <label htmlFor='input-packets-number'>Número de paquetes a capturar</label>
                        <input type='number' name='input-packets-number' id='input-packets-number' min={5} max={100} required/>
                    </div>
                    <div className='capture-form__actions' data-tour='capture-actions'>
                        <Button
                            buttonText='Empezar captura'
                            type='submit'
                            rol='start_capture'
                            position='before'
                            disable={isCapturing || !topology.canCapture}
                            background_color='elevated'
                        />
                        <Button
                            buttonText='Detener captura'
                            rol='stop_capture'
                            position='before'
                            onClick={onStop}
                            disable={!isCapturing}
                            background_color='elevated'
                        />
                    </div>
                </div>
                {error && (
                    <div className='capture-form__error' role='alert'>
                        <FontAwesomeIcon icon={faTriangleExclamation} size='xl' />
                        <p>{error}</p>
                    </div>
                )}
            </form>
        </CapturePanel>
    );
}

CaptureForm.propTypes = {
    /** Función que se ejecuta al enviar el formulario */
    onSubmit: PropTypes.func.isRequired,

    /** Función callback que se ejecuta al hacer clic en el botón de detener la captura */
    onStop: PropTypes.func.isRequired,

    /** Indica si la captura esta en proceso o ha terminado */
    isCapturing: PropTypes.bool.isRequired,

    /** Protocolo seleccionado en el formulario */
    protocolSelected: PropTypes.string.isRequired,

    /** Función callback que se ejecuta al seleccionar el protocolo */
    setProtocolSelected: PropTypes.func.isRequired,

    /** Mensaje de error de la captura, si lo hay */
    error: PropTypes.string,

    /** Proyecto y enlace de GNS3 elegidos, de `useTopology()` */
    topology: PropTypes.shape({
        canCapture: PropTypes.bool.isRequired,
    }).isRequired,
};

export default CaptureForm;
