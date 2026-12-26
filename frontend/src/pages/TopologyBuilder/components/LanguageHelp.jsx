import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBook, faChevronDown } from '@fortawesome/free-solid-svg-icons';

import './LanguageHelp.css';

/**
 * Instrucciones del lenguaje, como las describe
 * `docs/technical_documentation/topology_module.md` (§3).
 */
const STATEMENTS = [
    ['topologia "Nombre"', 'Nombre del proyecto en GNS3 (opcional).'],
    ['router | switch | hub | pc NOMBRE…', 'Declara equipos: pc PC1 PC2.'],
    ['EQUIPO [PUERTO] -- EQUIPO [PUERTO]', 'Un cable. Sin puerto se usa el primero libre.'],
    ['ip EQUIPO [PUERTO] IP/PREFIJO [gw PUERTA]', 'IP de una interfaz. En un router el puerto es obligatorio; gw, solo en una PC.'],
    ['ruta ROUTER RED/PREFIJO via SALTO', 'Ruta estática: ruta R1 0.0.0.0/0 via 10.0.12.2.'],
    ['ROUTER ospf', 'OSPF (área 0) en todas sus interfaces con IP.'],
    ['ROUTER multicast', 'Enrutamiento multicast con PIM sparse-dense.'],
    ['ROUTER igmp-join GRUPO [PUERTO]', 'Une el router a un grupo: R2 igmp-join 239.1.1.1.'],
    ['ROUTER msdp ROUTER', 'Pares MSDP entre dos routers conectados; configura los dos.'],
];

const DEVICES = [
    ['router', 'c7200', 'f0/0, f1/0, f1/1, f2/0, f2/1'],
    ['switch', 'Ethernet switch', 'e0 … e7'],
    ['hub', 'Ethernet hub', 'e0 … e7'],
    ['pc', 'VPCS', 'e0'],
];

/**
 * Componente que muestra la referencia del lenguaje de topologías:
 * instrucciones y equipos disponibles, plegada por omisión.
 *
 * Es un `<details>` (plegable sin estado de React) cuyo `<summary>` tiene
 * el mismo aspecto que el header de `CapturePanel`.
 *
 * @returns {React.JSX.Element}
 */
function LanguageHelp() {
    return (
        <details className='language-help' data-tour='topology-help'>
            <summary className='language-help__summary'>
                <span className='language-help__heading'>
                    <FontAwesomeIcon icon={faBook} size='xl' />
                    <h2 className='language-help__title'>Referencia del lenguaje</h2>
                </span>
                <FontAwesomeIcon icon={faChevronDown} className='language-help__chevron' />
            </summary>
            <div className='language-help__body'>
                <p>
                    Una instrucción por línea, en cualquier orden. <code>#</code> empieza un
                    comentario. Las palabras clave no distinguen mayúsculas ni acentos.
                </p>
                <table className='language-help__table'>
                    <thead>
                        <tr><th>Instrucción</th><th>Qué hace</th></tr>
                    </thead>
                    <tbody>
                        {STATEMENTS.map(([syntax, meaning]) => (
                            <tr key={syntax}><td><code>{syntax}</code></td><td>{meaning}</td></tr>
                        ))}
                    </tbody>
                </table>
                <table className='language-help__table'>
                    <thead>
                        <tr><th>Equipo</th><th>En GNS3</th><th>Puertos</th></tr>
                    </thead>
                    <tbody>
                        {DEVICES.map(([kind, template, ports]) => (
                            <tr key={kind}><td><code>{kind}</code></td><td>{template}</td><td>{ports}</td></tr>
                        ))}
                    </tbody>
                </table>
                <p>
                    Los puertos también se escriben largos: <code>FastEthernet0/0</code>,{' '}
                    <code>Ethernet3</code>. Una topología admite hasta 6 routers.
                </p>
            </div>
        </details>
    );
}

export default LanguageHelp;
