import { useNavigate } from 'react-router-dom';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBoxesStacked, faClock, faClockRotateLeft, faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import { PROTOCOLS } from '@constants';
import Button from '@components/Button';
import { formatCapturedAt } from '@/utils/captures';
import { useRecentCaptures } from '@pages/Home/hooks/useRecentCaptures';

import './HomeRecentCaptures.css';

/**
 * Componente que renderiza una captura reciente.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.capture - Captura que devuelve `/api/captures/`.
 * @returns {React.JSX.Element}
 */
function RecentCapture({ capture }) {
    const protocolInfo = PROTOCOLS.find((item) => item.id === capture.protocol);

    return (
        <li className='home-recent-captures__item'>
            <span className='home-recent-captures__protocol'>
                {protocolInfo && <img src={protocolInfo.icon} alt='' width={28} height={28} />}
                {capture.protocol.toUpperCase()}
            </span>
            <span className='home-recent-captures__filename' title={capture.filename}>
                {capture.filename}
            </span>
            <span className='home-recent-captures__meta'>
                <FontAwesomeIcon icon={faBoxesStacked} />
                {capture.packet_count} {capture.packet_count === 1 ? 'paquete' : 'paquetes'}
            </span>
            <span className='home-recent-captures__meta'>
                <FontAwesomeIcon icon={faClock} />
                {formatCapturedAt(capture.captured_at)}
            </span>
        </li>
    );
}

RecentCapture.propTypes = {
    /** Captura que devuelve `/api/captures/` */
    capture: PropTypes.shape({
        filename: PropTypes.string.isRequired,
        protocol: PropTypes.string.isRequired,
        packet_count: PropTypes.number.isRequired,
        captured_at: PropTypes.string.isRequired,
    }).isRequired,
};

/**
 * Componente que renderiza la sección con las capturas guardadas más
 * recientes de la vista principal.
 * 
 * @returns {React.JSX.Element}
 */
function HomeRecentCaptures() {
    const navigate = useNavigate();
    const { captures, status, retry } = useRecentCaptures();
    const isEmpty = status === 'ready' && captures.length === 0;

    return (
        <section className='home-recent-captures' aria-labelledby='home-recent-captures-title'>
            <div className='home-recent-captures__title-section'>
                <div className='home-recent-captures__title'>
                    <FontAwesomeIcon icon={faClockRotateLeft} size='2x' />
                    <h2 id='home-recent-captures-title'>Capturas recientes</h2>
                </div>
                <p>Las últimas capturas guardadas. Búscalas y fíltralas en la vista de manipulación.</p>
            </div>

            <div className='home-recent-captures__panel' aria-busy={status === 'loading'}>
                {status === 'loading' && (
                    <p className='home-recent-captures__message' role='status'>Cargando capturas…</p>
                )}

                {status === 'error' && (
                    <div className='home-recent-captures__message home-recent-captures__message--error' role='alert'>
                        <FontAwesomeIcon icon={faTriangleExclamation} />
                        <p>No se pudieron cargar las capturas.</p>
                        <button type='button' className='home-recent-captures__retry' onClick={retry}>
                            Reintentar
                        </button>
                    </div>
                )}

                {isEmpty && (
                    <div className='home-recent-captures__message'>
                        <p>Aún no hay capturas guardadas. Las que hagas aparecerán aquí.</p>
                        <Button
                            buttonText='Empezar a capturar'
                            rol='start_capture'
                            animation='right'
                            onClick={() => navigate('/capture')}
                            background_color='elevated'
                        />
                    </div>
                )}

                {status === 'ready' && captures.length > 0 && (
                    <>
                        <ol className='home-recent-captures__list'>
                            {captures.map((capture) => (
                                <RecentCapture key={capture.id} capture={capture} />
                            ))}
                        </ol>
                        <div className='home-recent-captures__actions'>
                            <Button
                                buttonText='Ver todas las capturas'
                                rol='link'
                                animation='right'
                                onClick={() => navigate('/manipulation')}
                                background_color='elevated'
                            />
                        </div>
                    </>
                )}
            </div>
        </section>
    );
}

export default HomeRecentCaptures;
