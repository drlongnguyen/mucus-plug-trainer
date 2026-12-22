// The 18 segments of the user's mucus plug score (design document, section 4).
// Anatomy text was drafted by Claude, revised after a colleague's comments on 2026-12-20 and compared with
// published CT studies. It is NOT yet checked by a radiologist. When it has been checked, set TEXT_CHECKED to e.g. 'Dr Name, 2027-01-15'.
export const TEXT_CHECKED = null;

export const LOBES = [
  { id: 'RUL', name: 'Right upper lobe', side: 'right' },
  { id: 'RML', name: 'Right middle lobe', side: 'right' },
  { id: 'RLL', name: 'Right lower lobe', side: 'right' },
  { id: 'LUL', name: 'Left upper lobe', side: 'left' },
  { id: 'LLL', name: 'Left lower lobe', side: 'left' },
];

// Percentages: Adamczyk et al. 2013, CT virtual bronchoscopy in 100 adults, Table 4.
export const SOURCE = { text: 'Adamczyk 2013, CT of 100 adults', url: 'https://doi.org/10.12659/PJR.883765' };

// neighbours: territories that share a border or face each other across a fissure.
// mayTouch: the same, but contact differs between people.
const seg = (id, name, lobe, parent, neighbours, variants, { mayTouch = [], model = '' } = {}) =>
  ({ id, name, side: id[0] === 'R' ? 'right' : 'left', lobe, parent, neighbours, variants, mayTouch, model });

const SUBSUPERIOR = (side, pct) => `In about ${pct}% of ${side} lungs an extra backward-pointing branch, the subsuperior bronchus (B*), arises below ${side[0].toUpperCase()}B6 from the basal bronchi. It may leave the basal trunk or a branch further out. Rarely, two bronchi supply segment 6.`;

export const SEGMENTS = [
  seg('RB1', 'apical', 'RUL', 'Right upper lobe bronchus', ['RB2', 'RB3'],
    'RB1, RB2 and RB3 divide at one point in about 55% of people. In others, two of them share a stem. Rarely (about 1%), RB1 arises directly from the trachea (tracheal bronchus).'),
  seg('RB2', 'posterior', 'RUL', 'Right upper lobe bronchus', ['RB1', 'RB3', 'RB6'],
    'Shares a stem with RB3 in about 18% of people, and with RB1 in about 13%.', { mayTouch: ['RB4'] }),
  seg('RB3', 'anterior', 'RUL', 'Right upper lobe bronchus', ['RB1', 'RB2', 'RB4', 'RB5'],
    'Shares a stem with RB2 in about 18% of people, and with RB1 in about 7%.'),
  seg('RB4', 'lateral', 'RML', 'Middle lobe bronchus', ['RB3', 'RB5', 'RB8'],
    'RB4 and RB5 lie side by side in about 79% of people. In about 9% one lies above or in front of the other, more like the lingula.', { mayTouch: ['RB2'] }),
  seg('RB5', 'medial', 'RML', 'Middle lobe bronchus', ['RB3', 'RB4', 'RB8'],
    'The middle lobe bronchus usually divides into RB4 and RB5. In about 4% of people RB5 divides early, so three openings are seen.'),
  seg('RB6', 'superior', 'RLL', 'Right lower lobe bronchus, from its back wall near the level of the middle lobe bronchus', ['RB2', 'RB7', 'RB8', 'RB9', 'RB10'],
    SUBSUPERIOR('right', 44), { model: 'Some veins named after RB6 in the source run beside the basal bronchi, so their names are in doubt.' }),
  seg('RB7', 'medial basal', 'RLL', 'Right basal trunk, from its medial side, usually as the first branch', ['RB6', 'RB8', 'RB10'],
    'Usually small. It may arise as two separate branches (about 5%) or share a stem with RB8 (about 3%), so it can lack an origin of its own.',
    { model: 'This model has no artery for RB7: the source data does not contain one. The vein named after RB7 in the source runs beside RB6, so its name is in doubt.' }),
  seg('RB8', 'anterior basal', 'RLL', 'Right basal trunk', ['RB4', 'RB5', 'RB6', 'RB7', 'RB9'],
    'In most people RB8 arises alone while RB9 and RB10 share a stem (about 72%). In about 6% it shares a stem with RB9.',
    { model: 'The vein named after RB8 in the source runs beside RB10, so its name is in doubt.' }),
  seg('RB9', 'lateral basal', 'RLL', 'Right basal trunk, often by a stem shared with RB10', ['RB6', 'RB8', 'RB10'],
    'Shares a stem with RB10 in about 80% of people, and with RB8 in about 6%. In about 7% RB8, RB9 and RB10 divide at one point.'),
  seg('RB10', 'posterior basal', 'RLL', 'Right basal trunk, often by a stem shared with RB9', ['RB6', 'RB7', 'RB9'],
    'Often appears to continue the course of the basal trunk. Shares a stem with RB9 in about 80% of people.'),
  seg('LB1+2', 'apicoposterior', 'LUL', 'Upper division of the left upper lobe bronchus', ['LB3', 'LB4', 'LB6'],
    'In about 6 in 10 people the apical and posterior parts share one bronchus, LB1+2, which gives several smaller branches. In the others they arise separately, or one of them shares a stem with LB3. They still count as one segment.'),
  seg('LB3', 'anterior', 'LUL', 'Upper division of the left upper lobe bronchus', ['LB1+2', 'LB4'],
    'In about 13% of people the left upper lobe bronchus divides into three at once: LB1+2, LB3 and the lingular bronchus.'),
  seg('LB4', 'superior lingular', 'LUL', 'Lingular bronchus (lower division of the left upper lobe bronchus)', ['LB1+2', 'LB3', 'LB5', 'LB7+8'],
    'LB4 lies above LB5 in most people (about 74%). In about 6% they lie side by side, like the right middle lobe.'),
  seg('LB5', 'inferior lingular', 'LUL', 'Lingular bronchus (lower division of the left upper lobe bronchus)', ['LB4', 'LB7+8'],
    'LB4 and LB5 usually share the lingular bronchus. In about 4% of people they arise separately from the left upper lobe bronchus, and in about 7% there is an extra lingular branch.'),
  seg('LB6', 'superior', 'LLL', 'Left lower lobe bronchus, from its back wall, usually its first branch', ['LB1+2', 'LB7+8', 'LB9', 'LB10'],
    SUBSUPERIOR('left', 37)),
  seg('LB7+8', 'anteromedial basal', 'LLL', 'Left basal trunk', ['LB4', 'LB5', 'LB6', 'LB9', 'LB10'],
    'The medial and anterior basal bronchi share a stem in about 8 in 10 people. Less often LB7 arises separately, and in about 3% no separate LB7 is found. They still count as one segment.',
    { model: 'This model shows no clear medial branch. The piece named “left medial basal” in the source data runs forwards and outwards.' }),
  seg('LB9', 'lateral basal', 'LLL', 'Left basal trunk, often by a stem shared with LB10', ['LB6', 'LB7+8', 'LB10'],
    'Shares a stem with LB10 in about 80% of people. In about 11% LB7+8, LB9 and LB10 divide at one point.'),
  seg('LB10', 'posterior basal', 'LLL', 'Left basal trunk, often by a stem shared with LB9', ['LB6', 'LB7+8', 'LB9'],
    'Often appears to continue the course of the basal trunk. Shares a stem with LB9 in about 80% of people.'),
];

// Bronchi that arise from the same parent. RB6 and LB6 arise on their own.
const FAMILIES = [['RB1', 'RB2', 'RB3'], ['RB4', 'RB5'], ['RB7', 'RB8', 'RB9', 'RB10'], ['LB1+2', 'LB3'], ['LB4', 'LB5'], ['LB7+8', 'LB9', 'LB10']];
export const siblings = id => (FAMILIES.find(f => f.includes(id)) ?? []).filter(x => x !== id);

const index = new Map(SEGMENTS.map(s => [s.id, s]));
export const byId = id => index.get(id);
export const nodeId = id => id.replace('+', '_');
export const segmentId = id => id.replace('B', 'S');
export const label = id => `${id} ${byId(id).name}`;
/** RA3 anterior segmental artery, RV3 anterior segmental vein */
export const vesselLabel = (ids, kind) => ids.length > 1 ? `Vein between ${ids.map(segmentId).join(' and ')} (approximate)` : one(ids[0], kind);
const one = (id, kind) => `${id.replace('B', kind === 'artery' ? 'A' : 'V')} ${byId(id).name} segmental ${kind}`;
export const segmentLabel = id => `${segmentId(id)} ${byId(id).name}`;
