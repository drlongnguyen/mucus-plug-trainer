// The 18 segments of the user's mucus plug score (design document, section 4).
// Anatomy text was drafted by Claude from general anatomy knowledge and is NOT yet checked by a
// radiologist. When it has been checked, set TEXT_CHECKED to e.g. 'Dr Name, 2027-01-15'.
export const TEXT_CHECKED = null;

export const LOBES = [
  { id: 'RUL', name: 'Right upper lobe', side: 'right' },
  { id: 'RML', name: 'Right middle lobe', side: 'right' },
  { id: 'RLL', name: 'Right lower lobe', side: 'right' },
  { id: 'LUL', name: 'Left upper lobe', side: 'left' },
  { id: 'LLL', name: 'Left lower lobe', side: 'left' },
];

const seg = (id, name, lobe, parent, neighbours, variants) =>
  ({ id, name, side: id[0] === 'R' ? 'right' : 'left', lobe, parent, neighbours, variants });

export const SEGMENTS = [
  seg('RB1', 'apical', 'RUL', 'Right upper lobe bronchus', ['RB2', 'RB3'],
    'RB1, RB2 and RB3 often divide at one point, but two of them may share a short stem. Rarely, an upper lobe branch arises directly from the trachea (tracheal bronchus).'),
  seg('RB2', 'posterior', 'RUL', 'Right upper lobe bronchus', ['RB1', 'RB3', 'RB6'],
    'May share a stem with RB1 or with RB3 instead of arising separately.'),
  seg('RB3', 'anterior', 'RUL', 'Right upper lobe bronchus', ['RB1', 'RB2', 'RB4', 'RB5'],
    'May share a stem with RB1 or with RB2 instead of arising separately.'),
  seg('RB4', 'lateral', 'RML', 'Middle lobe bronchus', ['RB3', 'RB5', 'RB8'],
    'The middle lobe bronchus usually splits into RB4 and RB5 side by side. Less often they lie one above the other, like the lingula.'),
  seg('RB5', 'medial', 'RML', 'Middle lobe bronchus', ['RB3', 'RB4', 'RB8'],
    'Size varies compared with RB4; either one may be the larger.'),
  seg('RB6', 'superior', 'RLL', 'Right lower lobe bronchus, from its back wall near the level of the middle lobe bronchus', ['RB2', 'RB8', 'RB9', 'RB10'],
    'An extra branch (subsuperior bronchus) may arise below RB6, before the basal bronchi.'),
  seg('RB7', 'medial basal', 'RLL', 'Right basal trunk, usually its first branch', ['RB8', 'RB10'],
    'Usually small, and may be hard to find. Its origin along the basal trunk varies.'),
  seg('RB8', 'anterior basal', 'RLL', 'Right basal trunk', ['RB4', 'RB5', 'RB6', 'RB7', 'RB9'],
    'Commonly arises alone while RB9 and RB10 share a stem, but it may share a stem with RB9.'),
  seg('RB9', 'lateral basal', 'RLL', 'Right basal trunk, often by a stem shared with RB10', ['RB6', 'RB8', 'RB10'],
    'May share a stem with RB10 (common) or with RB8.'),
  seg('RB10', 'posterior basal', 'RLL', 'Right basal trunk, often by a stem shared with RB9', ['RB6', 'RB7', 'RB9'],
    'Continues the line of the basal trunk. Often shares a stem with RB9.'),
  seg('LB1+2', 'apicoposterior', 'LUL', 'Upper division of the left upper lobe bronchus', ['LB3', 'LB6'],
    'Usually one stem that splits into apical and posterior branches, which is why the two count as one segment.'),
  seg('LB3', 'anterior', 'LUL', 'Upper division of the left upper lobe bronchus', ['LB1+2', 'LB4'],
    'Sometimes the left upper lobe bronchus divides into three at once, so LB3 arises between LB1+2 and the lingula.'),
  seg('LB4', 'superior lingular', 'LUL', 'Lingular bronchus (lower division of the left upper lobe bronchus)', ['LB3', 'LB5', 'LB7+8'],
    'LB4 and LB5 usually lie one above the other. Less often they lie side by side, like the right middle lobe.'),
  seg('LB5', 'inferior lingular', 'LUL', 'Lingular bronchus (lower division of the left upper lobe bronchus)', ['LB4', 'LB7+8'],
    'Size varies compared with LB4; either one may be the larger.'),
  seg('LB6', 'superior', 'LLL', 'Left lower lobe bronchus, from its back wall, usually its first branch', ['LB1+2', 'LB7+8', 'LB9', 'LB10'],
    'An extra branch (subsuperior bronchus) may arise below LB6, before the basal bronchi.'),
  seg('LB7+8', 'anteromedial basal', 'LLL', 'Left basal trunk', ['LB4', 'LB5', 'LB6', 'LB9', 'LB10'],
    'The medial and anterior basal bronchi usually share a stem, which is why the two count as one segment. Less often LB7 arises on its own.'),
  seg('LB9', 'lateral basal', 'LLL', 'Left basal trunk, often by a stem shared with LB10', ['LB6', 'LB7+8', 'LB10'],
    'May share a stem with LB10 (common) or with LB7+8.'),
  seg('LB10', 'posterior basal', 'LLL', 'Left basal trunk, often by a stem shared with LB9', ['LB6', 'LB7+8', 'LB9'],
    'Continues the line of the basal trunk. Often shares a stem with LB9.'),
];

const index = new Map(SEGMENTS.map(s => [s.id, s]));
export const byId = id => index.get(id);
export const nodeId = id => id.replace('+', '_');
export const label = id => `${id} ${byId(id).name}`;
