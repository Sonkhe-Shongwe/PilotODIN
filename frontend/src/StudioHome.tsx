import {
  ArrowRight, BarChart3, BrainCircuit, ChevronRight, CircleAlert, Database, FlaskConical,
  FolderOpen, Lightbulb, Plus, ShieldCheck, Target, WandSparkles,
} from 'lucide-react';
import type {Project} from './api';
import {WorkspaceHeader} from './WorkspaceHeader';

type Destination='overview'|'master'|'understand'|'quality'|'explore'|'prepare'|'model'|'evaluate'|'predict'|'assistant'|'ai_settings';
type Props={project:Project;version:number;projects:{id:string;name:string;filename:string}[];onGo:(dest:Destination)=>void;onNew:()=>void;onOpenProject:(id:string)=>void;onResume:(id:string)=>Promise<void>;onAI:()=>void};

const shortcuts = [
  {id:'quality', label:'Review quality', detail:'Find issues and review corrections', icon:ShieldCheck},
  {id:'prepare', label:'Prepare a model', detail:'Choose a target and review predictors', icon:FlaskConical},
  {id:'master', label:'Open Master Modes', detail:'Guided analyst and scientist workflows', icon:WandSparkles},
] as const;

const percent = new Intl.NumberFormat('en-ZA', {style:'percent', maximumFractionDigits:1});

export function StudioHome({project,version,projects,onGo,onNew,onOpenProject,onResume,onAI}:Props) {
  const profile = project.profile;
  const latest = project.experiments[0];
  const cells = profile.rows * profile.columns_count;
  const filledCells = cells - profile.missing_cells;
  const fill = cells > 0 && filledCells >= 0 && filledCells <= cells ? filledCells / cells : null;
  const issues = [
    ...(profile.missing_cells > 0 ? [{label:`${profile.missing_cells.toLocaleString()} missing cells`, detail:'Inspect affected fields and records', icon:CircleAlert, route:'quality' as const}] : []),
    ...profile.warnings.slice(0,2).map(detail => ({label:detail.split(':')[0] || 'Dataset warning', detail, icon:Lightbulb, route:'understand' as const})),
    ...(profile.target_candidates.length ? [{label:'Possible prediction targets', detail:profile.target_candidates.slice(0,2).join(', '), icon:Target, route:'prepare' as const}] : []),
  ];
  const otherProjects = projects.filter(item => item.id !== project.id).slice(0,2);

  return <div className="po-home">
    <WorkspaceHeader title="Analysis command centre" actions={<button type="button" className="btn" onClick={onNew}><Plus size={16} aria-hidden="true"/> Import dataset</button>}/>
    <section className="po-home-console" aria-labelledby="po-home-current-title">
      <div className="po-home-matrix" aria-hidden="true"/>
      <div className="po-home-project">
        <div className="po-home-project-label"><Database size={16} aria-hidden="true"/> Active project</div>
        <h2 id="po-home-current-title">{project.name.replaceAll('_',' ')}</h2>
        <p className="po-home-source"><span>{project.filename}</span><span>Working v{version}</span></p>
        <button type="button" className="btn primary" onClick={() => onGo('explore')}><BarChart3 size={16} aria-hidden="true"/> Explore current data <ArrowRight size={16} aria-hidden="true"/></button>
      </div>
      <div className="po-home-completeness">
        <h3>Filled cells</h3>
        {fill === null ? <p>Completeness unavailable</p> : <>
          <strong>{fill >= .9995 && fill < 1 ? `<${percent.format(1)}` : percent.format(fill)}</strong>
          <meter aria-label="Filled cells" min={0} max={cells} value={filledCells} aria-valuetext={`${filledCells.toLocaleString()} of ${cells.toLocaleString()} cells filled`}/>
          <p>{filledCells.toLocaleString()} of {cells.toLocaleString()} cells</p>
        </>}
      </div>
      <dl className="po-home-stats">
        <div><dt>Records</dt><dd>{profile.rows.toLocaleString()}</dd></div>
        <div><dt>Fields</dt><dd>{profile.columns_count.toLocaleString()}</dd></div>
        <div><dt>Missing cells</dt><dd className={profile.missing_cells>0?'po-home-missing':undefined}>{profile.missing_cells.toLocaleString()}</dd></div>
        <div><dt>Duplicate records</dt><dd>{profile.duplicate_rows.toLocaleString()}</dd></div>
      </dl>
    </section>

    <div className="po-home-grid">
      <div className="po-home-work">
        <section className="po-home-section" aria-labelledby="po-home-next-title">
          <h2 id="po-home-next-title">Continue analysis</h2>
          <div className="po-home-workflows">
            {shortcuts.map(({id,label,detail,icon: Icon}) => <button type="button" className="po-home-row" key={id} onClick={() => onGo(id)}>
              <Icon size={18} aria-hidden="true"/><span><strong>{label}</strong><small>{detail}</small></span><ChevronRight className="po-home-arrow" size={16} aria-hidden="true"/>
            </button>)}
            <button type="button" className="po-home-row" onClick={onAI}><BrainCircuit size={18} aria-hidden="true"/><span><strong>Open ODIN</strong><small>Use this project's dataset context</small></span><ChevronRight className="po-home-arrow" size={16} aria-hidden="true"/></button>
          </div>
        </section>

        <section className="po-home-section po-home-recent" aria-labelledby="po-home-recent-title">
          <h2 id="po-home-recent-title">Recent work</h2>
          {latest && <button type="button" className="po-home-row" onClick={() => void onResume(latest.id)}><FlaskConical size={17} aria-hidden="true"/><span><strong>Resume latest experiment</strong><small>{latest.status} · {new Date(latest.created_at).toLocaleDateString()}</small></span><ChevronRight className="po-home-arrow" size={16} aria-hidden="true"/></button>}
          {otherProjects.map(item => <button type="button" className="po-home-row" key={item.id} onClick={() => onOpenProject(item.id)}><FolderOpen size={17} aria-hidden="true"/><span><strong>{item.name.replaceAll('_',' ')}</strong><small>{item.filename}</small></span><ChevronRight className="po-home-arrow" size={16} aria-hidden="true"/></button>)}
          {!latest && !otherProjects.length && <p>No saved experiments or other projects yet.</p>}
        </section>
      </div>
      <section className="po-home-section po-home-findings" aria-labelledby="po-home-review-title">
        <div className="po-home-section-heading"><h2 id="po-home-review-title">Dataset findings</h2><button type="button" onClick={() => onGo('understand')}>Your data <ChevronRight size={15} aria-hidden="true"/></button></div>
        {issues.length ? issues.map(({label,detail,icon: Icon,route},index) => <button type="button" className="po-home-row" key={`${label}-${index}`} onClick={() => onGo(route)}>
          <Icon size={17} aria-hidden="true"/><span><strong>{label}</strong><small>{detail}</small></span><ChevronRight className="po-home-arrow" size={16} aria-hidden="true"/>
        </button>) : <p>No missing cells, profile warnings or suggested targets were reported.</p>}
      </section>
    </div>
  </div>;
}
