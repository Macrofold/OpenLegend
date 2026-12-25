/** Owner-only map annotations. The artwork is static authored presentation, not sensing. */
export interface CartographyView {
  art: {
    path?: string;
    bounds: { minX: number; minZ: number; maxX: number; maxZ: number };
    northDegrees: number;
  };
  revision: number;
  placesRevision: string;
  plotsRevision: string;
  labelCharacters: number;
  noteCharacters?: number;
  maxMarkers: number;
  markerIcons: Array<{ id: string; label: string; icon: string }>;
  markers: Array<{
    id: string;
    x: number;
    z: number;
    label: string;
    icon: string;
    note: { text: string; revision: number };
  }>;
}

export interface PlotKey {
  level: string;
  x: number;
  z: number;
}

export interface MapReport {
  key: PlotKey;
  observed: number | null;
  outcome: 'shared' | 'new' | 'replaced' | 'confirmed' | 'repeated' | 'older' | 'contradicted';
  label: string | null;
}

export interface MapViewport {
  level?: string;
  bounds: [number, number, number, number];
  focus?: PlotKey;
  cursor?: string;
}

export interface MapClarification {
  pointed?: boolean;
  start: number;
  end: number;
  key: PlotKey;
}

export interface SpeechMapPreview {
  ok: true;
  options: Array<{ start: number; end: number; keys: PlotKey[] }>;
  mentions: Array<{ start: number; end: number; key: PlotKey; observed: number | null }>;
  proof: string;
}

export interface MapPlot {
  key: PlotKey;
  bounds: [number, number, number, number];
  reference: string;
  visible: boolean;
  observed: number | null;
  source: 'public' | 'seen' | 'reported';
  point: { x: number; y: number; z: number; surfaceId: string } | null;
  footing: { factor: number; exposed: boolean; wetnessPerSecond?: number } | null;
  obstacles: Array<{
    min: { x: number; y: number; z: number };
    max: { x: number; y: number; z: number };
  }>;
}

export interface MapPlotPage {
  ok: true;
  plots: MapPlot[];
  cursor: string | null;
  revision: string;
  now: number;
}
