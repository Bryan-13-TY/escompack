import { useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
    faCloudArrowUp,
    faCode,
    faDiagramProject,
    faTerminal,
    faTriangleExclamation,
} from '@fortawesome/free-solid-svg-icons';

import { Header } from '@components/Header';
import DotGrid from '@components/DotGrid';
import CapturePanel from '@pages/PackageCapture/components/CapturePanel';
import TopologyHeader from '@pages/TopologyBuilder/components/TopologyHeader';
import TopologyEditor from '@pages/TopologyBuilder/components/TopologyEditor';
import TopologyPreview from '@pages/TopologyBuilder/components/TopologyPreview';
import BuilderIssues from '@pages/TopologyBuilder/components/BuilderIssues';
import DeviceConfigs from '@pages/TopologyBuilder/components/DeviceConfigs';
import DeployPanel from '@pages/TopologyBuilder/components/DeployPanel';
import LanguageHelp from '@pages/TopologyBuilder/components/LanguageHelp';
import { useTopologyDraft } from '@pages/TopologyBuilder/hooks/useTopologyDraft';
import { useTopologyAnalysis } from '@pages/TopologyBuilder/hooks/useTopologyAnalysis';
import { useDeployJob } from '@pages/TopologyBuilder/hooks/useDeployJob';
import { TOPOLOGY_TEMPLATES } from '@pages/TopologyBuilder/templates';
import { countIssues } from '@pages/TopologyBuilder/issues';

import './TopologyBuilder.css';

const NO_ISSUES = [];

/**
 * Resumen del análisis para el header del panel «Texto».
 *
 * @param {Object|null} analysis - Último análisis.
 * @returns {string}
 */
function describeCounts(analysis) {
    if (!analysis) return 'Analizando…';
    const { error, warning } = countIssues(analysis.issues);
    const parts = [
        `${analysis.devices.length} equipos`,
        `${analysis.links.length} enlaces`,
        error ? `${error} ${error === 1 ? 'error' : 'errores'}` : 'sin errores',
    ];
    if (warning) parts.push(`${warning} ${warning === 1 ? 'advertencia' : 'advertencias'}`);
    return parts.join(' · ');
}

/**
 * Componente que renderiza la vista de construcción de topologías.
 *
 * El alumno escribe la topología en el lenguaje descriptivo (o parte de
 * una plantilla). El texto se analiza en el backend mientras escribe: la
 * vista muestra el diagrama, los problemas por línea y la configuración
 * que recibirá cada equipo. Sin errores, «Crear en GNS3» la despliega en
 * un proyecto nuevo y, al terminar, lleva a Captura con ese proyecto.
 *
 * El texto se guarda en el navegador (`useTopologyDraft`), así que no se
 * pierde al recargar ni al salir de la vista. El despliegue corre en el
 * backend y se retoma al volver.
 *
 * @returns {React.JSX.Element}
 */
function TopologyBuilder() {
    const navigate = useNavigate();
    const editorRef = useRef(null);
    const [text, setText] = useTopologyDraft();
    const { analysis, error, isCurrent } = useTopologyAnalysis(text);
    const deploy = useDeployJob();

    const focusLine = (line) => editorRef.current?.focusLine(line);

    const loadTemplate = (key) => {
        const template = TOPOLOGY_TEMPLATES.find((item) => item.key === key);
        if (!template || template.text === text) return;
        const isPristine = !text.trim() || TOPOLOGY_TEMPLATES.some((item) => item.text === text);
        if (!isPristine && !window.confirm('¿Reemplazar el texto actual por la plantilla?')) return;
        setText(template.text);
    };

    const startDeploy = (startNodes) => {
        deploy.start({ text, start_nodes: startNodes });
    };

    const goToCapture = (projectId) => navigate(`/capture?project=${encodeURIComponent(projectId)}`);

    return (
        <div className='topology-builder'>
            <div className='topology-builder__background'>
                <DotGrid
                    baseColor='#172234'
                    activeColor='#1e2c44'
                    shape='circle'
                    dotSize={5}
                    gap={18}
                    proximity={140}
                    strength={1}
                    bounce={0.6}
                    tension={0.4}
                    returnDuration={0.8}
                    shockRadius={320}
                    shockStrength={5}
                    swell={0.8}
                    stretch={0.5}
                    glow={0.5}
                    fade={0.6}
                    intro={true}
                    clickShock={false}
                />
            </div>
            <Header />
            <main className='topology-builder__workspace'>
                <TopologyHeader onLoadTemplate={loadTemplate} />

                <div className='topology-builder__grid'>
                    <div className='topology-builder__column'>
                        <CapturePanel
                            title='Texto'
                            icon={faCode}
                            indicator={(
                                <span className='topology-builder__counts' aria-live='polite'>
                                    {describeCounts(analysis)}
                                </span>
                            )}>
                            <TopologyEditor
                                ref={editorRef}
                                text={text}
                                onChange={setText}
                                issues={analysis?.issues ?? NO_ISSUES}
                            />
                        </CapturePanel>
                        <CapturePanel title='Problemas' icon={faTriangleExclamation}>
                            <BuilderIssues
                                issues={analysis?.issues ?? NO_ISSUES}
                                error={error}
                                onSelectLine={focusLine}
                            />
                        </CapturePanel>
                        <LanguageHelp />
                    </div>

                    <div className='topology-builder__column'>
                        <CapturePanel
                            title='Diagrama'
                            icon={faDiagramProject}
                            indicator={(
                                <span className='topology-builder__name' title={analysis?.name ?? undefined}>
                                    {analysis?.name ?? 'Sin nombre: agrega «topologia "Mi red"»'}
                                </span>
                            )}>
                            <TopologyPreview
                                analysis={analysis}
                                isStale={!isCurrent}
                                onSelectLine={focusLine}
                            />
                        </CapturePanel>
                        <CapturePanel title='Crear en GNS3' icon={faCloudArrowUp}>
                            <DeployPanel
                                analysis={analysis}
                                isCurrent={isCurrent}
                                deploy={deploy}
                                onDeploy={startDeploy}
                                onGoToCapture={goToCapture}
                            />
                        </CapturePanel>
                        {analysis?.ok && (
                            <CapturePanel title='Configuración de cada equipo' icon={faTerminal}>
                                <DeviceConfigs devices={analysis.devices} />
                            </CapturePanel>
                        )}
                    </div>
                </div>
            </main>
        </div>
    );
}

export default TopologyBuilder;
