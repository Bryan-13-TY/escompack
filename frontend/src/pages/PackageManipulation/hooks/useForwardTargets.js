import { useCallback, useEffect, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

/**
 * Hace un GET cada vez que cambia `key` (o `url`); `null` no pide nada.
 *
 * Como `useApiGet`, la respuesta se guarda junto con su clave y el estado
 * de carga se deriva comparando claves; la clave lleva un contador para
 * poder volver a pedir la misma URL («Actualizar»).
 *
 * @param {string|null} url - Ruta relativa.
 * @param {number} version - Contador que se aumenta para repetir la petición.
 * @returns {{data: any, error: string|null, isLoading: boolean}}
 */
function useReloadableGet(url, version) {
    const key = url === null ? null : `${url}#${version}`;
    const [result, setResult] = useState({ key: null, data: null, error: null });

    useEffect(() => {
        if (key === null) return undefined;
        const controller = new AbortController();
        axios.get(url, { signal: controller.signal })
            .then((response) => setResult({ key, data: response.data, error: null }))
            .catch((error) => {
                if (axios.isCancel(error)) return;
                setResult({ key, data: null, error: describeApiError(error) });
            });
        return () => controller.abort();
    }, [url, key]);

    const isCurrent = key !== null && result.key === key;
    return {
        data: isCurrent ? result.data : null,
        error: isCurrent ? result.error : null,
        isLoading: key !== null && !isCurrent,
    };
}

/**
 * Hook para elegir el destino de un reenvío: proyecto de GNS3 abierto,
 * nodo iniciado y un puerto Ethernet libre de ese nodo.
 *
 * Los nodos y puertos vienen de `GET /api/forwarding/projects/{id}/targets`.
 * Un proyecto cerrado se abre solo cuando el usuario lo pide. Si al
 * actualizar ya no existe el nodo o el puerto elegido, la elección se
 * olvida sola (se deriva de la lista nueva).
 *
 * @returns {Object} Listas, elección, estados de carga y acciones.
 */
export function useForwardTargets() {
    const [projectsVersion, setProjectsVersion] = useState(0);
    const [targetsVersion, setTargetsVersion] = useState(0);
    const [projectId, setProjectId] = useState('');
    const [nodeId, setNodeId] = useState('');
    const [portKey, setPortKey] = useState('');
    const [opening, setOpening] = useState(false);
    const [openError, setOpenError] = useState(null);

    const projects = useReloadableGet('/api/gns3/projects', projectsVersion);
    const projectList = projects.data ?? [];
    const project = projectList.find((item) => item.project_id === projectId) ?? null;
    const isOpen = project?.status === 'opened';

    const targets = useReloadableGet(
        isOpen ? `/api/forwarding/projects/${projectId}/targets` : null,
        targetsVersion,
    );
    const nodes = targets.data ?? [];
    const node = nodes.find((item) => item.node_id === nodeId) ?? null;
    const port = node?.ports.find((item) => portKeyOf(item) === portKey) ?? null;

    const selectProject = useCallback((id) => {
        setProjectId(id);
        setNodeId('');
        setPortKey('');
        setOpenError(null);
    }, []);

    const selectNode = useCallback((id) => {
        setNodeId(id);
        setPortKey('');
    }, []);

    const openProject = useCallback(async () => {
        if (!projectId) return;
        setOpening(true);
        setOpenError(null);
        try {
            await axios.post(`/api/gns3/projects/${projectId}/open`);
            setProjectsVersion((version) => version + 1);
        } catch (error) {
            setOpenError(describeApiError(error));
        } finally {
            setOpening(false);
        }
    }, [projectId]);

    return {
        projects: projectList,
        nodes,
        project,
        node,
        // un puerto ocupado no sirve aunque haya quedado elegido
        port: port?.free ? port : null,
        projectId: project ? projectId : '',
        nodeId: node ? nodeId : '',
        portKey: port?.free ? portKey : '',
        isOpen,
        loadingProjects: projects.isLoading,
        loadingTargets: targets.isLoading,
        opening,
        error: openError ?? projects.error ?? targets.error,
        selectProject,
        selectNode,
        selectPort: setPortKey,
        openProject,
        reloadProjects: () => setProjectsVersion((version) => version + 1),
        reloadTargets: () => setTargetsVersion((version) => version + 1),
    };
}

/**
 * Clave de un puerto para un `<select>`: `adaptador/puerto`.
 *
 * @param {{adapter_number: number, port_number: number}} port - Puerto de GNS3.
 * @returns {string}
 */
export function portKeyOf(port) {
    return `${port.adapter_number}/${port.port_number}`;
}
