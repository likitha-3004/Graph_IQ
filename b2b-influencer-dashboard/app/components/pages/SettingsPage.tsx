'use client';

import React, { useState } from 'react';
import {
  getDatasetMetadata, getEngineInfo, getHealth, getMe, listUsers, setUserDisabled,
  type AdminUserItem, type AdminUsersResponse, type DatasetMetadataResponse, type EngineInfoResponse, type HealthResponse, type UserResponse,
} from '../../lib/api';
import { ApiError } from '../../lib/http';
import { useApi } from '../../lib/useApi';
import { useWorkspace } from '../../lib/workspace';
import { formatNumber } from '../../lib/format';
import { Badge, Button, Card, MetricList, PageHeader, SkeletonBlock, cx, tdCls, thCls } from '../ui/kit';
import { ErrorState } from '../ui/StatePanel';
import { Dialog } from '../ui/Dialog';
import { useToast } from '../ui/Toast';

/**
 * Settings: the signed-in account (GET /api/auth/me), display currency, the
 * server's dataset and simulation configuration, and — for administrators —
 * enabling or disabling accounts (GET/POST /api/admin/users…).
 */
export function SettingsPage() {
  const { currency, setCurrency, inrPerUsd } = useWorkspace();
  const me = useApi<UserResponse>((signal) => getMe({ signal }), 'me');
  const health = useApi<HealthResponse>((signal) => getHealth({ signal }), 'health');
  const meta = useApi<DatasetMetadataResponse>((signal) => getDatasetMetadata({ signal }), 'meta');
  const engine = useApi<EngineInfoResponse>((signal) => getEngineInfo({ signal }), 'engine-info');
  const u = me.data;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Settings" description="Your account, display preferences and the configuration this server runs with." />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Account">
          {me.error && <ErrorState error={me.error} onRetry={me.reload} compact />}
          {!u && !me.error && <SkeletonBlock rows={4} />}
          {u && (
            <MetricList rows={[
              { label: 'Username', value: u.username },
              { label: 'E-mail', value: u.email ?? '—' },
              { label: 'Role', value: u.role },
              { label: 'Member since', value: new Date(u.created_at).toLocaleDateString() },
            ]} />
          )}
          <p className="mt-3 text-xs text-faint">Profile editing and password changes are not available in the API. Sign out from the account menu at the top right.</p>
        </Card>

        <Card title="Display">
          <div className="flex flex-col gap-3 text-sm">
            <div>
              <div className="text-xs font-medium text-muted">Currency</div>
              {inrPerUsd === null ? (
                <p className="mt-1 text-fg-2">Indian rupees (₹). The server has no USD rate configured (<code className="font-mono text-xs">NEXT_PUBLIC_INR_PER_USD</code>), so amounts are not converted.</p>
              ) : (
                <div className="mt-2 inline-flex rounded-lg border border-line p-0.5" role="group" aria-label="Display currency">
                  {(['INR', 'USD'] as const).map((c) => (
                    <button key={c} type="button" onClick={() => setCurrency(c)} aria-pressed={currency === c}
                      className={cx('rounded-md px-3 py-1.5 text-sm cursor-pointer', currency === c ? 'bg-elevated text-fg' : 'text-muted')}>
                      {c === 'INR' ? '₹ Rupees' : `$ Dollars (1 USD = ₹${inrPerUsd})`}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div>
              <div className="text-xs font-medium text-muted">Sidebar</div>
              <p className="mt-1 text-fg-2">Collapse or expand it with the button at the bottom of the sidebar; the choice is remembered in this browser.</p>
            </div>
            <div>
              <div className="text-xs font-medium text-muted">Theme</div>
              <p className="mt-1 text-fg-2">GraphIQ uses one dark theme.</p>
            </div>
          </div>
        </Card>

        <Card title="Dataset">
          {meta.error && <ErrorState error={meta.error} onRetry={meta.reload} compact />}
          {!meta.data && !meta.error && <SkeletonBlock rows={5} />}
          {meta.data && (
            <MetricList rows={[
              { label: 'Version', value: meta.data.dataset_version },
              { label: 'Type', value: meta.data.synthetic ? 'Synthetic (documented generator)' : 'Real' },
              { label: 'Creators / edges', value: `${formatNumber(meta.data.num_nodes)} / ${formatNumber(meta.data.num_edges)}` },
              { label: 'Validation', value: <span>{meta.data.validation_status}{meta.data.validation_warnings.length ? ` · ${meta.data.validation_warnings.length} warnings` : ''}</span> },
              { label: 'Fingerprint', value: <span title={meta.data.fingerprint}>{meta.data.fingerprint.slice(0, 12)}… {meta.data.fingerprint_verified ? <Badge tone="success">verified</Badge> : <Badge tone="warning">unverified</Badge>}</span> },
            ]} />
          )}
          <p className="mt-3 text-xs text-faint">One dataset is loaded per server, so there is no dataset selector.</p>
        </Card>

        <Card title="Simulation engine">
          {engine.error && <ErrorState error={engine.error} onRetry={engine.reload} compact />}
          {!engine.data && !engine.error && <SkeletonBlock rows={5} />}
          {engine.data && (
            <MetricList rows={[
              { label: 'Engine', value: engine.data.engine_version },
              { label: 'Model', value: engine.data.probability_model.model.replace(/_/g, ' ') },
              { label: 'Optimizer worlds', value: `${engine.data.optimizer_worlds.simulation_count} simulations, seed ${engine.data.optimizer_worlds.random_seed}` },
              { label: 'Evaluation worlds', value: `${engine.data.evaluation_worlds.simulation_count} simulations, seed ${engine.data.evaluation_worlds.random_seed}` },
              { label: 'API version', value: health.data?.version ?? '…' },
            ]} />
          )}
        </Card>
      </div>
      {u?.role === 'admin' && <UserAdmin self={u.username} />}
    </div>
  );
}

function UserAdmin({ self }: { self: string }) {
  const toast = useToast();
  const [tick, setTick] = useState(0);
  const users = useApi<AdminUsersResponse>((signal) => listUsers({ signal }), `admin-users-${tick}`);
  const [confirm, setConfirm] = useState<AdminUserItem | null>(null);
  const [busy, setBusy] = useState(false);
  const apply = async () => {
    if (!confirm || busy) return;
    setBusy(true);
    try {
      const out = await setUserDisabled(confirm.username, !confirm.disabled);
      toast.success(`${out.username} is now ${out.disabled ? 'disabled' : 'enabled'}.`);
      setConfirm(null);
      setTick((t) => t + 1);
    } catch (e) {
      toast.error(`Could not change ${confirm.username}: ${e instanceof ApiError ? e.message : String(e)}`);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="User administration" subtitle="Visible to administrators only" bodyClassName="px-0 sm:px-0 pb-0 sm:pb-0">
      {users.error && <div className="px-5 pb-4"><ErrorState error={users.error} onRetry={users.reload} compact /></div>}
      {!users.data && !users.error && <div className="px-5 pb-5"><SkeletonBlock rows={4} /></div>}
      {users.data && (
        <div className="relative overflow-x-auto">
          <table className="w-full" data-testid="admin-users">
            <thead className="border-y border-line"><tr>
              <th scope="col" className={thCls}>User</th><th scope="col" className={thCls}>E-mail</th><th scope="col" className={thCls}>Role</th>
              <th scope="col" className={thCls}>Status</th><th scope="col" className={`${thCls} text-right`}><span className="sr-only">Actions</span></th>
            </tr></thead>
            <tbody className="divide-y divide-line">
              {users.data.items.map((x) => (
                <tr key={x.username}>
                  <td className={tdCls}>{x.username}</td>
                  <td className={tdCls}>{x.email ?? '—'}</td>
                  <td className={tdCls}>{x.role}</td>
                  <td className={tdCls}>{x.disabled ? <Badge tone="danger">disabled</Badge> : <Badge tone="success">active</Badge>}</td>
                  <td className={`${tdCls} text-right`}>
                    {x.username === self ? <span className="text-xs text-faint">you</span> : (
                      <Button size="sm" variant={x.disabled ? 'secondary' : 'ghost'} onClick={() => setConfirm(x)}>{x.disabled ? 'Enable' : 'Disable'}</Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Dialog open={confirm !== null} onClose={() => setConfirm(null)} busy={busy}
        title={confirm?.disabled ? `Enable ${confirm.username}?` : `Disable ${confirm?.username ?? ''}?`}
        description={confirm?.disabled ? 'They will be able to sign in again.' : 'They will be signed out and unable to sign in until an administrator enables the account again.'}
        footer={
          <>
            <Button onClick={() => setConfirm(null)} disabled={busy} data-autofocus>Cancel</Button>
            <Button variant={confirm?.disabled ? 'primary' : 'danger'} loading={busy} onClick={() => void apply()}>{confirm?.disabled ? 'Enable account' : 'Disable account'}</Button>
          </>
        } />
    </Card>
  );
}
