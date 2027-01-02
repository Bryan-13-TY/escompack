import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faDownload } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import { TOPOLOGY_TEMPLATES } from '@pages/TopologyBuilder/templates';
import { ROUTER_IMAGE_URL } from '@pages/TopologyBuilder/requirements';

import './TopologyHeader.css';

/**
 * Tamaño de un archivo en MB, con un decimal.
 *
 * @param {number} bytes - Tamaño en bytes.
 * @returns {string}
 */
function formatMegabytes(bytes) {
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/**
 * Botón «Router c7200» que descarga la imagen de IOS del router.
 *
 * GNS3 no trae el c7200: con esta imagen el usuario crea su plantilla.
 * Queda disponible aunque GNS3 ya lo tenga, por si se pierde la imagen.
 * Si la instalación no trae la imagen, se muestra deshabilitado.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {{filename: string, size: number}|null} props.image - Imagen disponible.
 * @returns {React.JSX.Element}
 */
function RouterImageLink({ image }) {
    const content = (
        <>
            <FontAwesomeIcon icon={faDownload} />
            Router c7200
        </>
    );
    if (!image) {
        return (
            <button
                type='button'
                className='topology-header__download'
                disabled
                title='Esta instalación no trae la imagen del router c7200.'
                data-tour='topology-router-image'>
                {content}
            </button>
        );
    }
    return (
        <a
            className='topology-header__download'
            href={ROUTER_IMAGE_URL}
            download={image.filename}
            title={`Descargar ${image.filename} (${formatMegabytes(image.size)})`}
            data-tour='topology-router-image'>
            {content}
        </a>
    );
}

RouterImageLink.propTypes = {
    image: PropTypes.shape({
        filename: PropTypes.string.isRequired,
        size: PropTypes.number.isRequired,
    }),
};

/**
 * Componente que renderiza el header de la vista de construcción de
 * topologías: título del módulo, descripción, selector de plantillas,
 * descarga del router c7200 y botón del recorrido guiado.
 *
 * El selector siempre muestra «Cargar una plantilla…»: elegir una llama a
 * `onLoadTemplate` y la vista decide si reemplaza el texto.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onLoadTemplate - Función callback que recibe la clave de la plantilla elegida.
 * @param {{filename: string, size: number}|null} [props.routerImage] - Imagen del c7200 de esta instalación.
 * @param {function} props.onStartTour - Función callback que inicia el recorrido guiado.
 * @param {boolean} [props.disableTour] - Deshabilita el botón del recorrido.
 * @returns {React.JSX.Element}
 */
function TopologyHeader({ onLoadTemplate, routerImage = null, onStartTour, disableTour = false }) {
    return (
        <header className='topology-header'>
            <div className='topology-header__text'>
                <h1 className='topology-header__title'>
                    Módulo de <span className='topology-header__title-accent'>Construcción de topologías</span>
                </h1>
                <p className='topology-header__summary'>
                    Describe tu topología en texto y créala en GNS3 ya cableada y configurada.
                </p>
            </div>
            <div className='topology-header__actions'>
                <label className='topology-header__templates'>
                    <span>Plantilla</span>
                    <select
                        value=''
                        onChange={(event) => onLoadTemplate(event.target.value)}
                        data-tour='topology-templates'>
                        <option value='' disabled>Cargar una plantilla…</option>
                        {TOPOLOGY_TEMPLATES.map((template) => (
                            <option key={template.key} value={template.key} title={template.description}>
                                {template.title}
                            </option>
                        ))}
                    </select>
                </label>
                <RouterImageLink image={routerImage} />
                <Button
                    buttonText='Recorrido guiado'
                    rol='guide'
                    onClick={onStartTour}
                    disable={disableTour}
                    background_color='elevated'
                />
            </div>
        </header>
    );
}

TopologyHeader.propTypes = {
    /** Función callback que recibe la clave de la plantilla elegida */
    onLoadTemplate: PropTypes.func.isRequired,

    /** Imagen del c7200 que ofrece esta instalación, o `null` */
    routerImage: PropTypes.shape({
        filename: PropTypes.string.isRequired,
        size: PropTypes.number.isRequired,
    }),

    /** Función callback que inicia el recorrido guiado */
    onStartTour: PropTypes.func.isRequired,

    /** Deshabilita el botón del recorrido */
    disableTour: PropTypes.bool,
};

export default TopologyHeader;
