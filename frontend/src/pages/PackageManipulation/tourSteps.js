/**
 * Pasos del recorrido guiado de la vista de manipulación, en el orden en
 * que se edita un paquete: buscar la captura en el filtro, abrirla y
 * recorrer la vista por capas hasta guardar.
 *
 * Los pasos señalan elementos con `data-tour="manipulation-..."`. Los del
 * área de trabajo esperan a que la captura y el paquete se carguen
 * (`targetWaitTimeout`); si un elemento no aparece, el recorrido pasa al
 * siguiente paso.
 */

// tiempo máximo (ms) para esperar lo que se pide al backend
const LOAD_WAIT = 5000;

export const TOUR_STEPS = [
    {
        target: 'body',
        placement: 'center',
        title: 'Bienvenido al módulo de manipulación',
        content: 'Te mostramos cómo abrir una captura guardada, editar sus paquetes capa por capa y guardar el resultado como una captura nueva.',
    },
    {
        target: '[data-tour="manipulation-search"]',
        title: 'Busca una captura',
        content: 'Este botón abre el filtro de capturas guardadas. Puedes volver a él en cualquier momento para cambiar de captura.',
    },
    {
        target: '[data-tour="manipulation-filter"]',
        title: 'Filtra por protocolo y fecha',
        content: 'Marca un protocolo, una fecha de captura (en UTC) o ambos, y pulsa «Aplicar filtro». «Limpiar filtro» vuelve a mostrar todas las capturas.',
    },
    {
        target: '[data-tour="manipulation-results"]',
        title: 'Elige la captura',
        content: 'Aquí aparecen las capturas que cumplen el filtro. Pulsa «Manipular» en la que quieras, o «Siguiente» para abrir la primera de la lista. Si no hay ninguna, haz antes una captura en el módulo de captura.',
        targetWaitTimeout: LOAD_WAIT,
    },
    {
        target: '[data-tour="manipulation-packets"]',
        title: 'Los paquetes de la captura',
        content: 'Elige un paquete de la lista, de 20 en 20. Los paquetes que modificas se marcan, y también los que tienen errores.',
        targetWaitTimeout: LOAD_WAIT,
    },
    {
        target: '[data-tour="manipulation-layers"]',
        title: 'Las capas del paquete',
        content: 'Cada paquete se muestra por las cuatro capas de TCP/IP: enlace, internet, transporte y aplicación. Una marca en la pestaña avisa si esa capa tiene advertencias o errores.',
        targetWaitTimeout: LOAD_WAIT,
    },
    {
        target: '[data-tour="manipulation-headers"]',
        placement: 'top',
        title: 'Edita los campos',
        content: 'Cada encabezado de la capa es una tarjeta con sus campos. Los automáticos (longitudes y checksums) se recalculan solos; «Fijar a mano» te deja forzarlos. Si la capa tiene varios encabezados, las tarjetas se pliegan; en IPv4 y TCP también puedes agregar y quitar opciones.',
        targetWaitTimeout: LOAD_WAIT,
    },
    {
        target: '[data-tour="manipulation-hex"]',
        placement: 'top',
        title: 'Revisa los bytes',
        content: '«Ver hexadecimal» muestra los bytes del paquete con la vista previa de tus cambios. Debajo aparecen los problemas del paquete: los errores impiden guardarlo y las advertencias solo te avisan.',
        targetWaitTimeout: LOAD_WAIT,
    },
    {
        target: 'body',
        placement: 'center',
        title: 'Guarda tus cambios',
        content: 'Al editar aparece una barra con los paquetes modificados. «Guardar cambios» crea una captura nueva con ellos; la original nunca cambia. Si sales de la vista con cambios sin guardar, te pedimos confirmación.',
    },
];

/** Índices de los pasos que se muestran sobre el filtro de capturas. */
export const FILTER_STEPS = { first: 2, results: 3 };
