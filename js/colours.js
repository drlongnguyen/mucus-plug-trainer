// Bronchi: one colour per lobe. Segments (3D lungs and CT): one colour per segment number, the same on
// both sides, as anatomical atlases do: S1 and S1+2 alike, S8 and S7+8 alike.
export const LOBE_COLOURS = { RUL: '#58a6e0', RML: '#e8b44a', RLL: '#5dbb93', LUL: '#d98cb3', LLL: '#d9794f' };
// Large bronchi: the colour shows the level, not the lobe, which is calmer to look at. Grey: trachea, main bronchi and bronchus intermedius.
// One colour for all lobar bronchi, with the branches between them and the segments.
export const LOBAR = '#d3bd8c', CENTRAL = '#939da5';
export const bronchusColour = b => (b.kind !== 'central' ? LOBAR : b.id === 'trachea' ? '#c2cad0' : CENTRAL);
const BY_NUMBER = { 1: '#e5484f', 2: '#72b84a', 3: '#3f9fdc', 4: '#ecdfb4', 5: '#df8a5a', 6: '#b48fd0', 7: '#2aa57c', 8: '#f4d232', 9: '#96705a', 10: '#f59538' };
export const SEGMENT_COLOURS = Object.fromEntries([...[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => [`RB${n}`, BY_NUMBER[n]]),
  ['LB1+2', BY_NUMBER[1]], ...[3, 4, 5, 6, 9, 10].map(n => [`LB${n}`, BY_NUMBER[n]]), ['LB7+8', BY_NUMBER[8]]]);
// By structure, used while arteries or veins are shown. Blue = blood low in oxygen, as in atlases.
export const STRUCTURE = { bronchus: '#ece2c8', artery: '#3f7fe8', vein: '#e2433b', lung: '#aab4bc' };
// Heart and great vessels: darker and duller than the lung vessels, so that they are not mistaken for them.
const VENA = '#3b55a8', AORTA = '#a52f33';
export const ORGAN_COLOURS = { heart_right_atrium: '#8a6276', heart_right_ventricle: '#a9736c', heart_left_atrium: '#c0917f', heart_left_ventricle: '#94534a',
  great_aorta: AORTA, great_brachiocephalic_artery: AORTA, great_left_common_carotid: AORTA, great_left_subclavian: AORTA,
  great_svc: VENA, great_ivc: VENA, great_brachiocephalic_vein_right: VENA, great_brachiocephalic_vein_left: VENA, great_azygos: VENA };
export const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
