import type {Results} from './api';

const errorNumber = new Intl.NumberFormat(undefined,{maximumFractionDigits:3});
const signedNumber = new Intl.NumberFormat(undefined,{maximumFractionDigits:1,signDisplay:'exceptZero'});

export function ModelComparison({results,selectedModel}:{results:Results;selectedModel:string|null}){
  const classification=results.task==='classification';
  const scores=results.models.flatMap(model=>model.status==='ready'&&typeof model.cv_metric==='number'&&Number.isFinite(model.cv_metric)
    ? [{key:model.key,name:model.name,score:model.cv_metric}]:[]);
  const baseline=results.baseline_cv;
  if(!scores.length||!Number.isFinite(baseline))return null;

  const scale=classification?1:Math.max(baseline,...scores.map(entry=>entry.score),0)||1;
  const width=(score:number)=>Math.min(100,Math.max(0,score/scale*100));
  const scoreLabel=(score:number)=>classification?`${(score*100).toFixed(1)}%`:errorNumber.format(score);
  const difference=(score:number)=>{
    if(classification)return `${signedNumber.format((score-baseline)*100)} pp`;
    if(baseline>0)return `${signedNumber.format((score-baseline)/baseline*100)}% error`;
    return `${signedNumber.format(score-baseline)} MAE`;
  };
  const rows=[{key:'baseline',name:'Simple baseline',score:baseline},...scores];

  return <section className="model-compare" aria-label="Development cross-validation comparison">
    <div className="po-model-chart-heading">
      <div><h3>Cross-validation comparison</h3><p className="body-muted">{classification
        ? 'Macro F1 on development folds. Higher is better.'
        : 'Mean absolute error on development folds. Lower is better.'}</p></div>
      <p className="po-model-chart-key"><span aria-hidden="true"/> Simple baseline {scoreLabel(baseline)}</p>
    </div>
    <ul className="po-model-chart-rows">
      {rows.map(row=><li key={row.key} className={'model-comparison-row '+(row.key==='baseline'?'baseline':'')}>
        <span className="comparison-label">{row.name}{row.key===selectedModel&&<small>Selected</small>}</span>
        <div className="comparison-track" aria-hidden="true">
          <span style={{width:`${width(row.score)}%`}}/>
          <i style={{insetInlineStart:`${width(baseline)}%`}}/>
        </div>
        <strong>{scoreLabel(row.score)}</strong>
        <span className="po-model-chart-delta">{row.key==='baseline'?'Reference':difference(row.score)}</span>
      </li>)}
    </ul>
    <p className="muted-caption">{classification?'Differences from the baseline are in percentage points.':'Differences compare error against the baseline.'} Model selection uses development folds. The held-out report appears separately.</p>
  </section>;
}
