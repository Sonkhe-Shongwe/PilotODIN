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

export function heavyLaneSummary(resource?: OperationsListResponse['resource']): string {
  if (!resource) return 'Checking workstation heavy lane…';
  const lane = resource.heavy_lane;
  const laneText = lane
    ? lane.busy
      ? lane.ml_training_active
        ? 'Heavy lane busy · ML training'
        : 'Heavy lane busy · Autonomous ODIN'
      : 'Heavy lane idle'
    : resource.active_heavy_operation
      ? `Heavy lane busy · ${resource.active_heavy_operation.kind === 'ml_training' ? 'ML training' : 'Autonomous ODIN'}`
      : 'Heavy lane idle';
  const waitingText = lane && lane.waiting_count > 0 ? ` · ${lane.waiting_count} waiting` : '';
  const mem = resource.memory;
  const ramText =
    mem.status === 'observed' && typeof mem.available_gib === 'number'
      ? ` · ${mem.available_gib.toFixed(2)} GiB free`
      : ' · RAM unavailable';
  return `${laneText}${waitingText}${ramText}`;
}
