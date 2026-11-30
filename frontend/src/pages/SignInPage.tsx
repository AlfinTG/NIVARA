import { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { SyntheticBanner } from '../components/SyntheticBanner';

export function SignInPage() {
  const { user, signIn, sessionMessage } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (pending) return;

    setPending(true);
    setError(null);
    try {
      await signIn(email.trim(), password);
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

  return (
    <div>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <header className="app-header">
        <SyntheticBanner />
      </header>
      <main id="main-content" tabIndex={-1}>
        <div className="signin-container">
          <h1 tabIndex={-1}>Sign in to Nivara</h1>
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
            <button type="submit" className="btn btn-primary" disabled={pending}>
              {pending ? 'Signing in...' : 'Sign in'}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
