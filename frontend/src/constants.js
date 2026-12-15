/*==================================.
| IMPORTAMOS LOS ICONOS FONTAWESOME |
`==================================*/

import {
    faCircleArrowRight,
    faCircleStop,
    faCirclePlay,
    faCircleArrowLeft,
    faFilter,
    faRotateLeft,
    faFilePen,
    faTruck,
    faGlobe,
    faFolderOpen,
    faLink,
    faSliders,
    faBoxArchive,
    faCircleQuestion,
} from '@fortawesome/free-solid-svg-icons';

/*========================================.
| IMPORTAMOS LOS ICONOS DE LOS PROTOCOLOS |
`========================================*/

import darkPimIcon from './assets/icons/icon-pim-dark.png'
import darkArpIcon from './assets/icons/icon-arp-dark.png';
import darkDvmrpIcon from './assets/icons/icon-dvmrp-dark.png';
import darkIcmpIcon from './assets/icons/icon-icmp-dark.png';
import darkIgmpIcon from './assets/icons/icon-igmp-dark.png';
import darkMsdpIcon from './assets/icons/icon-msdp-dark.png';
import darkTcpIcon from './assets/icons/icon-tcp-dark.png';
import darkUdpIcon from './assets/icons/icon-udp-dark.png';

/*=====================.
| EXPORTACIÓN DE TIPOS |
`=====================*/

/** @typedef {import('./constants.types').ProtocolInput} ProtocolInput */
/** @typedef {import('./constants.types').ProtocolCard} ProtocolCard */
/** @typedef {import('./constants.types').Developer} Developer */
/** @typedef {import('./constants.types').HowItWorksStep} HowItWorksStep */
/** @typedef {import('./constants.types').ButtonRoleConfig} ButtonRoleConfig */
/** @typedef {import('./constants.types').IconAnimationConfig} IconAnimationConfig */

/*===========.
| CONSTANTES |
`===========*/

/** Versión de la aplicación que se muestra en el footer. */
export const APP_VERSION = 'v2.4.2-stable';

/** Correo de contacto, también recibe los reportes de problemas. */
export const CONTACT_EMAIL = 'bgarciae1900@alumno.ipn.mx';

/** Secciones de la aplicación en las que se puede reportar un problema. */
export const REPORT_SECTIONS = [
    'Captura de paquetes',
    'Manipulación de paquetes',
    'Construcción de topologías',
    'Otro',
];

/**
 * Lista de protocolos que se pueden elegir en el formulario de
 * captura/filtro de paquetes.
 * @type {ProtocolInput[]}
 */
export const PROTOCOLS = [
    { id: 'arp', label: 'ARP', icon: darkArpIcon, },
    { id: 'icmp', label: 'ICMP', icon: darkIcmpIcon, },
    { id: 'igmp', label: 'IGMP', icon: darkIgmpIcon, },
    { id: 'dvmrp', label: 'DVMRP', icon: darkDvmrpIcon, },
    { id: 'pim', label: 'PIM', icon: darkPimIcon, },
    { id: 'msdp', label: 'MSDP', icon: darkMsdpIcon, },
    { id: 'tcp', label: 'TCP', icon: darkTcpIcon, },
    { id: 'udp', label: 'UDP', icon: darkUdpIcon, },
];

/**
 * Lista de protocolos soportados.
 * @type {ProtocolCard[]}
 */
export const PROTOCOL_CARDS = [
    {
        icon: darkArpIcon,
        acronym: 'ARP',
        rep: 'Address Resolution Protocol',
        description: 'Asocia direcciones IP con direcciones MAC.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkIcmpIcon,
        acronym: 'ICMP',
        rep: 'Internet Control Message Protocol',
        description: 'Se utiliza para diagnósticos y la notificación de errores.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkIgmpIcon,
        acronym: 'IGMP',
        rep: 'Internet Group Management Protocol',
        description: 'Gestiona las pertenencias a grupos de multidifusión IP.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkDvmrpIcon,
        acronym: 'DVMRP',
        rep: 'Distance Vector Multicast Routing Protocol',
        description: 'Protocolo de enrutamiento multidestino.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkPimIcon,
        acronym: 'PIM',
        rep: 'Protocol Independent Multicast',
        description: 'Familia de protocolos de enrutamiento multidifusión.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkMsdpIcon,
        acronym: 'MSDP',
        rep: 'Multicast Source Discovery Protocol',
        description: 'Conecta múltiples dominios PIM-SM.',
        layer: 'Transporte',
        layer_icon: faTruck,
    },
    {
        icon: darkTcpIcon,
        acronym: 'TCP',
        rep: 'Transmission Control Protocol',
        description: 'Entrega de datos fiable y ordenada.',
        layer: 'Internet',
        layer_icon: faGlobe,
    },
    {
        icon: darkUdpIcon,
        acronym: 'UDP',
        rep: 'User Datagram Protocol',
        description: 'Modelo de transmisión sin conexión.',
        layer: 'Internet',
        layer_icon: faGlobe,
    },
];

/**
 * Lista de desarrolladores de la aplicación.
 *
 * TODO: reemplazar los datos de ejemplo. Para agregar una foto, importar
 * la imagen desde assets y asignarla en `photo`. Si se omite una red
 * social, su icono no se muestra.
 * @type {Developer[]}
 */
export const DEVELOPERS = [
    {
        id: 'developer-1',
        photo: null,
        name: 'Nombre del desarrollador 1',
        role: 'Rol en el proyecto',
        description: 'Descripción breve: qué hizo en el proyecto, qué estudia y cuáles son sus intereses.',
        email: 'correo1@example.com',
        linkedin: 'https://www.linkedin.com/',
        github: 'https://github.com/',
    },
    {
        id: 'developer-2',
        photo: null,
        name: 'Nombre del desarrollador 2',
        role: 'Rol en el proyecto',
        description: 'Descripción breve: qué hizo en el proyecto, qué estudia y cuáles son sus intereses.',
        email: 'correo2@example.com',
        linkedin: 'https://www.linkedin.com/',
        github: 'https://github.com/',
    },
];

/**
 * Pasos para realizar una captura que se muestran en la sección
 * "¿Cómo funciona?" de la vista principal.
 * @type {HowItWorksStep[]}
 */
export const CAPTURE_STEPS = [
    {
        id: 'capture-project',
        icon: faFolderOpen,
        title: 'Elige el proyecto',
        description: 'Selecciona tu proyecto de GNS3 con sus nodos encendidos. Si está cerrado, ábrelo con el botón "Abrir proyecto".',
    },
    {
        id: 'capture-link',
        icon: faLink,
        title: 'Elige el enlace',
        description: 'Selecciona el enlace entre dos nodos donde quieres escuchar el tráfico. Si un enlace no está disponible, se indica el motivo.',
    },
    {
        id: 'capture-protocol',
        icon: faSliders,
        title: 'Configura la captura',
        description: 'Marca el protocolo que te interesa e indica cuántos paquetes capturar, de 5 a 100.',
    },
    {
        id: 'capture-start',
        icon: faCirclePlay,
        title: 'Inicia la captura',
        description: 'Presiona "Empezar captura" y observa los paquetes llegar en tiempo real. Puedes detenerla cuando quieras.',
    },
    {
        id: 'capture-saved',
        icon: faBoxArchive,
        title: 'Consulta tu captura',
        description: 'Al terminar, la captura se guarda en formato .pcap y la encuentras en la vista de manipulación.',
    },
];

/**
 * Diccionario de estilos para los roles del botón.
 * @type {ButtonRoleConfig}
 */
export const ROLE_CONFIGS = {
    link: {
        className: '',
        icon: faCircleArrowRight,
    },
    back: {
        className: '',
        icon: faCircleArrowLeft,
    },
    stop_capture: {
        className: 'custom-btn__icon--stop-capture',
        icon: faCircleStop,
    },
    start_capture: {
        className: 'custom-btn__icon--start-capture',
        icon: faCirclePlay,
    },
    apply_filter: {
        className: '',
        icon: faFilter,
    },
    reset_filter: {
        className: '',
        icon: faRotateLeft,
    },
    load_capture: {
        className: '',
        icon: faFilePen,
    },
    guide: {
        className: '',
        icon: faCircleQuestion,
    },
};

export const BACKGROUND = {
    chrome: {
        className: 'custom-btn--bg-chrome',
    },
    base: {
        className: 'custom-btn--bg-base',
    },
    surface: {
        className: 'custom-btn--bg-surface',
    },
    elevated: {
        className: 'custom-btn--bg-elevated',
    },
    highlight: {
        className: 'custom-btn--bg-highlight',
    },
}

/**
 * Diccionario de animaciones del icono del botón.
 * @type {IconAnimationConfig}
 */
export const ANIMATION_CONFIGS = {
    none: {
        className: '',
        direction: '',
    },
    right: {
        className: 'custom-btn__icon--animated',
        direction: 'custom-btn__icon--move-right',
    },
    left: {
        className: 'custom-btn__icon--animated',
        direction: 'custom-btn__icon--move-left',
    }
};
