import { createRoot } from 'react-dom/client';
import { IconDefinitions } from './design-system/components';
import { gildmossKitReady } from './design-system/gildmoss-kit';
import { iconCatalogReady } from './design-system/icons/catalog';
import { EntryNotice } from './ui/entry-notice';
import './design-system/tokens/tokens.css';
import './design-system/components.css';
import './design-system/layout.css';
import './ui/operations.css';

function loadInterfaceFonts(): Promise<boolean> {
  return new Promise((resolve) => {
    const timeout = setTimeout(() => resolve(false), 5000);
    void Promise.all([
      document.fonts.load('600 20px Gelasio'),
      document.fonts.load('italic 400 20px Gelasio'),
      document.fonts.load('500 14px Figtree'),
      document.fonts.load('italic 500 14px Figtree'),
    ]).then(
      (faces) => {
        clearTimeout(timeout);
        resolve(faces.every((loaded) => loaded.length > 0));
      },
      () => {
        clearTimeout(timeout);
        resolve(false);
      },
    );
  });
}

export async function openTools() {
  const element = document.getElementById('app');
  if (!element) throw new Error('Application root is unavailable.');
  const root = createRoot(element);
  const view = new URLSearchParams(location.search).get('view');
  if (view === 'operations' || view === 'world-agent' || view === 'voice-audition') {
    await Promise.all([
      iconCatalogReady,
      gildmossKitReady,
      loadInterfaceFonts().then((ready) => {
        document.documentElement.dataset.interfaceFonts = ready ? 'ready' : 'fallback';
      }),
    ]);
  }
  let content;
  if (view === 'operations') {
    document.title = 'World operations · Open Legend';
    const { OperationsConsole } = await import('./ui/operations-console');
    content = <OperationsConsole />;
  } else if (view === 'world-agent') {
    document.title = 'World Agent · Open Legend';
    const { WorldAgentConsole } = await import('./ui/world-agent-console');
    content = <WorldAgentConsole />;
  } else if (view === 'voice-audition') {
    document.title = 'Voice auditions · Open Legend';
    const { VoiceAudition } = await import('./ui/voice-audition');
    content = <VoiceAudition />;
  } else {
    content = (
      <main className="ol-root ol-operations" data-theme="gildmoss">
        <div className="ol-operations-entry">
          <h1>Open Legend</h1>
          <EntryNotice />
          <p>Open the Open Legend desktop app to play.</p>
          <nav aria-label="Open Legend tools" className="ol-operations-links">
            <a href="/?view=operations">World operations</a>
            <a href="/?view=voice-audition">Voice auditions</a>
            <a href="/cognition">Cognition Lab</a>
          </nav>
        </div>
      </main>
    );
  }
  root.render(
    <>
      <IconDefinitions />
      {content}
    </>,
  );
}
