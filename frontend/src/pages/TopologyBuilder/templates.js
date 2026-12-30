/**
 * Plantillas del constructor de topologías, escritas en su lenguaje.
 *
 * Las dos primeras son las topologías de la guía de captura
 * (`docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md` y `CAPTURE_TOPOLOGIES` en
 * `constants.js`), ya configuradas: sirven para capturar los ocho
 * protocolos sin teclear nada en los equipos.
 *
 * @typedef {Object} TopologyTemplate
 * @property {string} key - Identificador.
 * @property {string} title - Nombre en el menú.
 * @property {string} description - Para qué sirve.
 * @property {string} text - El texto en el lenguaje de topologías.
 */

/** @type {TopologyTemplate[]} */
export const TOPOLOGY_TEMPLATES = [
    {
        key: 'vpcs',
        title: 'Dos VPCS',
        description: 'ARP, ICMP, TCP y UDP entre dos PC conectadas directamente.',
        text: `topologia "Dos VPCS"

# Dos PC conectadas directamente, en la misma red
pc PC1 PC2
PC1 e0 -- PC2 e0

ip PC1 192.168.1.1/24
ip PC2 192.168.1.2/24
`,
    },
    {
        key: 'routers',
        title: 'Dos routers con multicast',
        description: 'PIM, IGMP, MSDP y DVMRP entre dos c7200.',
        text: `topologia "Dos routers con multicast"

router R1 R2
R1 f0/0 -- R2 f0/0

ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24

# PIM e IGMP llegan solos; MSDP con «clear ip msdp peer 10.0.12.2» en R1
# (en modo privilegiado, R1#; la consola ya entra en él)
R1 multicast
R2 multicast
R2 igmp-join 239.1.1.1
R1 msdp R2
`,
    },
    {
        key: 'two-lans',
        title: 'Dos LAN con OSPF',
        description: 'Dos redes unidas por dos routers con OSPF y multicast.',
        text: `topologia "Dos LAN con OSPF"

router R1 R2
switch SW1
pc PC1 PC2

R1 f0/0 -- R2 f0/0
R1 f1/0 -- SW1 e0
PC1 e0  -- SW1 e1
R2 f1/0 -- PC2 e0

ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24
ip R1 f1/0 192.168.1.254/24
ip R2 f1/0 192.168.2.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
ip PC2 192.168.2.1/24 gw 192.168.2.254

R1 ospf
R2 ospf
R1 multicast
R2 multicast
R2 igmp-join 239.1.1.1
R1 msdp R2
`,
    },
    {
        key: 'hub',
        title: 'Tres PC en un hub',
        description: 'Un hub repite cada trama por todos sus puertos: se ve todo el tráfico.',
        text: `topologia "Tres PC en un hub"

hub HUB1
pc PC1 PC2 PC3

PC1 -- HUB1
PC2 -- HUB1
PC3 -- HUB1

ip PC1 192.168.1.1/24
ip PC2 192.168.1.2/24
ip PC3 192.168.1.3/24
`,
    },
    {
        key: 'static',
        title: 'Rutas estáticas',
        description: 'Tres routers en línea, unidos con rutas estáticas en lugar de OSPF.',
        text: `topologia "Rutas estáticas"

router R1 R2 R3
pc PC1 PC3

PC1 -- R1 f1/0
R1 f0/0 -- R2 f0/0
R2 f1/0 -- R3 f0/0
R3 f1/0 -- PC3

ip PC1 192.168.1.1/24 gw 192.168.1.254
ip R1 f1/0 192.168.1.254/24
ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24
ip R2 f1/0 10.0.23.2/24
ip R3 f0/0 10.0.23.3/24
ip R3 f1/0 192.168.3.254/24
ip PC3 192.168.3.1/24 gw 192.168.3.254

ruta R1 0.0.0.0/0 via 10.0.12.2
ruta R2 192.168.1.0/24 via 10.0.12.1
ruta R2 192.168.3.0/24 via 10.0.23.3
ruta R3 0.0.0.0/0 via 10.0.23.2
`,
    },
];

/** Plantilla con la que empieza el editor la primera vez. */
export const DEFAULT_TEMPLATE = TOPOLOGY_TEMPLATES[0];

/**
 * Busca una plantilla por su clave.
 *
 * @param {string} key - Clave de la plantilla (`vpcs`, `routers`…).
 * @returns {TopologyTemplate|undefined}
 */
export function findTemplate(key) {
    return TOPOLOGY_TEMPLATES.find((template) => template.key === key);
}

/**
 * Indica si un texto se puede reemplazar sin preguntar: está vacío o es
 * una plantilla sin cambios, así que no se pierde nada escrito a mano.
 *
 * @param {string} text - Texto del editor.
 * @returns {boolean}
 */
export function isReplaceable(text) {
    return !text.trim() || TOPOLOGY_TEMPLATES.some((template) => template.text === text);
}

/** Pregunta que se hace antes de reemplazar un texto escrito a mano. */
export const REPLACE_QUESTION = '¿Reemplazar el texto actual por la plantilla?';
