import { describe, expect, it } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import Page from '../app/page';
import { baseRoutes, fixture, mockApi } from './mockApi';

const dashboardRoutes = () => ({
  ...baseRoutes(),
  'GET /api/v1/analytics/communities': { body: fixture('communities') },
});

async function launch() {
  await userEvent.click((await screen.findAllByRole('button', { name: /launch studio/i }))[0]);
}

describe('authentication', () => {
  it('validates a stored token with /api/auth/me before showing the dashboard', async () => {
    localStorage.setItem('graphiq_token', 'stored-token');
    localStorage.setItem('graphiq_user', 'mallory'); // never trusted: the username comes from /me
    const api = mockApi(dashboardRoutes());
    render(<Page />);
    await waitFor(() => expect(api.callsTo('GET', '/api/auth/me').length).toBe(1));
    expect(api.callsTo('GET', '/api/auth/me')[0].headers.Authorization).toBe('Bearer stored-token');
    await launch();
    expect(await screen.findByText(/Signed in as/i)).toBeTruthy();
    expect(screen.queryByText('mallory')).toBeNull();
    expect(screen.getAllByText('admin').length).toBeGreaterThan(0);
  });

  it('a click on Launch while the stored token is still being verified ends on the dashboard, not sign-in', async () => {
    localStorage.setItem('graphiq_token', 'stored-token');
    let release: () => void = () => {};
    const pending = new Promise<void>((r) => { release = r; });
    mockApi({ ...dashboardRoutes(), 'GET /api/auth/me': async () => { await pending; return { body: fixture('me') }; } });
    render(<Page />);
    await launch();                                            // /me has not answered yet
    expect(await screen.findByText(/Verifying your session/i)).toBeTruthy();
    expect(screen.queryByLabelText(/username/i)).toBeNull();   // not sent to sign-in
    release();
    expect(await screen.findByText(/Signed in as/i)).toBeTruthy();
  });

  it('clears an invalid stored token and redirects to sign-in with a notice', async () => {
    localStorage.setItem('graphiq_token', 'expired-token');
    mockApi({ ...baseRoutes(), 'GET /api/auth/me': { status: 401, body: fixture('err_401') } });
    render(<Page />);
    await waitFor(() => expect(localStorage.getItem('graphiq_token')).toBeNull());
    expect(await screen.findByText(/session has ended/i)).toBeTruthy();
    expect(screen.getByLabelText(/username/i)).toBeTruthy();
  });

  it('signs in, confirms the new token and stores it only after /me succeeds', async () => {
    const api = mockApi({ ...dashboardRoutes(), 'POST /api/auth/login': { body: fixture('login') } });
    render(<Page />);
    await launch();
    await userEvent.type(await screen.findByLabelText(/username/i), 'admin');
    await userEvent.type(screen.getByLabelText(/^password/i), 'test-admin-pass{enter}');
    expect(await screen.findByText(/Signed in as/i)).toBeTruthy();
    expect(api.callsTo('POST', '/api/auth/login')[0].body).toMatchObject({ username: 'admin', password: 'test-admin-pass' });
    expect(api.callsTo('GET', '/api/auth/me').at(-1)!.headers.Authorization).toBe('Bearer test-token');
    expect(localStorage.getItem('graphiq_token')).toBe('test-token');
  });

  it('shows the backend error for wrong credentials and stays on the sign-in screen', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/auth/login': { status: 401, body: { detail: 'Incorrect username or password' } } });
    render(<Page />);
    await launch();
    await userEvent.type(await screen.findByLabelText(/username/i), 'admin');
    await userEvent.type(screen.getByLabelText(/^password/i), 'wrong-pass{enter}');
    expect(await screen.findByText('Incorrect username or password')).toBeTruthy();
    expect(localStorage.getItem('graphiq_token')).toBeNull();
  });

  it('returns to sign-in when any later API call answers 401', async () => {
    localStorage.setItem('graphiq_token', 'stored-token');
    let meCalls = 0;
    mockApi({
      ...dashboardRoutes(),
      'GET /api/auth/me': () => { meCalls += 1; return { body: fixture('me') }; },
      'GET /api/v1/niches': { status: 401, body: { detail: 'Token has been revoked' } },
    });
    render(<Page />);
    await waitFor(() => expect(meCalls).toBe(1));
    await launch();
    expect(await screen.findByText(/Token has been revoked/)).toBeTruthy();
    expect(localStorage.getItem('graphiq_token')).toBeNull();
  });
});

describe('registration (Phase 8 rules)', () => {
  async function openSignup() {
    render(<Page />);
    await launch();
    await userEvent.click(await screen.findByRole('button', { name: 'Create an account' }));
    await screen.findByLabelText(/e-mail/i);
  }

  it('requires an e-mail and sends it with the registration', async () => {
    const api = mockApi({ ...baseRoutes(), 'GET /api/v1/analytics/communities': { body: fixture('communities') }, 'POST /api/auth/register': { status: 201, body: fixture('register') } });
    await openSignup();
    await userEvent.type(screen.getByLabelText(/username/i), 'newuser');
    await userEvent.type(screen.getByLabelText(/e-mail/i), 'newuser@example.org');
    await userEvent.type(screen.getByLabelText(/^password/i), 's3cret-pass');
    await userEvent.type(screen.getByLabelText(/confirm/i, { selector: 'input' }), 's3cret-pass{enter}');
    await waitFor(() => expect(api.callsTo('POST', '/api/auth/register').length).toBe(1));
    expect(api.callsTo('POST', '/api/auth/register')[0].body).toEqual({ username: 'newuser', password: 's3cret-pass', email: 'newuser@example.org' });
  });

  it('rejects passwords over 72 bytes or without a digit before sending', async () => {
    const api = mockApi({ ...baseRoutes() });
    await openSignup();
    await userEvent.type(screen.getByLabelText(/username/i), 'newuser');
    await userEvent.type(screen.getByLabelText(/e-mail/i), 'newuser@example.org');
    const long = 'é1'.repeat(25); // 50 characters, 75 bytes
    await userEvent.type(screen.getByLabelText(/^password/i), long);
    await userEvent.type(screen.getByLabelText(/confirm/i, { selector: 'input' }), `${long}{enter}`);
    expect(await screen.findByText(/at most 72 bytes/)).toBeTruthy();
    await userEvent.clear(screen.getByLabelText(/^password/i));
    await userEvent.clear(screen.getByLabelText(/confirm/i, { selector: 'input' }));
    await userEvent.type(screen.getByLabelText(/^password/i), 'onlyletters');
    await userEvent.type(screen.getByLabelText(/confirm/i, { selector: 'input' }), 'onlyletters{enter}');
    expect(await screen.findByText(/one letter and one digit/)).toBeTruthy();
    expect(api.callsTo('POST', '/api/auth/register').length).toBe(0);
  });

  it('shows a disabled account (403) as not allowed, not as a wrong password', async () => {
    mockApi({ ...baseRoutes(), 'POST /api/auth/login': { status: 403, body: { detail: 'This account is disabled. Contact an administrator.' } } });
    render(<Page />);
    await launch();
    await userEvent.type(await screen.findByLabelText(/username/i), 'harry');
    await userEvent.type(screen.getByLabelText(/^password/i), 's3cret-pass{enter}');
    expect(await screen.findByText(/account is disabled/)).toBeTruthy();
  });
});
