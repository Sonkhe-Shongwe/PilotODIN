import type { OperationRecord, OperationStatus, OperationsListResponse } from './api';

export type TaskScopeFilter = 'all' | 'active' | 'project';
export type StatusTone = 'active' | 'waiting' | 'success' | 'danger' | 'neutral';

export function formatElapsed(seconds: number | null | undefined): string {
  if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds < 0) return '—';
  if (seconds < 1) return '< 1s';
  const total = Math.floor(seconds);
  if (total < 60) return `${total}s`;
  if (total < 3600) {
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return `${mins}m ${String(secs).padStart(2, '0')}s`;
  }
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  return `${hrs}h ${String(mins).padStart(2, '0')}m`;
}

export function statusPresentation(status: OperationStatus): { label: string; tone: StatusTone } {
  switch (status) {
    case 'queued':
      return { label: 'Queued', tone: 'waiting' };
    case 'running':
      return { label: 'Running', tone: 'active' };
    case 'waiting_for_resources':
      return { label: 'Waiting for resources', tone: 'waiting' };
    case 'waiting_for_approval':
      return { label: 'Ready for review', tone: 'waiting' };
    case 'cancel_requested':
      return { label: 'Cancelling…', tone: 'waiting' };
    case 'completed':
      return { label: 'Completed', tone: 'success' };
    case 'failed':
      return { label: 'Failed', tone: 'danger' };
    case 'cancelled':
      return { label: 'Cancelled', tone: 'neutral' };
    case 'interrupted':
      return { label: 'Interrupted', tone: 'danger' };
    case 'timed_out':
      return { label: 'Timed out', tone: 'danger' };
    case 'unsupported':
      return { label: 'Unsupported', tone: 'neutral' };
    case 'stale':
      return { label: 'Stale', tone: 'neutral' };
  }
}

export function partitionOperations(items: OperationRecord[]): {
  active: OperationRecord[];
  recent: OperationRecord[];
} {
  const active: OperationRecord[] = [];
  const recent: OperationRecord[] = [];
  for (const item of items) {
    if (item.is_terminal) recent.push(item);
    else active.push(item);
  }
  return { active, recent };
}

export function filterOperations(
  items: OperationRecord[],
  scope: TaskScopeFilter,
  currentProjectId: string,
): OperationRecord[] {
  if (scope === 'active') return items.filter(item => !item.is_terminal);
  if (scope === 'project') {
    return currentProjectId ? items.filter(item => item.project_id === currentProjectId) : [];
  }
  return items;
}

export function shouldPollOperationsBackground(
  interceptedFixture: boolean,
  nativeSmoke: boolean,
): boolean {
  return !interceptedFixture && !nativeSmoke;
}

export function adaptivePollIntervalMs(
  snapshot: OperationsListResponse | null,
  drawerOpen: boolean,
): number {
  const inFlight = snapshot
    ? (typeof snapshot.running_count === 'number' ? snapshot.running_count : snapshot.active_count)
    : 0;
  if (inFlight > 0) return 1500;
  return drawerOpen ? 5000 : 6000;
}

export function heavyLaneSummary(resource?: OperationsListResponse['resource']): { status: string; memory: string | null } {
  if (!resource) return { status: 'Checking workstation heavy lane…', memory: null };
  const lane = resource.heavy_lane;
  const activeKindLabel = (kind?: string | null) =>
    kind === 'ml_training'
      ? 'ML training'
      : kind === 'local_inference'
        ? 'Local AI'
        : kind === 'master_analyst'
          ? 'Master Analyst'
          : kind === 'master_scientist'
            ? 'Master Scientist'
            : 'Autonomous ODIN';
  const laneText = lane
    ? lane.draining
      ? 'Heavy lane settling…'
      : lane.busy
        ? `Heavy lane busy · ${activeKindLabel(lane.active_operation?.kind ?? (lane.ml_training_active ? 'ml_training' : lane.local_inference_active ? 'local_inference' : 'autonomy_run'))}`
        : 'Heavy lane idle'
    : resource.active_heavy_operation
      ? `Heavy lane busy · ${activeKindLabel(resource.active_heavy_operation.kind)}`
      : 'Heavy lane idle';
  const waitingText = lane && lane.waiting_count > 0 ? ` · ${lane.waiting_count} waiting` : '';
  const mem = resource.memory;
  const ramText =
    mem.status === 'observed' && typeof mem.available_gib === 'number'
      ? `${mem.available_gib.toFixed(2)} GiB free`
      : 'RAM unavailable';
  return { status: `${laneText}${waitingText}`, memory: ramText };
}

export type OperationsPollerOptions = {
  fetchSnapshot: (signal: AbortSignal) => Promise<OperationsListResponse>;
  onData: (snapshot: OperationsListResponse) => void;
  onError?: (error: unknown) => void;
  isHidden?: () => boolean;
  getIntervalMs?: (snapshot: OperationsListResponse | null) => number;
  setTimeoutFn?: (cb: () => void, ms: number) => ReturnType<typeof setTimeout>;
  clearTimeoutFn?: (id: ReturnType<typeof setTimeout>) => void;
};

export type OperationsPoller = {
  start: () => void;
  triggerNow: (preempt?: boolean) => void;
  onVisibilityChange: () => void;
  stop: () => void;
  isInFlight: () => boolean;
};

/** Single-flight, sequence-guarded, visibility-aware chained-timeout poller. */
export function createOperationsPoller(options: OperationsPollerOptions): OperationsPoller {
  const isHidden = options.isHidden ?? (() => false);
  const getIntervalMs = options.getIntervalMs ?? (snap => adaptivePollIntervalMs(snap, false));
  const setTimer = options.setTimeoutFn ?? ((cb, ms) => setTimeout(cb, ms));
  const clearTimer = options.clearTimeoutFn ?? (id => clearTimeout(id));

  let stopped = false;
  let inFlight = false;
  let seq = 0;
  let latestSnapshot: OperationsListResponse | null = null;
  let activeController: AbortController | null = null;
  let timerId: ReturnType<typeof setTimeout> | null = null;

  const cancelTimer = () => {
    if (timerId !== null) {
      clearTimer(timerId);
      timerId = null;
    }
  };

  const scheduleNext = () => {
    if (stopped || isHidden()) return;
    cancelTimer();
    timerId = setTimer(() => {
      timerId = null;
      if (stopped || isHidden() || inFlight) return;
      void runPoll(false);
    }, getIntervalMs(latestSnapshot));
  };

  const runPoll = async (preempt: boolean) => {
    if (stopped) return;
    if (inFlight) {
      if (!preempt) return;
      activeController?.abort();
      activeController = null;
      inFlight = false;
    }
    cancelTimer();
    const mySeq = ++seq;
    const controller = new AbortController();
    activeController = controller;
    inFlight = true;
    try {
      const data = await options.fetchSnapshot(controller.signal);
      if (stopped || controller.signal.aborted || mySeq !== seq) return;
      latestSnapshot = data;
      options.onData(data);
    } catch (error) {
      if (stopped || controller.signal.aborted || mySeq !== seq) return;
      if (error instanceof Error && error.name === 'AbortError') return;
      options.onError?.(error);
    } finally {
      if (mySeq === seq) {
        inFlight = false;
        activeController = null;
        if (!stopped && !isHidden()) scheduleNext();
      }
    }
  };

  return {
    start() {
      stopped = false;
      if (!isHidden()) void runPoll(true);
    },
    triggerNow(preempt = true) {
      if (stopped) return;
      if (isHidden()) return;
      void runPoll(preempt);
    },
    onVisibilityChange() {
      if (stopped) return;
      if (isHidden()) {
        cancelTimer();
        if (activeController) {
          seq += 1;
          activeController.abort();
          activeController = null;
          inFlight = false;
        }
      } else {
        void runPoll(true);
      }
    },
    stop() {
      stopped = true;
      seq += 1;
      cancelTimer();
      if (activeController) {
        activeController.abort();
        activeController = null;
      }
      inFlight = false;
    },
    isInFlight() {
      return inFlight;
    },
  };
}
