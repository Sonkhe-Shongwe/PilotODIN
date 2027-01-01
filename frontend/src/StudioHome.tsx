import {ArrowRight, BarChart3, BrainCircuit, CircleAlert, FileSpreadsheet, FlaskConical, FolderOpen, Lightbulb, Plus, ShieldCheck, Target, WandSparkles} from 'lucide-react';
import type {Project} from './api';
import {WorkspaceHeader} from './WorkspaceHeader';

type Destination='overview'|'master'|'understand'|'quality'|'explore'|'prepare'|'model'|'evaluate'|'predict'|'assistant'|'ai_settings';
type Props={project:Project;version:number;projects:{id:string;name:string;filename:string}[];onGo:(dest:Destination)=>void;onNew:()=>void;onOpenProject:(id:string)=>void;onResume:(id:string)=>Promise<void>;onAI:()=>void};

const shortcuts = [
  {id:'explore', label:'Explore data', detail:'Build charts and inspect relationships', icon:BarChart3},
  {id:'quality', label:'Review quality', detail:'Investigate findings and review corrections', icon:ShieldCheck},
  {id:'prepare', label:'Prepare a model', detail:'Choose a target and review its predictors', icon:FlaskConical},
  {id:'master', label:'Open Master Modes', detail:'Use guided analyst or scientist workflows', icon:WandSparkles},
] as const;

export function StudioHome({project,version,projects,onGo,onNew,onOpenProject,onResume,onAI}:Props) {
  const profile = project.profile;
  const latest = project.experiments[0];
  const issues = [
    ...(profile.missing_cells > 0 ? [{label:`${profile.missing_cells.toLocaleString()} missing cells`, detail:'Check which fields and records are affected', icon:CircleAlert, route:'quality' as const}] : []),
    ...profile.warnings.slice(0,2).map(detail => ({label:detail.split(':')[0] || 'Dataset warning', detail, icon:Lightbulb, route:'understand' as const})),
    ...(profile.target_candidates.length ? [{label:'Possible prediction targets', detail:profile.target_candidates.slice(0,2).join(', '), icon:Target, route:'prepare' as const}] : []),
  ];
  const otherProjects = projects.filter(item => item.id !== project.id).slice(0,2);
  return <div className="po-home">
    <WorkspaceHeader title="Home" summary="Resume work or choose the next step for this dataset." actions={<button type="button" className="btn" onClick={onNew}><Plus size={16} aria-hidden="true"/> Import dataset</button>}/>
    <section className="panel po-home-project" aria-labelledby="po-home-current-title">
      <div className="po-home-project-heading">
        <span className="po-home-project-icon"><FileSpreadsheet size={22} aria-hidden="true"/></span>
        <div><h2 id="po-home-current-title">{project.name.replaceAll('_',' ')}</h2><p>{project.filename} · Working v{version}</p></div>
        <button type="button" className="btn primary" onClick={() => onGo('explore')}>Explore current data <ArrowRight size={16} aria-hidden="true"/></button>
      </div>
      <dl className="po-home-stats">
        <div><dt>Records</dt><dd>{profile.rows.toLocaleString()}</dd></div>
        <div><dt>Fields</dt><dd>{profile.columns_count.toLocaleString()}</dd></div>
        <div><dt>Missing cells</dt><dd>{profile.missing_cells.toLocaleString()}</dd></div>
        <div><dt>Duplicate records</dt><dd>{profile.duplicate_rows.toLocaleString()}</dd></div>
      </dl>
    </section>
    <div className="po-home-grid">
      <section className="panel po-home-actions" aria-labelledby="po-home-next-title">
        <h2 id="po-home-next-title">Continue analysis</h2>
        {shortcuts.map(({id,label,detail,icon: Icon}) => <button type="button" className="po-home-row" key={id} onClick={() => onGo(id)}>
          <Icon size={19} aria-hidden="true"/><span><strong>{label}</strong><small>{detail}</small></span><ArrowRight size={16} aria-hidden="true"/>
        </button>)}
        <button type="button" className="po-home-row" onClick={onAI}><BrainCircuit size={19} aria-hidden="true"/><span><strong>Open ODIN for this project</strong><small>Inspect the current dataset context</small></span><ArrowRight size={16} aria-hidden="true"/></button>
      </section>
      <div>
        <section className="panel po-home-actions" aria-labelledby="po-home-review-title">
          <h2 id="po-home-review-title">Dataset findings</h2>
          {issues.length ? issues.map(({label,detail,icon: Icon,route},index) => <button type="button" className="po-home-row" key={`${label}-${index}`} onClick={() => onGo(route)}>
            <Icon size={17} aria-hidden="true"/><span><strong>{label}</strong><small>{detail}</small></span><ArrowRight size={16} aria-hidden="true"/>
          </button>) : <p>No immediate structural flags were detected.</p>}
        </section>
        <section className="panel po-home-actions" aria-labelledby="po-home-recent-title">
          <h2 id="po-home-recent-title">Recent work</h2>
          {latest && <button type="button" className="po-home-row" onClick={() => void onResume(latest.id)}><FlaskConical size={17} aria-hidden="true"/><span><strong>Resume latest experiment</strong><small>{latest.status} · {new Date(latest.created_at).toLocaleDateString()}</small></span><ArrowRight size={16} aria-hidden="true"/></button>}
          {otherProjects.map(item => <button type="button" className="po-home-row" key={item.id} onClick={() => onOpenProject(item.id)}><FolderOpen size={17} aria-hidden="true"/><span><strong>{item.name.replaceAll('_',' ')}</strong><small>{item.filename}</small></span><ArrowRight size={16} aria-hidden="true"/></button>)}
          {!latest && !otherProjects.length && <p>No saved experiments or other projects yet.</p>}
        </section>
      </div>
    </div>
  </div>;
}
