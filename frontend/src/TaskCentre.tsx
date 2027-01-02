import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';
import {
  Activity,
  AlertCircle,
  BrainCircuit,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  ExternalLink,
  FlaskConical,
  LoaderCircle,
  Play,
  RefreshCw,
  Square,
  X,
} from 'lucide-react';
import {
  cancelOperation,
  listOperations,
  notifyOperationsChanged,
  OPERATIONS_CHANGED_EVENT,
  resumeOperation,
} from './api';
import type { OperationRecord, OperationsListResponse } from './api';
import {
  adaptivePollIntervalMs,
  createOperationsPoller,
  filterOperations,
  formatElapsed,
  heavyLaneSummary,
  partitionOperations,
  statusPresentation,
} from './taskCentreState';
import type { OperationsPoller, TaskScopeFilter } from './taskCentreState';
import './task-centre.css';

type Props = {
  currentProjectId: string;
  onClose: () => void;
  onOpenTarget: (projectId: string, view: 'evaluate' | 'investigate' | 'master') => void;
  onSnapshot?: (snapshot: OperationsListResponse) => void;
};

/** Global Task Centre drawer projecting durable SQLite operations with no fake % or ETAs. */
export function TaskCentre({ currentProjectId, onClose, onOpenTarget, onSnapshot }: Props) {
  const [snapshot, setSnapshot] = useState<OperationsListResponse | null>(null);
  const [scope, setScope] = useState<TaskScopeFilter>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionMessage, setActionMessage] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLElement | null>(null);
  const pollerRef = useRef<OperationsPoller | null>(null);
  const onSnapshotRef = useRef(onSnapshot);
  onSnapshotRef.current = onSnapshot;
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const refresh = useCallback(() => {
    pollerRef.current?.triggerNow(true);
  }, []);

  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeButtonRef.current?.focus();
    const poller = createOperationsPoller({
      fetchSnapshot: signal => listOperations({ limit: 50 }, { signal }),
      onData: data => {
        setSnapshot(data);
        setError('');
        setLoading(false);
        onSnapshotRef.current?.(data);
      },
      onError: err => {
        setError(err instanceof Error ? err.message : 'Could not load task status.');
        setLoading(false);
      },
      isHidden: () => typeof document !== 'undefined' && document.hidden,
      getIntervalMs: snap => adaptivePollIntervalMs(snap, true),
    });
    pollerRef.current = poller;
    poller.start();
    const onChanged = () => {
      poller.triggerNow(true);
    };
    const onVisibility = () => {
      poller.onVisibilityChange();
    };
    const onEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
      }
    };
    window.addEventListener(OPERATIONS_CHANGED_EVENT, onChanged);
    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('keydown', onEscape);
    return () => {
      poller.stop();
      pollerRef.current = null;
      window.removeEventListener(OPERATIONS_CHANGED_EVENT, onChanged);
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('keydown', onEscape);
      if (opener?.isConnected) opener.focus();
    };
  }, []);

  const onKeyDown = (event: ReactKeyboardEvent<HTMLElement>) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key !== 'Tab' || !dialogRef.current) return;
    const focusables = Array.from(
      dialogRef.current.querySelectorAll<HTMLElement>('button:not([disabled]), a[href], [tabindex="0"]'),
    ).filter(el => el.getClientRects().length > 0);
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const handleCancel = async (op: OperationRecord) => {
    setBusyId(op.operation_id);
    setActionMessage('');
    setError('');
    try {
      const res = await cancelOperation(op.kind, op.id);
      setActionMessage(
        res.message ||
          (res.settled === true && res.status === 'cancelled'
            ? 'Operation cancelled and resources released.'
            : 'Cancellation requested; waiting for the worker to stop and release resources.'),
      );
      if (res.operation) {
        setSnapshot(prev => {
          if (!prev) return prev;
          const nextOps = prev.operations.map(item =>
            item.operation_id === res.operation!.operation_id ? res.operation! : item,
          );
          return { ...prev, operations: nextOps };
        });
      }
      notifyOperationsChanged();
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not cancel operation.');
    } finally {
      setBusyId(null);
    }
  };

  const handleResume = async (op: OperationRecord) => {
    setBusyId(op.operation_id);
    setActionMessage('');
    setError('');
    try {
      await resumeOperation(op.kind, op.id);
      setActionMessage('Resume requested from the last verified step.');
      notifyOperationsChanged();
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resume operation.');
    } finally {
      setBusyId(null);
    }
  };

  const toggleExpand = (operationId: string) => {
    setExpanded(prev => ({ ...prev, [operationId]: !prev[operationId] }));
  };

  const visibleOperations = useMemo(() => {
    return filterOperations(snapshot?.operations ?? [], scope, currentProjectId);
  }, [snapshot, scope, currentProjectId]);

  const { active, recent } = useMemo(
    () => partitionOperations(visibleOperations),
    [visibleOperations],
  );

  const policyLabel = snapshot?.resource.policy.mode
    ? snapshot.resource.policy.mode.replace('_', ' ')
    : null;
  const lane = heavyLaneSummary(snapshot?.resource);

  const renderCard = (op: OperationRecord) => {
    const pres = statusPresentation(op.status);
    const isExpanded = Boolean(expanded[op.operation_id]);
    const isBusy = busyId === op.operation_id;
    const isRunning = op.status === 'running' || op.status === 'cancel_requested';
    return (
      <article className="po-tc-card" key={op.operation_id} data-operation-id={op.operation_id} data-status={op.status}>
        <div className="po-tc-card-top">
          <span className={`po-tc-kind po-tc-kind-${op.kind}`}>
            {op.kind === 'ml_training' || op.kind === 'master_scientist' ? (
              <FlaskConical size={12} aria-hidden="true" />
            ) : (
              <BrainCircuit size={12} aria-hidden="true" />
            )}
            {op.kind === 'ml_training'
              ? 'ML Training'
              : op.kind === 'master_analyst'
                ? 'Master Analyst'
                : op.kind === 'master_scientist'
                  ? 'Master Scientist'
                  : 'Autonomous ODIN'}
          </span>
          <span className={`po-tc-status po-tc-tone-${pres.tone}`}>
            {isRunning && <LoaderCircle size={11} className="spin" aria-hidden="true" />}
            {op.status === 'completed' && <CheckCircle2 size={11} aria-hidden="true" />}
            {pres.label}
          </span>
        </div>

        <h4 className="po-tc-title">{op.title}</h4>

        <div className="po-tc-meta">
          <span>{op.project_name}</span>
          <span>v{op.dataset_version}</span>
          {op.is_stale && <span className="po-tc-stale">Stale</span>}
          <span className="po-tc-elapsed">
            <Clock size={11} aria-hidden="true" />
            {formatElapsed(op.elapsed_seconds)}
          </span>
          {op.max_steps !== null && (
            <span>
              {op.step_count} / {op.max_steps} steps
            </span>
          )}
        </div>

        <p className="po-tc-stage">
          <strong>{op.stage_label}</strong>
          {op.detail && op.detail !== op.stage_label ? ` — ${op.detail}` : ''}
        </p>

        {op.error && (
          <p className="po-tc-op-error" role="status">
            <AlertCircle size={13} aria-hidden="true" />
            <span>{op.error}</span>
          </p>
        )}

        <div className="po-tc-actions">
          {op.events.length > 0 && (
            <button
              type="button"
              className="po-tc-btn po-tc-btn-ghost"
              aria-expanded={isExpanded}
              onClick={() => toggleExpand(op.operation_id)}
            >
              {isExpanded ? (
                <ChevronDown size={13} aria-hidden="true" />
              ) : (
                <ChevronRight size={13} aria-hidden="true" />
              )}
              <span>{op.events.length} checkpoints</span>
            </button>
          )}
          <div className="po-tc-actions-right">
            {op.can_resume && (
              <button
                type="button"
                className="po-tc-btn po-tc-btn-primary"
                disabled={isBusy}
                onClick={() => void handleResume(op)}
              >
                <Play size={12} aria-hidden="true" />
                <span>{isBusy ? 'Resuming…' : 'Resume'}</span>
              </button>
            )}
            {op.can_cancel && (
              <button
                type="button"
                className="po-tc-btn po-tc-btn-danger"
                disabled={isBusy}
                onClick={() => void handleCancel(op)}
              >
                <Square size={11} aria-hidden="true" />
                <span>{isBusy ? 'Cancelling…' : 'Cancel'}</span>
              </button>
            )}
            <button
              type="button"
              className="po-tc-btn"
              onClick={() => {
                onOpenTarget(
                  op.project_id,
                  op.kind === 'ml_training'
                    ? 'evaluate'
                    : op.kind === 'master_analyst' || op.kind === 'master_scientist'
                      ? 'master'
                      : 'investigate',
                );
                onClose();
              }}
            >
              <ExternalLink size={12} aria-hidden="true" />
              <span>Open</span>
            </button>
          </div>
        </div>

        {isExpanded && op.events.length > 0 && (
          <ol className="po-tc-events" aria-label="Observed checkpoints">
            {op.events.map((ev, index) => (
              <li key={`${op.operation_id}-ev-${index}`}>
                <strong>{ev.label || ev.stage || `Event ${index + 1}`}</strong>
                {ev.detail && <span>{ev.detail}</span>}
              </li>
            ))}
          </ol>
        )}
      </article>
    );
  };

  return (
    <div
      className="po-tc-backdrop"
      onMouseDown={event => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="po-tc-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Task Centre"
        ref={dialogRef}
        onKeyDown={onKeyDown}
      >
        <header className="po-tc-header">
          <div>
            <h2>
              <Activity size={18} aria-hidden="true" />
              <span>Task Centre</span>
            </h2>
            <p>Task checkpoints and elapsed time. The shell badge counts active tasks across projects.</p>
          </div>
          <div className="po-tc-header-controls">
            <button
              type="button"
              className="po-tc-icon-btn"
              aria-label="Refresh tasks"
              title="Refresh tasks"
              onClick={() => void refresh()}
            >
              <RefreshCw size={15} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="po-tc-icon-btn"
              aria-label="Close Task Centre"
              ref={closeButtonRef}
              onClick={onClose}
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        </header>

        <div className="po-tc-resource-bar">
          <span>
            <span role="status">
              {lane.status}
              {policyLabel && <span className="po-visually-hidden">{` · Resource policy ${policyLabel}`}</span>}
            </span>
            {lane.memory && ` · ${lane.memory}`}
          </span>
          {policyLabel && <span className="po-tc-policy-pill" aria-hidden="true">{policyLabel}</span>}
        </div>

        <div className="po-tc-filters" role="group" aria-label="Filter tasks">
          <button
            type="button"
            className={scope === 'all' ? 'po-tc-filter-active' : ''}
            aria-pressed={scope === 'all'}
            onClick={() => setScope('all')}
          >
            All projects ({snapshot?.total ?? 0})
          </button>
          <button
            type="button"
            className={scope === 'active' ? 'po-tc-filter-active' : ''}
            aria-pressed={scope === 'active'}
            onClick={() => setScope('active')}
          >
            Active across projects ({snapshot?.active_count ?? 0})
          </button>
          <button
            type="button"
            className={scope === 'project' ? 'po-tc-filter-active' : ''}
            aria-pressed={scope === 'project'}
            disabled={!currentProjectId}
            onClick={() => setScope('project')}
          >
            Current project
          </button>
        </div>

        <div className="po-tc-body">
          {error && (
            <div className="po-tc-error" role="alert">
              <AlertCircle size={15} aria-hidden="true" />
              <span>{error}</span>
              <button type="button" className="po-tc-btn" onClick={() => void refresh()}>
                Retry
              </button>
            </div>
          )}

          {actionMessage && (
            <div className="po-tc-notice" role="status">
              <CheckCircle2 size={14} aria-hidden="true" />
              <span>{actionMessage}</span>
            </div>
          )}

          {loading && !snapshot && !error && (
            <p className="po-tc-empty" role="status">
              <LoaderCircle size={15} className="spin" aria-hidden="true" /> Loading tasks…
            </p>
          )}

          {!loading && visibleOperations.length === 0 && !error && (
            <div className="po-tc-empty">
              <Activity size={24} aria-hidden="true" />
              <strong>No tasks to show</strong>
              <p>ML training jobs and autonomous investigations will appear here with live checkpoints.</p>
            </div>
          )}

          {active.length > 0 && (
            <section className="po-tc-group" aria-label="Active tasks">
              <h3>
                Active <span>{active.length}</span>
              </h3>
              <div className="po-tc-list">{active.map(renderCard)}</div>
            </section>
          )}

          {recent.length > 0 && (
            <section className="po-tc-group" aria-label="Recent tasks">
              <h3>
                Recent <span>{recent.length}</span>
              </h3>
              <div className="po-tc-list">{recent.map(renderCard)}</div>
            </section>
          )}
        </div>
      </section>
    </div>
  );
}
