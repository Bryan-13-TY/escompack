import escomPackIcon from '@assets/others/icon-v2.png';
import { APP_VERSION, CONTACT_EMAIL } from '@constants';
import ReportForm from '@components/ReportForm';
import SocialLinks from '@components/SocialLinks';

import './Footer.css';

/**
 * Componente que renderiza un footer.
 * 
 * @returns {React.JSX.Element}
 */
function Footer() {
    return (
        <footer className='application-footer'>
            <div className='application-footer__content'>
                {/* Información de la aplicación */}
                <section className='application-footer__about'>
                    <div className='application-footer__brand'>
                        <img src={escomPackIcon} alt='' width={40} />
                        <p><span>ESCOM</span>Pack</p>
                    </div>
                    <p>Herramienta de apoyo para la unidad de aprendizaje de Redes de Computadoras. Captura y consulta el tráfico de topologías simuladas en GNS3.</p>
                    <p className='application-footer__project'>Trabajo Terminal No. 2027-A020<br />Escuela Superior de Cómputo, IPN</p>
                </section>

                {/* Enlaces de interés */}
                <nav className='application-footer__resources' aria-label='Recursos'>
                    <h2 className='application-footer__title'>Recursos</h2>
                    <ul>
                        <li><a href='https://github.com/Bryan-13-TY/escompack' target='_blank'>Código fuente</a></li>
                        <li><a href='https://docs.gns3.com/' target='_blank'>Documentación de GNS3</a></li>
                        <li><a href='https://www.wireshark.org/docs/' target='_blank'>Documentación de Wireshark</a></li>
                    </ul>
                </nav>

                {/* Reporte de problemas */}
                <section className='application-footer__report'>
                    <h2 className='application-footer__title'>Reportar un problema</h2>
                    <ReportForm />
                </section>
            </div>

            <div className='application-footer__bottom'>
                <div className='application-footer__version'>
                    <p>© 2026 ESCOMPack</p>
                    <span>{APP_VERSION}</span>
                </div>
                <SocialLinks
                    email={CONTACT_EMAIL}
                    linkedin='https://www.linkedin.com/in/bryan-alexis-garc%C3%ADa-escamilla-798512411/'
                    github='https://github.com/Bryan-13-TY'
                />
            </div>
        </footer>
    );
}

export default Footer;
