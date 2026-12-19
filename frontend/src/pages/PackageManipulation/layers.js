/**
 * Capas del modelo TCP/IP en el orden en que las devuelve el backend
 * (`LayerName` en `services/packet_editor/model.py`).
 */
export const LAYERS = [
    { name: 'link', label: 'Enlace' },
    { name: 'internet', label: 'Internet' },
    { name: 'transport', label: 'Transporte' },
    { name: 'application', label: 'Aplicación' },
];

/**
 * Capa en la que vive cada protocolo; es la pestaña que se abre primero
 * al cargar una captura de ese protocolo.
 */
export const PROTOCOL_LAYER = {
    arp: 'link',
    icmp: 'internet',
    igmp: 'internet',
    dvmrp: 'internet',
    pim: 'internet',
    tcp: 'transport',
    udp: 'transport',
    msdp: 'application',
};

/** Paquetes por página de la lista, igual que el valor por omisión del backend. */
export const PAGE_SIZE = 20;
