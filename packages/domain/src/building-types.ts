/**
 * Authored rules for buildings a person draws at any size. The running game in
 * `native/simulation/src/assembly/building` owns every calculation; this package
 * only carries the selected world's values to it. The native installer refuses
 * values that could not make a building, so they are not checked twice here.
 */
import type { SpatialBlocker } from '@open-legend/spatial';
import type { DefinitionPin } from './world-modules.js';

export const BUILDING_PART_ROLES = [
  'post',
  'beam',
  'wall',
  'door-wall',
  'window-wall',
  'gable',
  'roof-frame',
  'roof-section',
] as const;
export type BuildingPartRole = (typeof BUILDING_PART_ROLES)[number];
export type BuildingStepKind = 'bay' | 'frame' | 'roof';
/** How far someone walks, in meters, to clear the space a part needs, and how many game
 * seconds a finished part waits for anything still there. */
export interface MakingRoom {
  distance: number;
  waitSeconds: number;
}
type Message = { code: string; message: string };

export interface FramedBuildingFamily {
  id: string;
  version: number;
  implementation: 'framed-building';
  name: string;
  description: string;
  /** Meters. */
  sizes: {
    bay: { target: number; minimum: number; maximum: number };
    height: { usual: number; minimum: number; maximum: number };
    /** The widest space a roof frame can cross. */
    span: number;
    longestWall: number;
    post: number;
    beam: number;
    panel: number;
    door: { width: number; minimum: number; height: number };
    window: { width: number; bottom: number; top: number };
    /** `slope` is meters up for each meter across. */
    roof: { slope: number; overhang: number; thickness: number; transmission: number };
  };
  roles: Record<BuildingPartRole, DefinitionPin>;
  surfaces: Record<'timber' | 'wall' | 'roof', SpatialBlocker['material']>;
  /** Game seconds of work for one step. */
  seconds: Record<BuildingStepKind, number>;
  labels: Record<BuildingStepKind, string>;
  work: { clearance: number; height: number; view: number };
  makingRoom: MakingRoom;
  limits: { parts: number; walls: number; roofs: number };
  missing: Record<BuildingPartRole, Message>;
  messages: Record<string, Message>;
}
