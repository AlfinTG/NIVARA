import './styles/tokens.css';

export default function App() {
  return (
    <div>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <header className="app-header">
        <div className="demo-banner" role="region" aria-label="Demo status notice">
          Demo data is synthetic
        </div>
      </header>
      <main id="main-content" tabIndex={-1}>
        <h1>Nivara</h1>
      </main>
    </div>
  );
}
