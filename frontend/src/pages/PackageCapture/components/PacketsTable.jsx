import PropTypes from 'prop-types';
import { faTable } from '@fortawesome/free-solid-svg-icons';

import CapturePanel from '@pages/PackageCapture/components/CapturePanel';

import './PacketsTable.css';

/**
 * Componente que renderiza la tabla con la información de los paquetes
 * capturados.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {array} props.packets - Lista de los paquetes capturados.
 * @returns {React.JSX.Element}
 */
function PacketsTable({ packets }) {
    return (
        <CapturePanel title='Paquetes capturados' icon={faTable} className='package-capture__table'>
            <div className='capture-table__wrapper'>
                <table>
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Longitud</th>
                            <th>Protocolo</th>
                            <th>Origen</th>
                            <th>Destino</th>
                            <th>Resumen</th>
                        </tr>
                    </thead>
                    {/*
                    <tbody>
                        {packets.map((pkt) => (
                            <tr key={pkt.number}>
                                <td className='capture-table__bar'>{pkt.number}</td>
                                <td>{pkt.length}</td>
                                <td><span className='capture-table__protocol'>{pkt.protocol.toUpperCase()}</span></td>
                                <td>{pkt.source}</td>
                                <td>{pkt.destination}</td>
                                <td>{pkt.summary}</td>
                            </tr>
                        ))}
                    </tbody>
                    */}
                    <tbody>
                        <tr>
                            <td className='capture-table__bar'>1</td>
                            <td>100</td>
                            <td><span className='capture-table__protocol'>ICMP</span></td>
                            <td>10.0.0.1</td>
                            <td>10.0.0.2</td>
                            <td>Ether / IP / ICMP 10.0.0.1 - 10.0.0.2 echo-request 0 / Raw</td>
                        </tr>
                        <tr>
                            <td className='capture-table__bar'>1</td>
                            <td>100</td>
                            <td><span className='capture-table__protocol'>ICMP</span></td>
                            <td>10.0.0.1</td>
                            <td>10.0.0.2</td>
                            <td>Ether / IP / ICMP 10.0.0.1 - 10.0.0.2 echo-request 0 / Raw</td>
                        </tr>
                        <tr>
                            <td className='capture-table__bar'>1</td>
                            <td>100</td>
                            <td><span className='capture-table__protocol'>ICMP</span></td>
                            <td>10.0.0.1</td>
                            <td>10.0.0.2</td>
                            <td>Ether / IP / ICMP 10.0.0.1 - 10.0.0.2 echo-request 0 / Raw</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </CapturePanel>
    );
}

PacketsTable.propTypes = {
    /** Lista de los paquetes capturados */
    packets: PropTypes.array.isRequired,
}

export default PacketsTable;
