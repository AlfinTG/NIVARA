import { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { SyntheticBanner } from '../components/SyntheticBanner';

interface DemoAccount {
  label: 'Officer' | 'Supervisor' | 'Admin';
  email: string;
  scopeSummary: string;
}

const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    label: 'Officer',
    email: 'officer@nivara.gov.in',
    scopeSummary: 'Own district data — sees what to fix first in their district, reviews suggestions, creates actions.',
  },
  {
    label: 'Supervisor',
    email: 'supervisor@nivara.gov.in',
    scopeSummary: 'Own department, all districts — cross-district view, runs the pipeline, approves interventions.',
  },
  {
    label: 'Admin',
    email: 'admin@nivara.gov.in',
    scopeSummary: 'All data, read-focused — manages users and inspects the audit log without editing cases.',
  },
];

export function SignInPage() {
  const { user, signIn, sessionMessage } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const showDemoAccounts = import.meta.env.VITE_SHOW_DEMO_ACCOUNTS === 'true';
  const demoPassword = (import.meta.env.VITE_DEMO_PASSWORD as string | undefined)?.trim() || '';

  useEffect(() => {
    document.title = 'Sign in - Nivara';
    const h1 = document.querySelector('h1');
    if (h1 instanceof HTMLElement) {
      h1.focus();
    }
  }, []);

  if (user) {
    return <Navigate to="/overview" replace />;
  }

  async function signInWithCredentials(signInEmail: string, signInPassword: string) {
    if (pending) return;

    setPending(true);
    setError(null);
    try {
      await signIn(signInEmail.trim(), signInPassword);
      navigate('/overview', { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setError('Too many sign-in attempts. Please wait a minute and try again.');
      } else {
        setError('Invalid email or password.');
      }
    } finally {
      setPending(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    await signInWithCredentials(email, password);
  }

  async function handleDemoSignIn(account: DemoAccount) {
    if (!demoPassword) return;
    await signInWithCredentials(account.email, demoPassword);
  }

  return (
    <div>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <header className="app-header">
        <SyntheticBanner />
      </header>
      <main id="main-content" tabIndex={-1}>
        <div className={showDemoAccounts ? 'signin-layout' : 'signin-layout signin-layout--single'}>
          <div className="signin-container">
            <div className="brand-block" style={{ marginBottom: '1rem' }}>
              <div className="brand-emblem" aria-hidden="true">
                नि
              </div>
              <div>
                <div className="brand-title-row">
                  <span className="brand-title">Nivara | निवार</span>
                </div>
                <p className="brand-subtitle">Fix the cause, not just the complaint.</p>
              </div>
            </div>

            <h1 tabIndex={-1} style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>
              Sign in to Nivara
            </h1>
            <p className="summary-def" style={{ marginBottom: '1.25rem' }}>
              प्रशासनिक सुधार एवं लोक शिकायत विश्लेषण पोर्टल में लॉगिन करें
            </p>

            {sessionMessage && (
              <p className="notice-box" role="status">
                {sessionMessage}
              </p>
            )}
            <form onSubmit={handleSubmit} aria-describedby={error ? 'signin-error' : undefined}>
              <div className="field-group">
                <label htmlFor="signin-email">Email</label>
                <input
                  id="signin-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="field-group">
                <label htmlFor="signin-password">Password</label>
                <input
                  id="signin-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <div aria-live="polite">
                {error && (
                  <p id="signin-error" className="error-banner" role="alert">
                    {error}
                  </p>
                )}
              </div>
              <button
                type="submit"
                className="btn btn-primary"
                style={{ width: '100%' }}
                disabled={pending}
              >
                {pending ? 'Signing in...' : 'Sign in'}
              </button>
            </form>
          </div>

          {showDemoAccounts && (
            <section
              className="demo-accounts-panel"
              aria-labelledby="demo-accounts-heading"
              aria-busy={pending}
            >
              <h2 id="demo-accounts-heading" style={{ marginTop: 0, color: 'var(--color-primary)' }}>
                Synthetic demo accounts
              </h2>
              <p className="summary-def" style={{ marginBottom: '0.75rem' }}>
                These demo accounts use synthetic data only.
              </p>
              {!demoPassword && (
                <p className="notice-box" style={{ marginBottom: '0.75rem', fontSize: '0.875rem' }}>
                  Demo account sign-in is unavailable because the demo password is not configured.
                </p>
              )}
              <ul className="demo-accounts-list">
                {DEMO_ACCOUNTS.map((account) => (
                  <li key={account.email} className="demo-account-item">
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '0.5rem',
                        flexWrap: 'wrap',
                      }}
                    >
                      <h3 style={{ margin: 0 }}>{account.label}</h3>
                      <code style={{ fontSize: '0.875rem' }}>{account.email}</code>
                    </div>
                    <p className="summary-def">{account.scopeSummary}</p>
                    <div>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => void handleDemoSignIn(account)}
                        disabled={pending || !demoPassword}
                      >
                        Sign in as {account.label}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
