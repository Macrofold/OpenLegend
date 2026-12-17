import type { AppearanceRecipe, EntityView } from '@open-legend/protocol';

export type ShadowQuality = 'detailed' | 'economy';
export type PersonPreviewView = 'front' | 'profile' | 'quarter' | 'face';
export interface PersonPreviewHandle {
  control: string;
  x: number;
  y: number;
  /** Full control travel measured against the displayed anatomical height. */
  travelPixels: number;
  axis: 'horizontal' | 'vertical';
  direction: 1 | -1;
}
export interface PersonPreviewState {
  recipe?: AppearanceRecipe;
  parts?: readonly string[];
  view?: PersonPreviewView;
  status: 'loading' | 'ready' | 'failed';
  preparing: boolean;
  error?: string;
  handle?: PersonPreviewHandle;
  motions: readonly string[];
}
/** Plain intentions and projected geometry only; React never owns a scene node. */
export interface PersonPreview {
  setAppearance(recipe: AppearanceRecipe, parts: readonly string[], editing: boolean): void;
  setClay(clay: boolean): void;
  setView(view: PersonPreviewView): void;
  selectControl(id: string | undefined): void;
  rotate(radians: number): void;
  setMotion(name: string | undefined, playing: boolean): boolean;
  destroy(): void;
}
export type SceneLoadProgress =
  | { phase: 'loading' | 'preparing' | 'ready'; completed: number; total: number }
  | { phase: 'failed'; completed: number; total: number; message: string };
export interface SceneCallbacks {
  loadingChanged?(progress: SceneLoadProgress): void;
  select(entity: EntityView | null): void;
  selectionDenied(message: string): void;
}
