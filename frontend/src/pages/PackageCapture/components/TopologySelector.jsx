import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import './TopologySelector.css';

/**
 * Componente que renderiza los selectores de proyecto y enlace de GNS3,
 * con sus avisos. Es de presentación: su estado viene de `useTopology`.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.topology - Valor devuelto por `useTopology()`.
 * @param {boolean} [props.disabled] - Bloquea todo (p. ej. durante una captura).
 * @returns {React.JSX.Element}
 */
function TopologySelector({ topology, disabled = false }) {
    const {
        projects,
        links,
        projectId,
        linkId,
        selectedProject,
        selectedLink,
        projectIsClosed,
        projectIsOpened,
        loadingProjects,
        loadingLinks,
        opening,
        closing,
        error,
        selectProject,
        selectLink,
        openSelectedProject,
        closeSelectedProject,
        refreshLinks,
        reloadProjects,
    } = topology;

    const projectsDisabled = disabled || loadingProjects || opening || closing;
    const linksDisabled = disabled || !projectId || !projectIsOpened || loadingLinks || closing;

    // `?.`: React Compiler lee `selectedProject.name` al renderizar (para
    // memorizar la función) y sin proyecto elegido es `undefined`.
    /** Cierra el proyecto elegido tras confirmarlo (se detienen sus nodos). */
    const confirmClose = () => {
        const question = `¿Cerrar «${selectedProject?.name}» en GNS3? Se detendrán todos sus nodos.`;
        if (window.confirm(question)) closeSelectedProject();
    };
    const linkIsBlocked = selectedLink && !selectedLink.capturable;

    return (
        <div className='topology-selector'>
            <div className='topology-selector__field' data-tour='capture-project'>
                <label htmlFor='select-project'>Proyecto de GNS3</label>
                <div className='topology-selector__row'>
                    <select
                        id='select-project'
                        value={projectId}
                        disabled={projectsDisabled}
                        onChange={(event) => selectProject(event.target.value)}
                    >
                        <option value=''>
                            {loadingProjects ? 'Cargando proyectos…' : 'Selecciona un proyecto'}
                        </option>
                        {projects.map((project) => (
                            <option key={project.project_id} value={project.project_id}>
                                {project.name}{project.status === 'closed' ? ' (cerrado)' : ''}
                            </option>
                        ))}
                    </select>
                    <button
                        type='button'
                        className='topology-selector__refresh'
                        onClick={reloadProjects}
                        disabled={projectsDisabled}
                        aria-label='Actualizar proyectos'
                        title='Actualizar proyectos'
                    >
                        ↻
                    </button>
                </div>
            </div>

            {projectIsClosed && (
                <div className='topology-selector__notice' role='alert'>
                    <p>Este proyecto está cerrado.</p>
                    <Button
                        buttonText={opening ? 'Abriendo…' : 'Abrir proyecto'}
                        onClick={openSelectedProject}
                        disable={disabled || opening}
                        background_color='elevated'
                    />
                </div>
            )}

            {projectIsOpened && (
                <div className='topology-selector__notice'>
                    <p>Este proyecto está abierto. Si ya lo cerraste en GNS3 y sigue así, ciérralo aquí.</p>
                    <Button
                        buttonText={closing ? 'Cerrando…' : 'Cerrar proyecto'}
                        onClick={confirmClose}
                        disable={disabled || closing}
                        background_color='elevated'
                    />
                </div>
            )}

            <div className='topology-selector__field' data-tour='capture-link'>
                <label htmlFor='select-link'>Enlace</label>
                <div className='topology-selector__row'>
                    <select
                        id='select-link'
                        value={linkId}
                        disabled={linksDisabled}
                        onChange={(event) => selectLink(event.target.value)}
                    >
                        <option value=''>
                            {loadingLinks ? 'Cargando enlaces…' : 'Selecciona un enlace'}
                        </option>
                        {links.map((link) => (
                            <option key={link.link_id} value={link.link_id} disabled={!link.capturable}>
                                {link.label}{link.capturable ? '' : ' — no disponible'}
                            </option>
                        ))}
                    </select>
                    <button
                        type='button'
                        className='topology-selector__refresh'
                        onClick={refreshLinks}
                        disabled={linksDisabled}
                        aria-label='Actualizar enlaces'
                        title='Actualizar enlaces (útil tras iniciar nodos en GNS3)'
                    >
                        ↻
                    </button>
                </div>
            </div>

            {linkIsBlocked && (
                <p className='topology-selector__notice' role='alert'>
                    {selectedLink.blocked_reason}
                </p>
            )}
            {error && (
                <div className='topology-selector__notice topology-selector__notice--error' role='alert'>
                    <FontAwesomeIcon icon={faTriangleExclamation} size='xl' />
                    <p>{error}</p>
                </div>
            )}
        </div>
    );
}

TopologySelector.propTypes = {
    /** Valor devuelto por `useTopology()` */
    topology: PropTypes.shape({
        projects: PropTypes.array.isRequired,
        links: PropTypes.array.isRequired,
        projectId: PropTypes.string.isRequired,
        linkId: PropTypes.string.isRequired,
        selectedProject: PropTypes.object,
        selectedLink: PropTypes.object,
        projectIsClosed: PropTypes.bool.isRequired,
        projectIsOpened: PropTypes.bool.isRequired,
        loadingProjects: PropTypes.bool.isRequired,
        loadingLinks: PropTypes.bool.isRequired,
        opening: PropTypes.bool.isRequired,
        closing: PropTypes.bool.isRequired,
        error: PropTypes.string,
        selectProject: PropTypes.func.isRequired,
        selectLink: PropTypes.func.isRequired,
        openSelectedProject: PropTypes.func.isRequired,
        closeSelectedProject: PropTypes.func.isRequired,
        refreshLinks: PropTypes.func.isRequired,
        reloadProjects: PropTypes.func.isRequired,
    }).isRequired,

    /** Bloquea todos los controles */
    disabled: PropTypes.bool,
};

export default TopologySelector;
