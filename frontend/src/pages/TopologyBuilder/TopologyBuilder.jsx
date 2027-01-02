import { useRef, useState } from 'react';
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
import CapturePanel from '@components/CapturePanel';
import TopologyHeader from '@pages/TopologyBuilder/components/TopologyHeader';
import TopologyEditor from '@pages/TopologyBuilder/components/TopologyEditor';
import TopologyPreview from '@pages/TopologyBuilder/components/TopologyPreview';
import TopologyDiagramModal from '@pages/TopologyBuilder/components/TopologyDiagramModal';
import BuilderIssues from '@pages/TopologyBuilder/components/BuilderIssues';
import DeviceConfigs from '@pages/TopologyBuilder/components/DeviceConfigs';
import DeployPanel from '@pages/TopologyBuilder/components/DeployPanel';
import LanguageHelp from '@pages/TopologyBuilder/components/LanguageHelp';
import TopologyTour from '@pages/TopologyBuilder/components/TopologyTour';
import { useTopologyDraft } from '@pages/TopologyBuilder/hooks/useTopologyDraft';
import { useTopologyPositions } from '@pages/TopologyBuilder/hooks/useTopologyPositions';
import { useTopologyAnalysis } from '@pages/TopologyBuilder/hooks/useTopologyAnalysis';
import { useDeployJob } from '@pages/TopologyBuilder/hooks/useDeployJob';
import { useTopologyTour } from '@pages/TopologyBuilder/hooks/useTopologyTour';
import { useBuilderRequirements } from '@pages/TopologyBuilder/hooks/useBuilderRequirements';
import { withMissingTemplates } from '@pages/TopologyBuilder/requirements';
import { DEFAULT_TEMPLATE, REPLACE_QUESTION, findTemplate, isReplaceable } from '@pages/TopologyBuilder/templates';
import { countIssues } from '@pages/TopologyBuilder/issues';
import { NO_POSITIONS } from '@pages/TopologyBuilder/draft';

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
 * Si GNS3 no tiene una plantilla que el texto usa (el c7200 no viene con
 * GNS3), se agrega un error en Problemas y no se puede crear hasta que el
 * usuario la agregue (`useBuilderRequirements` vuelve a preguntar solo).
 * La configuración de cada equipo se sigue mostrando: es válida.
 *
 * El texto se guarda en el navegador (`useTopologyDraft`), así que no se
 * pierde al recargar ni al salir de la vista; también las posiciones de
 * los equipos acomodados en el diagrama ampliado (`useTopologyPositions`),
 * que se mandan al analizar y al crear. El despliegue corre en el
 * backend y se retoma al volver.
 *
 * @returns {React.JSX.Element}
 */
function TopologyBuilder() {
    const navigate = useNavigate();
    const editorRef = useRef(null);
    const [text, setText] = useTopologyDraft();
    const [positions, setPositions] = useTopologyPositions();
    const [diagramOpen, setDiagramOpen] = useState(false);
    // la casilla de la ventana ampliada; vale también para el panel
    const [showAddresses, setShowAddresses] = useState(false);
    const { analysis: textAnalysis, error, isCurrent } = useTopologyAnalysis(text, positions);
    const requirements = useBuilderRequirements();
    // el análisis del texto, más un error por cada plantilla que le falta a GNS3
    const analysis = withMissingTemplates(textAnalysis, requirements.missingTemplates);
    const deploy = useDeployJob();

    const focusLine = (line) => editorRef.current?.focusLine(line);

    const loadTemplate = (key) => {
        const template = findTemplate(key);
        if (!template || template.text === text) return;
        if (!isReplaceable(text) && !window.confirm(REPLACE_QUESTION)) return;
        setText(template.text);
        setPositions(NO_POSITIONS); // eran de la topología anterior
    };

    const startDeploy = (startNodes) => {
        deploy.start({ text, start_nodes: startNodes, positions });
    };

    // el recorrido necesita una topología escrita para mostrar los paneles
    const loadExampleIfEmpty = () => {
        if (text.trim()) return;
        setText(DEFAULT_TEMPLATE.text);
        setPositions(NO_POSITIONS);
    };
    const tour = useTopologyTour(loadExampleIfEmpty);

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
                <TopologyHeader
                    onLoadTemplate={loadTemplate}
                    routerImage={requirements.routerImage}
                    onStartTour={tour.startTour}
                    disableTour={tour.run}
                />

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
                                isManual={Object.keys(positions).length > 0}
                                showAddresses={showAddresses}
                                onSelectLine={focusLine}
                                onExpand={() => setDiagramOpen(true)}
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
                        {textAnalysis?.ok && (
                            <CapturePanel title='Configuración de cada equipo' icon={faTerminal}>
                                <DeviceConfigs devices={textAnalysis.devices} />
                            </CapturePanel>
                        )}
                    </div>
                </div>
            </main>
            {diagramOpen && analysis?.devices.length > 0 && (
                <TopologyDiagramModal
                    analysis={analysis}
                    positions={positions}
                    showAddresses={showAddresses}
                    onShowAddressesChange={setShowAddresses}
                    onSave={setPositions}
                    onReset={() => setPositions(NO_POSITIONS)}
                    onClose={() => setDiagramOpen(false)}
                />
            )}
            <TopologyTour
                key={tour.tourKey}
                run={tour.run && !diagramOpen}
                showsConfigs={Boolean(textAnalysis?.ok)}
                onEvent={tour.handleTourEvent}
            />
        </div>
    );
}

export default TopologyBuilder;
