import { inCognitionLab } from './lab-location';
/** Browser entry points are tools. Ordinary play opens in Unreal. */
if (inCognitionLab) {
  document.documentElement.dataset.cognitionLab = '';
  const [{ createRoot }, { CognitionLabApp }] = await Promise.all([
    import('react-dom/client'),
    import('./cognition-lab/app'),
  ]);
  const root = document.getElementById('app');
  if (!root) throw new Error('Application root is unavailable.');
  document.title = 'Cognition Lab · Open Legend';
  createRoot(root).render(<CognitionLabApp />);
} else {
  const { openTools } = await import('./tools-entry');
  await openTools();
}

export {};
