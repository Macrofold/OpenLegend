import arms from './config/armament-manufacture.json' with { type: 'json' };
import outputRules from './config/recipe-output-rules.json' with { type: 'json' };
import type { EquipmentProfile, EquipmentPort } from '../../equipment.js';

// Body plans alone never grant these authored hand and cloak attachments.
export const BASE_EQUIPMENT_PORTS: readonly EquipmentPort[] = [
  { id: 'main-hand', label: 'Main hand', icon: 'body.main-hand' },
  { id: 'off-hand', label: 'Off hand', icon: 'body.off-hand' },
  { id: 'back', label: 'Back', icon: 'body.back' },
  { id: 'torso', label: 'Torso', icon: 'body.outer-torso' },
  { id: 'legs', label: 'Legs', icon: 'body.legs' },
  { id: 'hands', label: 'Hands', icon: 'body.hands' },
  { id: 'inner-torso', label: 'Inner layer', icon: 'body.inner-torso' },
  { id: 'outer-torso', label: 'Outer layer', icon: 'body.outer-torso' },
  { id: 'head', label: 'Head', icon: 'body.head' },
  { id: 'feet', label: 'Feet', icon: 'body.feet' },
  { id: 'neck', label: 'Neck', icon: 'body.neck' },
  { id: 'ears', label: 'Ears', icon: 'ui.hearing' },
];
export const BASE_KNIFE_EQUIPMENT: EquipmentProfile = { ports: ['main-hand'], uses: ['melee'] };
export const BASE_SPEAR_EQUIPMENT: EquipmentProfile = {
  ports: ['main-hand', 'off-hand'],
  uses: ['melee'],
};
export const BASE_GATHER_EQUIPMENT: EquipmentProfile = {
  ports: outputRules.gatheringToolPorts,
  uses: ['gather'],
};
export const BASE_RANGED_WEAPON_EQUIPMENT: EquipmentProfile = {
  ports: arms.rangedPorts,
  uses: ['ranged'],
};
export const BASE_SHIELD_EQUIPMENT: EquipmentProfile = {
  ports: arms.shieldPorts,
  uses: ['guard'],
};

export const BASE_CLOAK_EQUIPMENT: EquipmentProfile = { ports: ['back'], uses: [] };
