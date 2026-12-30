import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

function App() {
  const [status, setStatus] = useState('Checking API...');
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/v1/health', { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('API unavailable');
        const body = await response.json();
        setStatus(body.status === 'ok' ? 'API connected' : 'Unexpected API response');
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('API offline — start the backend');
      });
    return () => controller.abort();
  }, []);

  return (
    <main>
      <h1>Expense Analyser</h1>
      <p>Local development workspace</p>
      <section aria-label="Backend status">
        <h2>Service status</h2>
        <p role="status">{status}</p>
      </section>
      <p>Statement import and analytics are not yet implemented.</p>
    </main>
  );
}

const root = document.getElementById('root');
if (!root) throw new Error('Missing root element');
createRoot(root).render(<App />);
