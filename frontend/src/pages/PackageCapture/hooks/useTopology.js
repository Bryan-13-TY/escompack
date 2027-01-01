import { useCallback, useEffect, useRef, useState } from 'react';

import axios from 'axios';

const GNS3_API = '/api/gns3';

/**
 * Convierte un error de Axios en un mensaje para el usuario.
 *
 * @param {import('axios').AxiosError} error - Error de la petición.
 * @returns {string}
 */
function getErrorMessage(error) {
    const detail = error.response?.data?.detail;
    // En un 422 `detail` es un arreglo, que no se puede mostrar tal cual.
    if (typeof detail === 'string') return detail;
    return 'No se pudo comunicar con el servidor. Inténtalo de nuevo.';
}

/**
 * Hook para elegir el proyecto y el enlace de GNS3 de la captura.
 *
 * Carga los proyectos al montarse. Al elegir uno abierto carga sus
 * enlaces; si está cerrado, expone `openSelectedProject` para que el
 * usuario lo abra con un botón (nunca se abre solo). `closeSelectedProject`
 * lo cierra (detiene sus nodos): sirve cuando GNS3 lo deja abierto aunque
 * el usuario ya lo cerró en su interfaz.
 *
 * @param {string|null} [initialProjectId] - Proyecto que se elige solo al
 *     cargar la lista, si existe (p. ej. el que acaba de crear el
 *     constructor de topologías, que llega en `?project=`).
 * @example
 * const { projects, selectProject, canCapture } = useTopology();
 */
export function useTopology(initialProjectId = null) {
    const [projects, setProjects] = useState([]);
    const [links, setLinks] = useState([]);
    const [projectId, setProjectId] = useState('');
    const [linkId, setLinkId] = useState('');
    const [loadingProjects, setLoadingProjects] = useState(true);
    const [loadingLinks, setLoadingLinks] = useState(false);
    const [opening, setOpening] = useState(false);
    const [closing, setClosing] = useState(false);
    const [error, setError] = useState(null);

    // Descarta respuestas de enlaces de un proyecto que ya no está elegido.
    const linksRequestRef = useRef(0);
    // Proyecto elegido ahora mismo, para leerlo después de un `await` y
    // para que `refreshLinks` sea estable.
    const projectIdRef = useRef('');
    // Proyecto por elegir al cargar la lista; se usa una sola vez.
    const initialProjectRef = useRef(initialProjectId);

    const selectedProject = projects.find((project) => project.project_id === projectId);
    const selectedLink = links.find((link) => link.link_id === linkId);
    const projectIsClosed = selectedProject?.status === 'closed';
    const projectIsOpened = selectedProject?.status === 'opened';

    /**
     * Carga los enlaces de un proyecto abierto.
     *
     * @param {string} id - Identificador del proyecto.
     */
    const loadLinks = useCallback(async (id) => {
        const request = ++linksRequestRef.current;
        setLoadingLinks(true);
        setError(null);

        try {
            const { data } = await axios.get(`${GNS3_API}/projects/${id}/links`);
            if (request === linksRequestRef.current) setLinks(data);
        } catch (err) {
            if (request === linksRequestRef.current) {
                setLinks([]);
                setError(getErrorMessage(err));
            }
        } finally {
            if (request === linksRequestRef.current) setLoadingLinks(false);
        }
    }, []);

    /** Pide los proyectos; quien la llama prepara `loadingProjects`. */
    const fetchProjects = useCallback(() => (
        axios.get(`${GNS3_API}/projects`)
            .then(({ data }) => {
                setProjects(data);
                const wanted = data.find((project) => project.project_id === initialProjectRef.current);
                initialProjectRef.current = null;
                if (!wanted || projectIdRef.current) return;
                projectIdRef.current = wanted.project_id;
                setProjectId(wanted.project_id);
                if (wanted.status === 'opened') loadLinks(wanted.project_id);
            })
            .catch((err) => setError(getErrorMessage(err)))
            .finally(() => setLoadingProjects(false))
    ), [loadLinks]);

    useEffect(() => {
        fetchProjects();
    }, [fetchProjects]);

    /** Vuelve a consultar los proyectos. */
    const reloadProjects = useCallback(() => {
        setLoadingProjects(true);
        setError(null);
        fetchProjects();
    }, [fetchProjects]);

    /** Vuelve a consultar los enlaces del proyecto elegido. */
    const refreshLinks = useCallback(() => {
        if (projectIdRef.current) loadLinks(projectIdRef.current);
    }, [loadLinks]);

    /**
     * Elige un proyecto y, si está abierto, carga sus enlaces.
     *
     * @param {string} id - Identificador del proyecto, o '' para ninguno.
     */
    const selectProject = useCallback((id) => {
        projectIdRef.current = id;
        linksRequestRef.current++; // invalida cualquier carga en curso
        setProjectId(id);
        setLinkId('');
        setLinks([]);
        setLoadingLinks(false); // la carga invalidada ya no lo hace
        setError(null);

        const project = projects.find((item) => item.project_id === id);
        if (project?.status === 'opened') loadLinks(id);
    }, [projects, loadLinks]);

    /** Abre en GNS3 el proyecto elegido y carga sus enlaces. */
    const openSelectedProject = useCallback(async () => {
        if (!projectId) return;
        setOpening(true);
        setError(null);

        try {
            const { data } = await axios.post(`${GNS3_API}/projects/${projectId}/open`);
            setProjects((current) => current.map((project) => (
                project.project_id === data.project_id ? data : project
            )));
            // El usuario pudo elegir otro proyecto mientras este se abría.
            if (projectIdRef.current === projectId) await loadLinks(projectId);
        } catch (err) {
            if (projectIdRef.current === projectId) setError(getErrorMessage(err));
        } finally {
            setOpening(false);
        }
    }, [projectId, loadLinks]);

    /** Detiene los nodos del proyecto elegido y lo cierra en GNS3. */
    const closeSelectedProject = useCallback(async () => {
        if (!projectId) return;
        setClosing(true);
        setError(null);

        try {
            const { data } = await axios.post(`${GNS3_API}/projects/${projectId}/close`);
            setProjects((current) => current.map((project) => (
                project.project_id === data.project_id ? data : project
            )));
            if (projectIdRef.current === projectId) {
                linksRequestRef.current++; // descarta una carga de enlaces en curso
                setLinks([]);
                setLinkId('');
                setLoadingLinks(false);
            }
        } catch (err) {
            if (projectIdRef.current === projectId) setError(getErrorMessage(err));
        } finally {
            setClosing(false);
        }
    }, [projectId]);

    return {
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
        selectLink: setLinkId,
        openSelectedProject,
        closeSelectedProject,
        refreshLinks,
        reloadProjects,
        // `true` si el enlace elegido se puede capturar ahora mismo
        canCapture: selectedProject?.status === 'opened' && Boolean(selectedLink?.capturable),
    };
}
