import { useId, useState } from 'react';
import { createPortal } from 'react-dom';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';
import ModalCloseButton from '@components/ModalCloseButton';
import { useGns3Connection } from '@/hooks/useGns3Connection';
import { useModalBehavior } from '@/hooks/useModalBehavior';
import { formatCapturedAt } from '@/utils/captures';

import './Gns3ConnectionDialog.css';

/**
 * Componente que renderiza la ventana «Conexión con GNS3»: la URL, el
 * usuario y la contraseña del servidor de GNS3, sin editar `backend/.env`.
 *
 * Al guardar, el backend prueba la conexión: si GNS3 rechaza el usuario o
 * la contraseña, no se guarda; si GNS3 no responde, se guarda con un
 * aviso. La contraseña nunca vuelve al navegador: si ya hay una, se
 * muestra «Contraseña guardada» con el botón «Cambiar».
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClose - Cierra la ventana.
 * @param {function} [props.onSaved] - Se llama al guardar (para volver a
 *     comprobar el estado de GNS3).
 * @returns {React.JSX.Element}
 */
function Gns3ConnectionDialog({ onClose, onSaved }) {
    const titleId = useId();
    const { dialogRef, initialFocusRef } = useModalBehavior(onClose);
    const connection = useGns3Connection();

    return createPortal(
        <div
            className='gns3-connection'
            onMouseDown={(event) => {
                if (event.target === event.currentTarget) onClose();
            }}
        >
            <div
                ref={dialogRef}
                className='gns3-connection__dialog'
                role='dialog'
                aria-modal='true'
                aria-labelledby={titleId}
            >
                <header className='gns3-connection__header'>
                    <div className='gns3-connection__heading'>
                        <h2 id={titleId}>Conexión con GNS3</h2>
                        <p>Los datos del servidor de GNS3 con los que trabaja ESCOMPack.</p>
                    </div>
                    <ModalCloseButton ref={initialFocusRef} onClick={onClose} />
                </header>

                {connection.connection ? (
                    <ConnectionForm
                        state={connection}
                        onClose={onClose}
                        onSaved={onSaved}
                    />
                ) : (
                    <div className='gns3-connection__body'>
                        {connection.loadError ? (
                            <p className='gns3-connection__alert' role='alert'>{connection.loadError}</p>
                        ) : (
                            <p className='gns3-connection__help'>Cargando…</p>
                        )}
                    </div>
                )}
            </div>
        </div>,
        document.body,
    );
}

/**
 * Formulario de la conexión. Se monta cuando ya llegó la conexión actual,
 * para empezar con sus valores.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.state - Valor devuelto por `useGns3Connection()`.
 * @param {function} props.onClose - Cierra la ventana.
 * @param {function} [props.onSaved] - Se llama al guardar.
 * @returns {React.JSX.Element}
 */
function ConnectionForm({ state, onClose, onSaved }) {
    const { connection, save, saving, saveError, result } = state;
    const [url, setUrl] = useState(connection.url);
    const [user, setUser] = useState(connection.user ?? '');
    const [changingPassword, setChangingPassword] = useState(!connection.password_set);
    const [password, setPassword] = useState('');
    const urlId = useId();
    const userId = useId();
    const passwordId = useId();

    const canSave = url.trim() !== '' && !saving;

    const submit = async (event) => {
        event.preventDefault();
        if (!canSave) return;
        const saved = await save({
            url: url.trim(),
            user: user.trim(),
            password: changingPassword ? password : null,
        });
        if (saved) {
            setPassword('');
            setChangingPassword(false);
            onSaved?.();
        }
    };

    return (
        <form className='gns3-connection__form' onSubmit={submit} noValidate>
            <div className='gns3-connection__body'>
                {connection.notice && (
                    <p className='gns3-connection__notice' role='status'>{connection.notice}</p>
                )}

                <p className='gns3-connection__help'>
                    {connection.source === 'saved' && connection.updated_at
                        ? `Guardados el ${formatCapturedAt(connection.updated_at)}.`
                        : 'Ahora se usan los datos de backend/.env. Al guardar, se usarán los de este formulario.'}
                    {' '}GNS3 no los muestra en su interfaz: están en
                    {' '}<code>%APPDATA%\GNS3\2.2\gns3_server.ini</code>, sección <code>[Server]</code>
                    {' '}(<code>user</code> y <code>password</code>).
                </p>

                <div className='gns3-connection__field'>
                    <label htmlFor={urlId}>URL del servidor</label>
                    <input
                        id={urlId}
                        type='url'
                        value={url}
                        onChange={(event) => setUrl(event.target.value)}
                        placeholder='http://host.docker.internal:3080'
                        spellCheck={false}
                        autoComplete='off'
                    />
                    <span className='gns3-connection__hint'>
                        Con ESCOMPack en Docker y GNS3 en el mismo equipo: http://host.docker.internal:3080.
                    </span>
                </div>

                <div className='gns3-connection__field'>
                    <label htmlFor={userId}>Usuario</label>
                    <input
                        id={userId}
                        type='text'
                        value={user}
                        onChange={(event) => setUser(event.target.value)}
                        spellCheck={false}
                        autoComplete='username'
                    />
                    <span className='gns3-connection__hint'>Déjalo vacío si GNS3 no pide contraseña.</span>
                </div>

                <div className='gns3-connection__field'>
                    <label htmlFor={passwordId}>Contraseña</label>
                    {changingPassword ? (
                        <div className='gns3-connection__row'>
                            <input
                                id={passwordId}
                                type='password'
                                value={password}
                                onChange={(event) => setPassword(event.target.value)}
                                autoComplete='new-password'
                            />
                            {connection.password_set && (
                                <Button
                                    buttonText='Conservar la guardada'
                                    icon={false}
                                    onClick={() => {
                                        setPassword('');
                                        setChangingPassword(false);
                                    }}
                                    background_color='elevated'
                                />
                            )}
                        </div>
                    ) : (
                        <div className='gns3-connection__row gns3-connection__row--saved'>
                            <span id={passwordId} className='gns3-connection__saved'>
                                Contraseña guardada (cifrada)
                            </span>
                            <Button
                                buttonText='Cambiar'
                                icon={false}
                                onClick={() => setChangingPassword(true)}
                                background_color='elevated'
                            />
                        </div>
                    )}
                </div>

                {saveError && (
                    <div className='gns3-connection__alert' role='alert'>
                        <FontAwesomeIcon icon={faTriangleExclamation} />
                        <p>{saveError} No se guardó nada.</p>
                    </div>
                )}
                {result && (
                    result.check.reachable ? (
                        <p className='gns3-connection__ok' role='status'>
                            Guardado. {result.check.message}
                        </p>
                    ) : (
                        <p className='gns3-connection__notice' role='status'>{result.check.message}</p>
                    )
                )}
            </div>

            <footer className='gns3-connection__footer'>
                <Button buttonText='Cerrar' rol='back' position='before' icon={false} onClick={onClose} background_color='elevated' />
                <Button
                    buttonText={saving ? 'Probando…' : 'Probar y guardar'}
                    type='submit'
                    rol='save_changes'
                    position='before'
                    disable={!canSave}
                    background_color='elevated'
                />
            </footer>
        </form>
    );
}

ConnectionForm.propTypes = {
    /** Valor devuelto por `useGns3Connection()` */
    state: PropTypes.object.isRequired,

    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,

    /** Se llama al guardar */
    onSaved: PropTypes.func,
};

Gns3ConnectionDialog.propTypes = {
    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,

    /** Se llama al guardar (para volver a comprobar el estado de GNS3) */
    onSaved: PropTypes.func,
};

export default Gns3ConnectionDialog;
