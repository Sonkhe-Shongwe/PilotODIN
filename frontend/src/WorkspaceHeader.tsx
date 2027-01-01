import type {ReactNode} from 'react';

export function WorkspaceHeader({title, summary, context, actions}: {
  title: string;
  summary?: string;
  context?: ReactNode;
  actions?: ReactNode;
}) {
  return <header className="heading po-workspace-heading">
    <div className="po-workspace-title">
      <h1>{title}</h1>
      {summary && <p>{summary}</p>}
    </div>
    {(context || actions) && <div className="po-workspace-actions">{context}{actions}</div>}
  </header>;
}
