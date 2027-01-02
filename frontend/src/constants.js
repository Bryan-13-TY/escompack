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
    faEthernet,
    faLaptopCode,
    faCircleQuestion,
    faFloppyDisk,
    faDownload,
    faTrashCan,
    faPaperPlane,
    faDiagramProject,
} from '@fortawesome/free-solid-svg-icons';

/*========================================.
| IMPORTAMOS LOS ICONOS DE LOS PROTOCOLOS |
`========================================*/

import darkPimIcon from '@assets/icons/icon-pim-dark.png'
import darkArpIcon from '@assets/icons/icon-arp-dark.png';
import darkDvmrpIcon from '@assets/icons/icon-dvmrp-dark.png';
import darkIcmpIcon from '@assets/icons/icon-icmp-dark.png';
import darkIgmpIcon from '@assets/icons/icon-igmp-dark.png';
import darkMsdpIcon from '@assets/icons/icon-msdp-dark.png';
import darkTcpIcon from '@assets/icons/icon-tcp-dark.png';
import darkUdpIcon from '@assets/icons/icon-udp-dark.png';

/*============================================.
| IMPORTAMOS LAS FOTOS DE LOS DESARROLLADORES |
`============================================*/

import bryan_profile from '@assets/others/bryan_developer_image.jpg';
import angel_profile from '@assets/others/angel_developer_image.jpg';

/*=====================.
| EXPORTACIÓN DE TIPOS |
`=====================*/

/** @typedef {import('./constants.types').ProtocolInput} ProtocolInput */
/** @typedef {import('./constants.types').ProtocolCard} ProtocolCard */
/** @typedef {import('./constants.types').CaptureTopology} CaptureTopology */
/** @typedef {import('./constants.types').Developer} Developer */
/** @typedef {import('./constants.types').ButtonRoleConfig} ButtonRoleConfig */
/** @typedef {import('./constants.types').IconAnimationConfig} IconAnimationConfig */

/*===========.
| CONSTANTES |
`===========*/

/** Versión de la aplicación que se muestra en el footer. */
export const APP_VERSION = 'v1.0.0-stable';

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
        layer: 'Enlace',
        layer_icon: faEthernet,
        capture: {
            topology: 'vpcs',
            device: 'PC1',
            command: 'ping 192.168.1.50 -c 5',
            note: 'Como la IP no existe, PC1 repite la pregunta ARP "¿quién tiene 192.168.1.50?".',
        },
    },
    {
        icon: darkIcmpIcon,
        acronym: 'ICMP',
        rep: 'Internet Control Message Protocol',
        description: 'Se utiliza para diagnósticos y la notificación de errores.',
        layer: 'Internet',
        layer_icon: faGlobe,
        capture: {
            topology: 'vpcs',
            device: 'PC1',
            command: 'ping 192.168.1.2',
            note: 'PC1 manda solicitudes de eco y PC2 las responde.',
        },
    },
    {
        icon: darkIgmpIcon,
        acronym: 'IGMP',
        rep: 'Internet Group Management Protocol',
        description: 'Gestiona las pertenencias a grupos de multidifusión IP.',
        layer: 'Internet',
        layer_icon: faGlobe,
        capture: {
            topology: 'routers',
            device: null,
            command: null,
            note: 'No hace falta ejecutar nada: cada 10 segundos un router pregunta por los grupos y R2 responde por 239.1.1.1. Reunir 10 paquetes tarda alrededor de un minuto.',
        },
    },
    {
        icon: darkDvmrpIcon,
        acronym: 'DVMRP',
        rep: 'Distance Vector Multicast Routing Protocol',
        description: 'Protocolo de enrutamiento multidestino.',
        layer: 'Internet',
        layer_icon: faGlobe,
        capture: {
            topology: 'routers',
            device: 'R1',
            command: 'mrinfo 10.0.12.2',
            note: 'Ejecútalo varias veces: cada consulta genera una pregunta y una respuesta DVMRP. Como DVMRP viaja dentro de IGMP, también aparece al capturar IGMP.',
        },
    },
    {
        icon: darkPimIcon,
        acronym: 'PIM',
        rep: 'Protocol Independent Multicast',
        description: 'Familia de protocolos de enrutamiento multidifusión.',
        layer: 'Internet',
        layer_icon: faGlobe,
        capture: {
            topology: 'routers',
            device: null,
            command: null,
            note: 'No hace falta ejecutar nada: los routers se mandan un hello PIM cada segundo.',
        },
    },
    {
        icon: darkMsdpIcon,
        acronym: 'MSDP',
        rep: 'Multicast Source Discovery Protocol',
        description: 'Conecta múltiples dominios PIM-SM.',
        layer: 'Aplicación',
        layer_icon: faLaptopCode,
        capture: {
            topology: 'routers',
            device: 'R1',
            command: 'enable\nclear ip msdp peer 10.0.12.2',
            note: 'clear solo funciona en modo privilegiado (R1#) y enable entra en él; si creaste la topología con ESCOMPack, la consola ya empieza ahí. La sesión se reinicia y los routers vuelven a intercambiar mensajes MSDP. Como MSDP viaja sobre TCP, también aparece al capturar TCP.',
            warning: 'Antes, comprueba con show ip msdp peer que la sesión esté Up. Si no lo está, el reinicio no genera tráfico.',
        },
    },
    {
        icon: darkTcpIcon,
        acronym: 'TCP',
        rep: 'Transmission Control Protocol',
        description: 'Entrega de datos fiable y ordenada.',
        layer: 'Transporte',
        layer_icon: faTruck,
        capture: {
            topology: 'vpcs',
            device: 'PC1',
            command: 'ping 192.168.1.2 -P 6 -p 80',
            note: 'PC1 manda segmentos TCP al puerto 80 y PC2 responde.',
        },
    },
    {
        icon: darkUdpIcon,
        acronym: 'UDP',
        rep: 'User Datagram Protocol',
        description: 'Modelo de transmisión sin conexión.',
        layer: 'Transporte',
        layer_icon: faTruck,
        capture: {
            topology: 'vpcs',
            device: 'PC1',
            command: 'ping 192.168.1.2 -P 17 -p 5000',
            note: 'PC2 también puede contestar con ICMP. Solo se cuentan los paquetes UDP, así que quizá tengas que repetir el comando.',
        },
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
        photo: angel_profile,
        name: 'Castillo Bonilla Angel Eduardo',
        role: 'Desarrollador Full Stack / Product Owner',
        description: 'Estudiante de la Ingeniería en Sistemas Computaciones en la Escuela Superior de Cómputo (ESCOM), IPN.',
        email: 'lalocastillo4732@gmail.com',
        linkedin: 'https://www.linkedin.com/in/angel-eduardo-castillo-bonilla-a64b7b422/',
        github: 'https://github.com/lalitoxde',
    },
    {
        id: 'developer-2',
        photo: bryan_profile,
        name: 'García Escamilla Bryan Alexis',
        role: 'Desarrollador Full Stack / Diseñador UX/UI',
        description: 'Estudiante de la Ingeniería en Sistemas Computaciones en la Escuela Superior de Cómputo (ESCOM), IPN.',
        email: 'esc98bry@gmail.com',
        linkedin: 'https://www.linkedin.com/in/bryan-alexis-garc%C3%ADa-escamilla-798512411/',
        github: 'https://github.com/Bryan-13-TY',
    },
];

/**
 * Topologías de GNS3 para capturar los protocolos soportados. Cada
 * protocolo de `PROTOCOL_CARDS` indica cuál usa. Los comandos son los
 * de `docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md`.
 * @type {Object<string, CaptureTopology>}
 */
export const CAPTURE_TOPOLOGIES = {
    vpcs: {
        title: 'Dos VPCS conectadas entre sí',
        setup: 'Agrega dos VPCS, conecta e0 de PC1 con e0 de PC2 y enciéndelas.',
        nodes: [
            {
                name: 'PC1',
                kind: 'pc',
                port: 'e0',
                address: '192.168.1.1/24',
                config: 'ip 192.168.1.1/24',
            },
            {
                name: 'PC2',
                kind: 'pc',
                port: 'e0',
                address: '192.168.1.2/24',
                config: 'ip 192.168.1.2/24',
            },
        ],
        verify: null,
    },
    routers: {
        title: 'Dos routers c7200 conectados entre sí',
        setup: 'Agrega dos routers c7200, conecta FastEthernet0/0 de R1 con FastEthernet0/0 de R2 y enciéndelos. Si GNS3 lo pide, calcula el Idle-PC.',
        nodes: [
            {
                name: 'R1',
                kind: 'router',
                port: 'f0/0',
                address: '10.0.12.1/24',
                config: [
                    'conf t',
                    'ip multicast-routing',
                    'interface FastEthernet0/0',
                    ' ip address 10.0.12.1 255.255.255.0',
                    ' ip pim sparse-dense-mode',
                    ' ip pim query-interval 1',
                    ' ip igmp query-interval 10',
                    ' ip igmp query-max-response-time 5',
                    ' no shutdown',
                    'exit',
                    'ip msdp peer 10.0.12.2 connect-source FastEthernet0/0',
                    'end',
                ].join('\n'),
            },
            {
                name: 'R2',
                kind: 'router',
                port: 'f0/0',
                address: '10.0.12.2/24',
                config: [
                    'conf t',
                    'ip multicast-routing',
                    'interface FastEthernet0/0',
                    ' ip address 10.0.12.2 255.255.255.0',
                    ' ip pim sparse-dense-mode',
                    ' ip pim query-interval 1',
                    ' ip igmp query-interval 10',
                    ' ip igmp query-max-response-time 5',
                    ' ip igmp join-group 239.1.1.1',
                    ' no shutdown',
                    'exit',
                    'ip msdp peer 10.0.12.1 connect-source FastEthernet0/0',
                    'end',
                ].join('\n'),
            },
        ],
        verify: {
            device: 'R1',
            command: 'show ip pim neighbor\nshow ip msdp peer',
            note: 'El primero debe mostrar a 10.0.12.2 y el segundo, la sesión en estado Up.',
        },
    },
};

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
    // mismos colores que iniciar y detener una captura
    save_changes: {
        className: 'custom-btn__icon--start-capture',
        icon: faFloppyDisk,
    },
    download_capture: {
        className: '',
        icon: faDownload,
    },
    forward_capture: {
        className: '',
        icon: faPaperPlane,
    },
    discard_changes: {
        className: 'custom-btn__icon--stop-capture',
        icon: faTrashCan,
    },
    // borrar una captura guardada (filtro de Manipulación)
    delete_capture: {
        className: 'custom-btn__icon--stop-capture',
        icon: faTrashCan,
    },
    // mismo color que iniciar una captura: crea algo en GNS3
    deploy_topology: {
        className: 'custom-btn__icon--start-capture',
        icon: faDiagramProject,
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
