import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  Clock,
  FileText,
  FlaskConical,
  LoaderCircle,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Square,
  Target,
} from 'lucide-react';
import {
  cancelMasterRun,
  explainMasterGate,
  getMasterRun,
  listMasterRuns,
  notifyOperationsChanged,
  respondMasterGate,
  resumeMasterRun,
  startMasterRun,
} from './api';
import type {
  MasterGate,
  MasterGateCleaning,
  MasterGateExplanation,
  MasterGateModelSelection,
  MasterGatePreflight,
  MasterGateTargetSelection,
  MasterMode,
  MasterRun,
} from './api';
import './master-workspace.css';

type Props = {
  projectId: string;
  projectName: string;
  datasetVersion: number;
  initialMode?: MasterMode;
  onChanged?: () => void;
  onOpenView?: (view: 'explore' | 'quality' | 'evaluate' | 'deliver') => void;
};

const IN_FLIGHT = new Set(['queued', 'running', 'cancel_requested']);

export function MasterWorkspace({
  projectId,
  projectName,
  datasetVersion,
  initialMode = 'master_analyst',
  onChanged,
  onOpenView,
}: Props) {
  const [runs, setRuns] = useState<MasterRun[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [objective, setObjective] = useState('');
  const [autoSafeWhitespace, setAutoSafeWhitespace] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [selectedTarget, setSelectedTarget] = useState('');
  const [selectedIssueIds, setSelectedIssueIds] = useState<Record<string, boolean>>({});
  const [selectedImputeIds, setSelectedImputeIds] = useState<Record<string, boolean>>({});
  const [applySafeFixes, setApplySafeFixes] = useState(true);
  const [splitStrategy, setSplitStrategy] = useState<'random' | 'group' | 'time'>('random');
  const [splitColumn, setSplitColumn] = useState('');
  const [ackRandomSplit, setAckRandomSplit] = useState(false);
  const [selectedModelKey, setSelectedModelKey] = useState('');
  const [gateExplanation, setGateExplanation] = useState<MasterGateExplanation | null>(null);
  const [explainBusy, setExplainBusy] = useState(false);
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeRun = runs.find(r => r.id === activeId) ?? runs[0] ?? null;

  const loadRuns = useCallback(async (selectId?: string) => {
    try {
      const data = await listMasterRuns(projectId);
      setRuns(data.runs);
      setError('');
      if (selectId) setActiveId(selectId);
      else if (data.runs.length && !activeId) setActiveId(data.runs[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load Master workflow runs.');
    } finally {
      setLoading(false);
    }
  }, [projectId, activeId]);

  useEffect(() => {
    setLoading(true);
    setRuns([]);
    setActiveId(null);
    setError('');
    setNotice('');
    void loadRuns();
  }, [projectId]);

  // Clear stale explanation whenever run, gate, or dataset version changes (zero auto-fetch).
  useEffect(() => {
    setGateExplanation(null);
  }, [activeRun?.id, activeRun?.pending_gate?.gate_type, activeRun?.dataset_version]);

  // Keep gate controls synchronized when a new pause gate appears.
  useEffect(() => {
    const gate = activeRun?.pending_gate;
    if (!gate) return;
    if (gate.gate_type === 'cleaning_approval') {
      setApplySafeFixes(Boolean(gate.safe_fixes));
      setSelectedIssueIds({});
      setSelectedImputeIds({});
    } else if (gate.gate_type === 'target_selection') {
      const top = gate.suggestions[0]?.column ?? '';
      setSelectedTarget(prev => (gate.all_columns.includes(prev) ? prev : top));
    } else if (gate.gate_type === 'preflight_plan') {
      const suggested = gate.suggested_split_strategy === 'group' || gate.suggested_split_strategy === 'time'
        ? gate.suggested_split_strategy
        : 'random';
      setSplitStrategy(suggested);
      setSplitColumn(
        gate.suggested_split_column ||
          gate.split_ambiguity.temporal_columns[0] ||
          gate.split_ambiguity.group_columns[0] ||
          '',
      );
      setAckRandomSplit(false);
    } else if (gate.gate_type === 'model_selection') {
      setSelectedModelKey(gate.recommended_model ?? gate.models.find(m => m.status === 'ready')?.key ?? '');
    }
  }, [activeRun?.id, activeRun?.pending_gate?.gate_type, activeRun?.updated_at]);

  // Poll strictly while the active run is in-flight (no overlapping requests).
  useEffect(() => {
    if (pollRef.current) {
      clearTimeout(pollRef.current);
      pollRef.current = null;
    }
    if (!activeRun || !IN_FLIGHT.has(activeRun.status)) return;
    let cancelled = false;
    const tick = async () => {
      try {
        const latest = await getMasterRun(activeRun.id);
        if (cancelled) return;
        setRuns(prev => prev.map(r => (r.id === latest.id ? latest : r)));
        if (!IN_FLIGHT.has(latest.status)) {
          notifyOperationsChanged();
          onChanged?.();
        } else {
          pollRef.current = setTimeout(() => void tick(), 900);
        }
      } catch {
        if (!cancelled) pollRef.current = setTimeout(() => void tick(), 1800);
      }
    };
    pollRef.current = setTimeout(() => void tick(), 650);
    return () => {
      cancelled = true;
      if (pollRef.current) clearTimeout(pollRef.current);
    };
  }, [activeRun?.id, activeRun?.status, onChanged]);

  const upsertRun = (run: MasterRun) => {
    setRuns(prev => [run, ...prev.filter(r => r.id !== run.id)]);
    setActiveId(run.id);
  };

  const handleStart = async (mode: MasterMode) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const created = await startMasterRun(projectId, {
        mode,
        objective: objective.trim() || undefined,
        auto_apply_safe_whitespace: mode === 'master_analyst' ? autoSafeWhitespace : false,
      });
      upsertRun(created);
      notifyOperationsChanged();
      setNotice(
        mode === 'master_analyst'
          ? 'Master Analyst started on the current working dataset.'
          : 'Master Scientist started. It will pause for your explicit target selection.',
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start Master workflow.');
    } finally {
      setBusy(false);
    }
  };

  const handleRespond = async (body: Record<string, unknown>, message?: string) => {
    if (!activeRun) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const updated = await respondMasterGate(activeRun.id, body);
      upsertRun(updated);
      notifyOperationsChanged();
      onChanged?.();
      if (message) setNotice(message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit decision.');
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async (run: MasterRun) => {
    setBusy(true);
    setError('');
    try {
      const res = await cancelMasterRun(run.id);
      upsertRun(res.run);
      notifyOperationsChanged();
      setNotice(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not cancel run.');
    } finally {
      setBusy(false);
    }
  };

  const handleResume = async (run: MasterRun) => {
    setBusy(true);
    setError('');
    try {
      const updated = await resumeMasterRun(run.id);
      upsertRun(updated);
      notifyOperationsChanged();
      setNotice('Resumed workflow from last verified checkpoint.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resume run.');
    } finally {
      setBusy(false);
    }
  };

  const handleExplainGate = async () => {
    if (!activeRun || !activeRun.pending_gate) return;
    setExplainBusy(true);
    setError('');
    try {
      const res = await explainMasterGate(activeRun.id);
      setGateExplanation(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not explain this gate.');
    } finally {
      setExplainBusy(false);
    }
  };

  const renderCleaningGate = (gate: MasterGateCleaning) => {
    const approveIds = Object.entries(selectedIssueIds).filter(([, v]) => v).map(([k]) => k);
    const imputeCols = gate.material_issues
      .filter(i => i.can_impute_median && i.column && selectedImputeIds[i.id])
      .map(i => ({ issue_id: i.id, column: i.column!, strategy: 'median' }));

    return (
      <section className="mw-gate" aria-label="Cleaning approval gate">
        <div className="mw-gate-head">
          <ShieldCheck size={18} aria-hidden="true" />
          <div>
            <h3>Review data quality proposals</h3>
            <p>Policy A1: Nothing is modified without your approval. Original uploaded file stays immutable.</p>
          </div>
        </div>

        {gate.safe_fixes && (
          <label className="mw-safe-box">
            <input
              type="checkbox"
              checked={applySafeFixes}
              onChange={e => setApplySafeFixes(e.target.checked)}
            />
            <span>
              <strong>Apply {gate.safe_fixes.count} safe whitespace fix{gate.safe_fixes.count === 1 ? '' : 'es'}</strong>
              <small>
                {gate.safe_fixes.changed_cells} cell{gate.safe_fixes.changed_cells === 1 ? '' : 's'} in{' '}
                {gate.safe_fixes.columns.join(', ')} (reversible working version)
              </small>
            </span>
          </label>
        )}

        {gate.material_issues.length > 0 && (
          <div className="mw-issue-list">
            <h4>Material findings requiring explicit review</h4>
            {gate.material_issues.map(issue => (
              <div className="mw-issue-row" key={issue.id}>
                <div>
                  <strong>{issue.title}{issue.column ? ` · ${issue.column}` : ''}</strong>
                  <small>{issue.affected_rows.toLocaleString()} rows — {issue.explanation}</small>
                </div>
                <div className="mw-issue-action">
                  {issue.can_approve_proposal && (
                    <label>
                      <input
                        type="checkbox"
                        checked={Boolean(selectedIssueIds[issue.id])}
                        onChange={e => setSelectedIssueIds(prev => ({ ...prev, [issue.id]: e.target.checked }))}
                      />
                      <span>Approve</span>
                    </label>
                  )}
                  {issue.can_impute_median && (
                    <label>
                      <input
                        type="checkbox"
                        checked={Boolean(selectedImputeIds[issue.id])}
                        onChange={e => setSelectedImputeIds(prev => ({ ...prev, [issue.id]: e.target.checked }))}
                      />
                      <span>Median impute</span>
                    </label>
                  )}
                  {!issue.can_approve_proposal && !issue.can_impute_median && (
                    <span className="mw-tag">Review only</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="mw-gate-actions">
          <button
            type="button"
            className="btn primary"
            disabled={busy || (!applySafeFixes && !approveIds.length && !imputeCols.length)}
            onClick={() =>
              void handleRespond(
                {
                  action: 'apply_proposals',
                  apply_safe_fixes: Boolean(gate.safe_fixes && applySafeFixes),
                  approve_issue_ids: approveIds,
                  impute_columns: imputeCols,
                },
                'Approved cleaning changes submitted.',
              )
            }
          >
            Approve selected & continue <ArrowRight size={15} />
          </button>
          <button
            type="button"
            className="btn ghost"
            disabled={busy}
            onClick={() => void handleRespond({ action: 'continue_unchanged' }, 'Continuing with current dataset unchanged.')}
          >
            Continue without changes
          </button>
        </div>
      </section>
    );
  };

  const renderTargetGate = (gate: MasterGateTargetSelection) => (
    <section className="mw-gate" aria-label="Target selection gate">
      <div className="mw-gate-head">
        <Target size={18} aria-hidden="true" />
        <div>
          <h3>Explicit target selection required</h3>
          <p>Target Intelligence ranks hypotheses only — no model is trained until you choose a target.</p>
        </div>
      </div>

      {gate.abstained && (
        <div className="mw-warn" role="status">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{gate.abstention_reason || 'No supported prediction target was found in this dataset.'}</span>
        </div>
      )}

      {gate.suggestions.length > 0 && (
        <div className="mw-candidate-list">
          {gate.suggestions.map(item => (
            <label className={`mw-candidate ${selectedTarget === item.column ? 'selected' : ''}`} key={item.column}>
              <input
                type="radio"
                name="master-target"
                checked={selectedTarget === item.column}
                onChange={() => setSelectedTarget(item.column)}
              />
              <div>
                <strong>{item.column}</strong>
                {item.task_hypothesis && <span className="mw-tag">{item.task_hypothesis}</span>}
                {item.question && <small>{item.question}</small>}
              </div>
            </label>
          ))}
        </div>
      )}

      <div className="mw-manual-target">
        <label htmlFor="mw-target-select">Or choose any column explicitly</label>
        <select
          id="mw-target-select"
          value={selectedTarget}
          onChange={e => setSelectedTarget(e.target.value)}
        >
          <option value="">— Select target column —</option>
          {gate.all_columns.map(col => (
            <option key={col} value={col}>{col}</option>
          ))}
        </select>
      </div>

      <div className="mw-gate-actions">
        <button
          type="button"
          className="btn primary"
          disabled={busy || !selectedTarget}
          onClick={() =>
            void handleRespond(
              { action: 'select_target', target: selectedTarget },
              `Target '${selectedTarget}' confirmed. Checking split strategy and risks.`,
            )
          }
        >
          Use '{selectedTarget || 'target'}' & continue <ArrowRight size={15} />
        </button>
        <button
          type="button"
          className="btn ghost"
          disabled={busy}
          onClick={() =>
            void handleRespond(
              { action: 'abstain', reason: gate.abstention_reason || 'No suitable prediction target selected.' },
              'Abstained cleanly from predictive modelling.',
            )
          }
        >
          Abstain (no model)
        </button>
      </div>
    </section>
  );

  const renderPreflightGate = (gate: MasterGatePreflight) => (
    <section className="mw-gate" aria-label="Split and feature pre-flight gate">
      <div className="mw-gate-head">
        <Sparkles size={18} aria-hidden="true" />
        <div>
          <h3>Confirm validation split & feature policy</h3>
          <p>
            Policy A3: Auto-excluded {gate.auto_excluded.length} high-risk/invalid column
            {gate.auto_excluded.length === 1 ? '' : 's'}. Ambiguous date or group columns were detected.
          </p>
        </div>
      </div>

      <div className="mw-preflight-grid">
        <label>
          <span>Split strategy</span>
          <select
            value={splitStrategy}
            onChange={e => setSplitStrategy(e.target.value as 'random' | 'group' | 'time')}
          >
            <option value="random">Random 80/20 (acknowledge below)</option>
            <option value="time">Time-based split</option>
            <option value="group">Group split (repeated entities)</option>
          </select>
        </label>
        {splitStrategy !== 'random' && (
          <label>
            <span>Split column</span>
            <select value={splitColumn} onChange={e => setSplitColumn(e.target.value)}>
              <option value="">— Choose column —</option>
              {[...gate.split_ambiguity.temporal_columns, ...gate.split_ambiguity.group_columns].map(col => (
                <option key={col} value={col}>{col}</option>
              ))}
            </select>
          </label>
        )}
      </div>

      {splitStrategy === 'random' && (
        <label className="mw-safe-box">
          <input
            type="checkbox"
            checked={ackRandomSplit}
            onChange={e => setAckRandomSplit(e.target.checked)}
          />
          <span>
            <strong>Confirm random split is appropriate</strong>
            <small>No temporal look-ahead or repeated entity leakage across rows.</small>
          </span>
        </label>
      )}

      {gate.auto_excluded.length > 0 && (
        <p className="mw-muted">
          Auto-excluded: {gate.auto_excluded.map(item => `${item.column} (${item.reason})`).join(', ')}
        </p>
      )}

      <div className="mw-gate-actions">
        <button
          type="button"
          className="btn primary"
          disabled={busy || (splitStrategy === 'random' ? !ackRandomSplit : !splitColumn)}
          onClick={() =>
            void handleRespond({
              action: 'confirm_preflight',
              split_strategy: splitStrategy,
              split_column: splitStrategy === 'random' ? null : splitColumn,
              acknowledge_random_split: splitStrategy === 'random' && ackRandomSplit,
            })
          }
        >
          Confirm & run cross-validation <ArrowRight size={15} />
        </button>
        <button type="button" className="btn ghost" disabled={busy} onClick={() => void handleRespond({ action: 'abstain' })}>
          Stop without training
        </button>
      </div>
    </section>
  );

  const renderModelSelectionGate = (gate: MasterGateModelSelection) => (
    <section className="mw-gate" aria-label="Model selection and holdout lock gate">
      <div className="mw-gate-head">
        <Activity size={18} aria-hidden="true" />
        <div>
          <h3>Confirm model before one-time holdout test</h3>
          <p>
            Policy A2: Development CV finished ({gate.metric_label}; baseline{' '}
            {typeof gate.baseline_cv === 'number' ? gate.baseline_cv.toFixed(4) : 'n/a'}). The holdout set is still untouched.
          </p>
        </div>
      </div>

      {gate.warning && (
        <div className="mw-warn" role="status">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{gate.warning}</span>
        </div>
      )}

      <div className="mw-candidate-list">
        {gate.models.map(m => (
          <label
            className={`mw-candidate ${selectedModelKey === m.key ? 'selected' : ''} ${m.status !== 'ready' ? 'disabled' : ''}`}
            key={m.key}
          >
            <input
              type="radio"
              name="master-model"
              disabled={m.status !== 'ready'}
              checked={selectedModelKey === m.key}
              onChange={() => setSelectedModelKey(m.key)}
            />
            <div>
              <strong>
                {m.label}
                {gate.recommended_model === m.key && <span className="mw-tag">Top CV</span>}
              </strong>
              <small>
                {m.status === 'ready' && typeof m.cv_metric === 'number'
                  ? `CV ${gate.metric_label}: ${m.cv_metric.toFixed(4)}`
                  : m.error || m.status}
              </small>
            </div>
          </label>
        ))}
      </div>

      <div className="mw-gate-actions">
        <button
          type="button"
          className="btn primary"
          disabled={busy || !selectedModelKey}
          onClick={() =>
            void handleRespond(
              { action: 'confirm_holdout', model_key: selectedModelKey },
              `Evaluating '${selectedModelKey}' on untouched holdout and assembling report.`,
            )
          }
        >
          Lock holdout evaluation & build report <ArrowRight size={15} />
        </button>
        <button
          type="button"
          className="btn ghost"
          disabled={busy}
          onClick={() =>
            void handleRespond(
              { action: 'stop_without_holdout' },
              'Stopped cleanly with untouched holdout.',
            )
          }
        >
          Keep holdout untouched
        </button>
      </div>
    </section>
  );

  const renderGate = (gate: MasterGate) => {
    switch (gate.gate_type) {
      case 'cleaning_approval':
        return renderCleaningGate(gate);
      case 'target_selection':
        return renderTargetGate(gate);
      case 'preflight_plan':
        return renderPreflightGate(gate);
      case 'model_selection':
        return renderModelSelectionGate(gate);
    }
  };

  return (
    <div className="mw-root">
      <details className="mw-launch" open={activeRun?.status!=='completed'}>
        <summary>Start a Master workflow</summary>
        <div className="mw-objective-bar">
          <label htmlFor="mw-objective">Optional run note for {projectName.replaceAll('_', ' ')} (v{datasetVersion})</label>
          <input
            id="mw-objective"
            type="text"
            maxLength={350}
            placeholder="e.g. Q4 revenue quality audit and baseline exploration"
            value={objective}
            onChange={e => setObjective(e.target.value)}
          />
          <button type="button" className="btn ghost" onClick={() => void loadRuns()} disabled={loading}>
            <RefreshCw size={14} aria-hidden="true" /> Refresh runs
          </button>
        </div>

        <div className="mw-launch-grid">
          <article className={`mw-card ${initialMode === 'master_analyst' ? 'accent' : ''}`}>
            <div className="mw-card-head">
              <span className="mw-icon mw-icon-analyst"><BarChart3 size={20} aria-hidden="true" /></span>
              <div>
                <h2>Master Analyst</h2>
                <small>Profile → Quality approval → Verified analysis → Report</small>
              </div>
            </div>
            <p>Runs deterministic profiling, stages cleaning proposals for approval, saves verified charts, and produces a checksummed report.</p>
            <label className="mw-optin">
              <input
                type="checkbox"
                checked={autoSafeWhitespace}
                onChange={e => setAutoSafeWhitespace(e.target.checked)}
              />
              <span>Opt in: auto-apply safe reversible whitespace trimming on a new working version</span>
            </label>
            <button
              type="button"
              className="btn primary"
              disabled={busy}
              onClick={() => void handleStart('master_analyst')}
            >
              <Play size={15} aria-hidden="true" /> Run Master Analyst
            </button>
          </article>

          <article className={`mw-card ${initialMode === 'master_scientist' ? 'accent' : ''}`}>
            <div className="mw-card-head">
              <span className="mw-icon mw-icon-scientist"><FlaskConical size={20} aria-hidden="true" /></span>
              <div>
                <h2>Master Scientist</h2>
                <small>Target approval → Split review → Cross-validation → Locked holdout</small>
              </div>
            </div>
            <p>Reviews target hypotheses, checks leakage and split choices, compares admitted models, and locks the holdout after explicit selection.</p>
            <button
              type="button"
              className="btn primary"
              disabled={busy}
              onClick={() => void handleStart('master_scientist')}
            >
              <FlaskConical size={15} aria-hidden="true" /> Run Master Scientist
            </button>
          </article>
        </div>
      </details>

      {error && <div className="mw-alert mw-alert-error" role="alert">{error}</div>}
      {notice && <div className="mw-alert mw-alert-ok" role="status">{notice}</div>}

      <div className="mw-layout">
        <aside className="mw-runs-list" aria-label="Master workflow history">
          <h3>Runs ({runs.length})</h3>
          {loading && <p className="mw-muted">Loading workflow history…</p>}
          {!loading && runs.length === 0 && <p className="mw-muted">No Master runs yet for this project.</p>}
          {runs.map(run => (
            <button
              type="button"
              key={run.id}
              className={`mw-run-item ${activeRun?.id === run.id ? 'active' : ''}`}
              aria-pressed={activeRun?.id === run.id}
              onClick={() => setActiveId(run.id)}
            >
              <span className="mw-run-title">
                {run.mode === 'master_analyst' ? <BrainCircuit size={14} /> : <FlaskConical size={14} />}
                {run.mode === 'master_analyst' ? 'Master Analyst' : 'Master Scientist'}
              </span>
              <span className={`mw-pill mw-pill-${run.status}`}>{run.stage_label}</span>
              <small>v{run.dataset_version} · {run.steps.length} step{run.steps.length === 1 ? '' : 's'}</small>
            </button>
          ))}
        </aside>

        <div className="mw-detail">
          {!activeRun ? (
            <div className="mw-empty">
              <Sparkles size={26} aria-hidden="true" />
              <h3>Start a Master workflow above</h3>
              <p>Every step is checkpointed in SQLite, visible in the Task Centre, and preserves your original file untouched.</p>
            </div>
          ) : (
            <>
              <div className="mw-detail-head">
                <div>
                  <span className="mw-kicker">
                    {activeRun.mode === 'master_analyst' ? 'MASTER ANALYST' : 'MASTER SCIENTIST'} · v{activeRun.dataset_version}
                  </span>
                  <h2>{activeRun.stage_label}</h2>
                  {activeRun.stop_reason && <p className="mw-muted">{activeRun.stop_reason}</p>}
                  {activeRun.last_error && <p className="mw-alert mw-alert-error">{activeRun.last_error}</p>}
                </div>
                <div className="mw-head-actions">
                  {IN_FLIGHT.has(activeRun.status) && <LoaderCircle size={18} className="spin" aria-label="Running" />}
                  {(activeRun.status === 'interrupted' || activeRun.status === 'failed' || activeRun.status === 'waiting_for_resources') && !activeRun.is_stale && (
                    <button type="button" className="btn primary" disabled={busy} onClick={() => void handleResume(activeRun)}>
                      <Play size={14} /> Resume
                    </button>
                  )}
                  {(IN_FLIGHT.has(activeRun.status) || activeRun.status === 'waiting_for_approval') && (
                    <button type="button" className="btn ghost" disabled={busy} onClick={() => void handleCancel(activeRun)}>
                      <Square size={13} /> Cancel
                    </button>
                  )}
                </div>
              </div>

              {activeRun.pending_gate && (
                <>
                  <div className="mw-explain-row">
                    <button
                      type="button"
                      className="btn ghost mw-explain-btn"
                      disabled={explainBusy || busy}
                      onClick={() => void handleExplainGate()}
                    >
                      <Sparkles size={14} aria-hidden="true" />
                      {explainBusy ? 'Preparing the gate explanation and checking local model admission…' : 'Explain this gate'}
                    </button>
                    {gateExplanation && (
                      <div className="mw-gate-explain" role="status">
                        <p>{gateExplanation.explanation}</p>
                        <div className="mw-explain-badges">
                          <span className="mw-tag">Tier {gateExplanation.tier}</span>
                          {gateExplanation.verified && <span className="mw-tag">Verified</span>}
                          {gateExplanation.cache_hit && <span className="mw-tag">Cached</span>}
                        </div>
                      </div>
                    )}
                  </div>
                  {renderGate(activeRun.pending_gate)}
                </>
              )}

              {activeRun.status === 'completed' && activeRun.result && (
                <section className="mw-result" aria-label="Workflow result">
                  <div className="mw-result-head">
                    <CheckCircle2 size={19} aria-hidden="true" />
                    <h3>
                      {Boolean(activeRun.result.abstained)
                        ? 'Completed with no model trained'
                        : activeRun.report_id
                          ? 'Completed — checksummed report ready'
                          : 'Completed'}
                    </h3>
                  </div>
                  <p className="mw-result-context">Working v{activeRun.dataset_version} · {activeRun.steps.length} recorded checkpoints</p>
                  {Boolean(activeRun.result.report_sha256) && (
                    <p className="mw-muted">
                      Report revision {String(activeRun.result.report_revision ?? 1)} · SHA-256{' '}
                      <code>{String(activeRun.result.report_sha256).slice(0, 16)}…</code>
                    </p>
                  )}
                  {Boolean(activeRun.result.reason) && <p>{String(activeRun.result.reason)}</p>}
                  <div className="mw-gate-actions">
                    {activeRun.report_id && onOpenView && (
                      <button type="button" className="btn primary" onClick={() => onOpenView('deliver')}>
                        <FileText size={15} /> Open in Deliver
                      </button>
                    )}
                    {activeRun.mode === 'master_analyst' && onOpenView && (
                      <button type="button" className="btn ghost" onClick={() => onOpenView('explore')}>
                        <BarChart3 size={15} /> Open Explore
                      </button>
                    )}
                    {activeRun.experiment_id && onOpenView && (
                      <button type="button" className="btn ghost" onClick={() => onOpenView('evaluate')}>
                        <Activity size={15} /> Open Evaluate
                      </button>
                    )}
                  </div>
                </section>
              )}

              <section className="mw-steps" aria-label="Verified workflow checkpoints">
                  <h3>Recorded checkpoints</h3>
                {activeRun.steps.length === 0 ? (
                  <p className="mw-muted">Waiting for first checkpoint…</p>
                ) : (
                  <ol>
                    {activeRun.steps.map(step => (
                      <li key={step.id}>
                        <span className="mw-step-num">{step.ordinal}</span>
                        <div>
                          <strong>{step.title}</strong>
                          <small>
                            <Clock size={11} aria-hidden="true" /> Working v{step.dataset_version}
                          </small>
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
