import PropTypes from 'prop-types';

import CommandBlock from '@components/CommandBlock';

import './DeviceConfigs.css';

const KIND_LABELS = {
    router: 'configuración inicial de IOS',
    pc: 'script de inicio de la VPCS',
};

/**
 * Componente que muestra la configuración que se cargará en cada equipo:
 * la *startup-config* de cada router y el script de cada VPCS. Sirve para
 * aprender qué comandos produce cada línea del lenguaje, y se puede copiar.
 *
 * Solo hay configuraciones si la topología no tiene errores.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object[]} props.devices - Equipos del análisis.
 * @returns {React.JSX.Element|null}
 */
function DeviceConfigs({ devices }) {
    const configured = devices.filter((device) => device.config);
    if (configured.length === 0) return null;

    return (
        <div className='device-configs' data-tour='topology-configs'>
            {configured.map((device) => (
                <details key={device.name} className='device-configs__item'>
                    <summary className='device-configs__summary'>
                        <strong>{device.name}</strong>
                        <span>{KIND_LABELS[device.kind]}</span>
                    </summary>
                    <CommandBlock code={device.config.trimEnd()} label={device.name} />
                </details>
            ))}
        </div>
    );
}

DeviceConfigs.propTypes = {
    /** Equipos del análisis */
    devices: PropTypes.arrayOf(PropTypes.shape({
        name: PropTypes.string.isRequired,
        kind: PropTypes.string.isRequired,
        config: PropTypes.string,
    })).isRequired,
};

export default DeviceConfigs;
