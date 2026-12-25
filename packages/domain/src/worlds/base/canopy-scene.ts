import type { SurfacePoint } from '@open-legend/spatial';
import type { FlexibleBayFamily, ConstructionProfile } from '../../assembly-types.js';
import type { GroundedPanelFamily } from '../../boundary-types.js';
import { definitionPin } from '../../world-modules.js';
import { BASE_CANOPY } from './canopies.js';

/** The opening selects the construction family and its suggested location. */
export function baseConstructionProfile(
  suggested: SurfacePoint,
  family: FlexibleBayFamily = BASE_CANOPY,
  boundary?: GroundedPanelFamily,
): ConstructionProfile {
  return {
    family: definitionPin(family),
    ...(boundary ? { boundary: definitionPin(boundary) } : {}),
    suggested: { ...suggested },
  };
}
