import { useRef } from 'react';
import PropTypes from 'prop-types';

import { LAYERS } from '@pages/PackageManipulation/layers';

import './LayerTabs.css';

/**
 * Componente que renderiza las pestañas de las cuatro capas TCP/IP.
 *
 * Sigue el patrón de pestañas de WAI-ARIA (*tabs* con activación
 * automática): solo la pestaña activa entra en el orden de Tab, y las
 * flechas, Inicio y Fin mueven la selección entre pestañas. Cada pestaña
 * muestra cuántos encabezados tiene la capa; una capa vacía se atenúa,
 * pero se puede abrir. Una capa con errores o advertencias lleva un punto
 * de su color, para que se note aunque su pestaña no esté abierta.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Array} props.layers - Capas del paquete (`name`, `headers`).
 * @param {string} props.activeLayer - Capa de la pestaña abierta.
 * @param {function} props.onLayerChange - Recibe el nombre de la capa elegida.
 * @param {string} props.panelId - ID del panel que controlan las pestañas.
 * @param {Object} [props.severities] - Gravedad más alta por capa (`error` o `warning`).
 * @returns {React.JSX.Element}
 */
function LayerTabs({ layers, activeLayer, onLayerChange, panelId, severities = {} }) {
    const tabRefs = useRef([]);

    const headerCount = (name) =>
        layers.find((layer) => layer.name === name)?.headers.length ?? 0;

    const handleKeyDown = (event) => {
        const current = LAYERS.findIndex((layer) => layer.name === activeLayer);
        const moves = {
            ArrowRight: (current + 1) % LAYERS.length,
            ArrowLeft: (current - 1 + LAYERS.length) % LAYERS.length,
            Home: 0,
            End: LAYERS.length - 1,
        };
        if (!(event.key in moves)) return;

        event.preventDefault();
        const next = moves[event.key];
        onLayerChange(LAYERS[next].name);
        tabRefs.current[next]?.focus();
    };

    return (
        <div className='layer-tabs' role='tablist' data-tour='manipulation-layers' aria-label='Capas del paquete' onKeyDown={handleKeyDown}>
            {LAYERS.map((layer, index) => {
                const isActive = layer.name === activeLayer;
                const count = headerCount(layer.name);
                const severity = severities[layer.name];
                return (
                    <button
                        key={layer.name}
                        ref={(element) => { tabRefs.current[index] = element; }}
                        type='button'
                        role='tab'
                        aria-selected={isActive}
                        aria-controls={panelId}
                        tabIndex={isActive ? 0 : -1}
                        className={[
                            'layer-tabs__tab',
                            isActive && 'layer-tabs__tab--active',
                            count === 0 && 'layer-tabs__tab--empty',
                        ].filter(Boolean).join(' ')}
                        onClick={() => onLayerChange(layer.name)}
                    >
                        {layer.label}
                        {severity && (
                            <span
                                className={`layer-tabs__dot layer-tabs__dot--${severity}`}
                                aria-label={severity === 'error' ? 'con errores' : 'con advertencias'}
                            />
                        )}
                        <span className='layer-tabs__count' aria-label={`${count} encabezados`}>{count}</span>
                    </button>
                );
            })}
        </div>
    );
}

LayerTabs.propTypes = {
    /** Capas del paquete */
    layers: PropTypes.arrayOf(PropTypes.shape({
        name: PropTypes.string.isRequired,
        headers: PropTypes.array.isRequired,
    })).isRequired,

    /** Capa de la pestaña abierta */
    activeLayer: PropTypes.string.isRequired,

    /** Recibe el nombre de la capa elegida */
    onLayerChange: PropTypes.func.isRequired,

    /** ID del panel que controlan las pestañas */
    panelId: PropTypes.string.isRequired,

    /** Gravedad más alta por capa */
    severities: PropTypes.objectOf(PropTypes.oneOf(['error', 'warning'])),
};

export default LayerTabs;
