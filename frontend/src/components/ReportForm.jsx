import { useState } from 'react';
import { useLocation } from 'react-router-dom';

import { APP_VERSION, CONTACT_EMAIL, REPORT_SECTIONS } from '@constants';
import Button from '@components/Button';

import './ReportForm.css';

/**
 * Componente que renderiza el formulario para reportar un problema.
 * 
 * No usa el backend: abre la aplicación de correo del usuario con el
 * reporte ya escrito, y es el usuario quien lo envía.
 * 
 * @returns {React.JSX.Element}
 */
function ReportForm() {
    const { pathname } = useLocation();
    const [wasOpened, setWasOpened] = useState(false);

    const handleSubmit = (event) => {
        event.preventDefault();

        const data = new FormData(event.currentTarget);
        const section = data.get('report-section');
        const subject = `[ESCOMPack] Problema: ${section}`;
        const body = [
            data.get('report-description').trim(),
            '',
            '---',
            `Sección: ${section}`,
            `Pantalla: ${pathname}`,
            `Versión: ${APP_VERSION}`,
            `Navegador: ${navigator.userAgent}`,
        ].join('\r\n');

        // en otra pestaña, para no interrumpir una captura en proceso
        window.open(
            `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`,
            '_blank',
        );
        setWasOpened(true);
    };

    return (
        <form className='report-form' onSubmit={handleSubmit}>
            <div className='report-form__field'>
                <label htmlFor='report-section'>¿Dónde ocurrió?</label>
                <select name='report-section' id='report-section'>
                    {REPORT_SECTIONS.map((section) => (
                        <option key={section} value={section}>{section}</option>
                    ))}
                </select>
            </div>
            <div className='report-form__field'>
                <label htmlFor='report-description'>¿Qué pasó?</label>
                <textarea
                    name='report-description'
                    id='report-description'
                    rows={3}
                    maxLength={1000}
                    placeholder='Describe el problema y qué estabas haciendo'
                    required
                />
            </div>
            <div className='report-form__actions'>
                <Button buttonText='Preparar correo' type='submit' animation='right' background_color='elevated' />
                <p className='report-form__note' role='status'>
                    {wasOpened
                        ? <>Envía el reporte desde tu correo. Si no se abrió, escribe a <span>{CONTACT_EMAIL}</span></>
                        : 'Se abrirá tu correo con el reporte listo para enviar.'
                    }
                </p>
            </div>
        </form>
    );
}

export default ReportForm;
