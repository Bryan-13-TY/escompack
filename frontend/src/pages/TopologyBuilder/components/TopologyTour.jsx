import PropTypes from 'prop-types';
import { Joyride } from 'react-joyride';

import TourTooltip from '@components/TourTooltip';
import { TOUR_LOCALE, TOUR_OPTIONS } from '@/utils/tourConfig';

/** Pasos del recorrido, en el orden en que se arma una topología. */
const TOUR_STEPS = [
    {
        target: 'body',
        placement: 'center',
        title: 'Bienvenido a la construcción de topologías',
        content: 'Describe tu topología en texto y ESCOMPack la crea en GNS3, ya cableada y configurada. Te mostramos cada parte de la vista.',
    },
    {
        target: '[data-tour="topology-templates"]',
        title: 'Empieza con una plantilla',
        content: 'Hay cinco topologías listas: úsalas tal cual o como punto de partida para aprender el lenguaje. Si ya escribiste algo, se te pregunta antes de reemplazarlo.',
    },
    {
        target: '[data-tour="topology-router-image"]',
        title: 'Descarga el router c7200',
        content: 'GNS3 no trae el router c7200 que usan las topologías. Descarga aquí su imagen y agrégala en GNS3 (Edit > Preferences > Dynamips > IOS routers) con el nombre c7200. Mientras falte, cada topología con routers muestra un error en Problemas, que se quita solo al agregarlo. El botón sigue aquí por si pierdes la imagen.',
    },
    {
        target: '[data-tour="topology-editor"]',
        title: 'Escribe la topología',
        content: 'Una instrucción por línea y en cualquier orden: equipos, enlaces, direcciones IP y protocolos. El número de una línea con problemas se colorea según su gravedad. El texto se guarda en el navegador.',
    },
    {
        target: '[data-tour="topology-help"]',
        title: 'Consulta el lenguaje',
        content: 'Ábrelo para ver todas las instrucciones con ejemplos, y los equipos y puertos que puedes usar.',
    },
    {
        target: '[data-tour="topology-issues"]',
        title: 'Revisa los problemas',
        content: 'Mientras escribes, aquí aparecen los errores, las advertencias y la información de cada línea. Haz clic en uno para ir a su línea. A una PC sin IP se le sugiere una libre de la red de su segmento; si nadie en el segmento tiene IP todavía, se le propone una red nueva.',
    },
    {
        target: '[data-tour="topology-preview"]',
        placement: 'left',
        title: 'Mira el diagrama',
        content: 'Así quedarán los equipos en GNS3. Haz clic en uno para ir a su línea. "Ampliar" (o un clic en el fondo) abre una ventana para acomodar los equipos, acercar el dibujo y mostrar las IP; lo que guardes ahí se usa al crear la topología.',
    },
    {
        target: '[data-tour="topology-deploy"]',
        placement: 'left',
        title: 'Créala en GNS3',
        content: 'Sin errores, crea la topología en un proyecto nuevo, sin tocar los que ya tienes. Puedes arrancar los nodos al terminar e ir directo a Captura con el proyecto elegido.',
    },
    {
        target: '[data-tour="topology-configs"]',
        placement: 'left',
        title: 'La configuración de cada equipo',
        content: 'Lo que se carga en cada router y en cada PC. Te sirve para estudiar los comandos o repetirlos a mano en GNS3.',
    },
];

// la configuración solo se muestra sin errores; sin ella, el recorrido acaba en «Crear en GNS3»
const STEPS_WITHOUT_CONFIGS = TOUR_STEPS.filter((step) => step.target !== '[data-tour="topology-configs"]');

/**
 * Componente que renderiza el recorrido guiado de la vista de
 * construcción de topologías.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {boolean} props.run - Indica si el recorrido se está mostrando.
 * @param {boolean} props.showsConfigs - Si está el panel «Configuración de cada equipo».
 * @param {function} props.onEvent - Función callback que recibe los eventos del recorrido.
 * @returns {React.JSX.Element}
 */
function TopologyTour({ run, showsConfigs, onEvent }) {
    return (
        <Joyride
            steps={showsConfigs ? TOUR_STEPS : STEPS_WITHOUT_CONFIGS}
            run={run}
            continuous
            scrollToFirstStep
            onEvent={onEvent}
            tooltipComponent={TourTooltip}
            options={TOUR_OPTIONS}
            locale={TOUR_LOCALE}
        />
    );
}

TopologyTour.propTypes = {
    /** Indica si el recorrido se está mostrando */
    run: PropTypes.bool.isRequired,

    /** Si está el panel «Configuración de cada equipo» */
    showsConfigs: PropTypes.bool.isRequired,

    /** Función callback que recibe los eventos del recorrido */
    onEvent: PropTypes.func.isRequired,
};

export default TopologyTour;
