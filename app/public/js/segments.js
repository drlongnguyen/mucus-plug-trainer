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
// For B* on the right and the artery of RB7: 3D CT of 270 people; it also quotes Boyden's 48% for B*.
const NAGASHIMA = { text: 'Nagashima 2017, 3D CT of 270 adults', url: 'https://doi.org/10.1007/s11748-017-0754-4' };

// neighbours: territories that share a border or face each other across a fissure.
// mayTouch: the same, but contact differs between people.
// from: the bronchus it arises from (see BRONCHI); how: a few more words about that.
const seg = (id, name, lobe, [from, how = ''], neighbours, variants, { mayTouch = [], model = '', sources = [SOURCE] } = {}) =>
  ({ id, name, side: id[0] === 'R' ? 'right' : 'left', lobe, from, how, neighbours, variants, mayTouch, model, sources });

const SUBSUPERIOR = (side, often) => `In ${often} an extra backward-pointing branch, the subsuperior bronchus (B*), arises below ${side[0].toUpperCase()}B6 from the basal bronchi. It may leave the basal trunk or a branch further out. Rarely, two bronchi supply segment 6.`;

export const SEGMENTS = [
  seg('RB1', 'apical', 'RUL', ['right_upper'], ['RB2', 'RB3'],
    'RB1, RB2 and RB3 divide at one point in about 55% of people. In others, two of them share a stem. Rarely (about 1%), RB1 arises directly from the trachea (tracheal bronchus).'),
  seg('RB2', 'posterior', 'RUL', ['right_upper'], ['RB1', 'RB3', 'RB6'],
    'Shares a stem with RB3 in about 18% of people, and with RB1 in about 13%.', { mayTouch: ['RB4'] }),
  seg('RB3', 'anterior', 'RUL', ['right_upper'], ['RB1', 'RB2', 'RB4', 'RB5'],
    'Shares a stem with RB2 in about 18% of people, and with RB1 in about 7%.'),
  seg('RB4', 'lateral', 'RML', ['middle_lobe'], ['RB3', 'RB5', 'RB8'],
    'RB4 and RB5 lie side by side in about 79% of people. In about 9% one lies above or in front of the other, more like the lingula.', { mayTouch: ['RB2'] }),
  seg('RB5', 'medial', 'RML', ['middle_lobe'], ['RB3', 'RB4', 'RB8'],
    'The middle lobe bronchus usually divides into RB4 and RB5. In about 4% of people RB5 divides early, so three openings are seen.'),
  seg('RB6', 'superior', 'RLL', ['right_lower', 'from its back wall near the level of the middle lobe bronchus'], ['RB2', 'RB7', 'RB8', 'RB9', 'RB10'],
    SUBSUPERIOR('right', '20% to 48% of right lungs, depending on the study,'), { sources: [SOURCE, NAGASHIMA], model: 'Some veins named after RB6 in the source run beside the basal bronchi, so their names are in doubt.' }),
  seg('RB7', 'medial basal', 'RLL', ['right_basal', 'from its medial side, usually as the first branch'], ['RB6', 'RB8', 'RB10'],
    'Usually small. It may arise as two separate branches (about 5%) or share a stem with RB8 (about 3%), so it can lack an origin of its own. In about 6% of people its artery, A7, has no origin of its own either and usually comes from A10.',
    { sources: [SOURCE, NAGASHIMA], model: 'This model has no artery for RB7: the source data does not contain one. This may be a normal variant or a gap in the data; we cannot tell which. It has no vein for RB7 either: the two pieces the source names after it run beside RB6. In the source this bronchus points into the heart; here it is turned to the direction it has on the two CT scans.' }),
  seg('RB8', 'anterior basal', 'RLL', ['right_basal'], ['RB4', 'RB5', 'RB6', 'RB7', 'RB9'],
    'In most people RB8 arises alone while RB9 and RB10 share a stem (about 72%). In about 6% it shares a stem with RB9.',
    { model: 'The vein named after RB8 in the source runs beside RB10, so its name is in doubt.' }),
  seg('RB9', 'lateral basal', 'RLL', ['right_basal', 'often by a stem shared with RB10'], ['RB6', 'RB8', 'RB10'],
    'Shares a stem with RB10 in about 80% of people, and with RB8 in about 6%. In about 7% RB8, RB9 and RB10 divide at one point.'),
  seg('RB10', 'posterior basal', 'RLL', ['right_basal', 'often by a stem shared with RB9'], ['RB6', 'RB7', 'RB9'],
    'Often appears to continue the course of the basal trunk. Shares a stem with RB9 in about 80% of people.'),
  seg('LB1+2', 'apicoposterior', 'LUL', ['left_upper_division'], ['LB3', 'LB4', 'LB6'],
    'In about 6 in 10 people the apical and posterior parts share one bronchus, LB1+2, which gives several smaller branches. In the others they arise separately, or one of them shares a stem with LB3. They still count as one segment.'),
  seg('LB3', 'anterior', 'LUL', ['left_upper_division'], ['LB1+2', 'LB4'],
    'In about 13% of people the left upper lobe bronchus divides into three at once: LB1+2, LB3 and the lingular bronchus.'),
  seg('LB4', 'superior lingular', 'LUL', ['lingula', 'the lower division of the left upper lobe bronchus'], ['LB1+2', 'LB3', 'LB5', 'LB7+8'],
    'LB4 lies above LB5 in most people (about 74%). In about 6% they lie side by side, like the right middle lobe.'),
  seg('LB5', 'inferior lingular', 'LUL', ['lingula', 'the lower division of the left upper lobe bronchus'], ['LB4', 'LB7+8'],
    'LB4 and LB5 usually share the lingular bronchus. In about 4% of people they arise separately from the left upper lobe bronchus, and in about 7% there is an extra lingular branch.'),
  seg('LB6', 'superior', 'LLL', ['left_lower', 'from its back wall, usually its first branch'], ['LB1+2', 'LB7+8', 'LB9', 'LB10'],
    SUBSUPERIOR('left', 'about 37% of left lungs')),
  seg('LB7+8', 'anteromedial basal', 'LLL', ['left_basal'], ['LB4', 'LB5', 'LB6', 'LB9', 'LB10'],
    'The medial and anterior basal bronchi share a stem in about 8 in 10 people. Less often LB7 arises separately, and in about 3% no separate LB7 is found. They still count as one segment.',
    { model: 'This model shows no clear medial branch. The piece named “left medial basal” in the source data runs forwards and outwards.' }),
  seg('LB9', 'lateral basal', 'LLL', ['left_basal', 'often by a stem shared with LB10'], ['LB6', 'LB7+8', 'LB10'],
    'Shares a stem with LB10 in about 80% of people. In about 11% LB7+8, LB9 and LB10 divide at one point.'),
  seg('LB10', 'posterior basal', 'LLL', ['left_basal', 'often by a stem shared with LB9'], ['LB6', 'LB7+8', 'LB9'],
    'Often appears to continue the course of the basal trunk. Shares a stem with LB9 in about 80% of people.'),
];

// ---- The large bronchi, from the trachea to the origins of the segmental bronchi. Drafted from the sources beside each entry on 2026-12-23,
// NOT yet checked by a radiologist. "The two CT scans in this app": measured by this project along the airway on AeroPath patients 7 and 4.
const MI = { text: 'Mi 2015, CT of 2107 adults', url: 'https://doi.org/10.1371/journal.pone.0123177' };
const CTISUS = { text: 'CTisus, CT of the airways', url: 'https://www.ctisus.com/learning/features/mdct/mdct-syllabus-chest-row-ct' };
const GHAYE = { text: 'Ghaye 2001, CT of 17,500 patients', url: 'https://doi.org/10.1148/radiographics.21.1.g01ja06105' };
const UNLU = { text: 'Unlu 2016, CT of 5790 patients', url: 'https://doi.org/10.1097/RTI.0000000000000229' };
const SUZUKI = { text: 'Suzuki 2010, 9781 CT examinations', url: 'https://doi.org/10.1007/s11604-009-0405-5' };
const LEE = { text: 'Lee 1994, collapse of two lobes', url: 'https://doi.org/10.2214/ajr.163.1.8010243' };
const COLLAPSE = { text: 'Woodring 1996, lobar collapse', url: 'https://doi.org/10.1097/00005382-199621000-00003' };
const MIDDLE = { text: 'Gudbjartsson 2012, middle lobe syndrome', url: 'https://doi.org/10.1159/000336238' };
const ZHAO = { text: 'Zhao 2009, CT of 216 left lungs', url: 'https://doi.org/10.1007/s00276-008-0404-8' };

const ALONG = 'It lies almost flat, so a horizontal slice shows it lengthways, as a black tube.', ACROSS = 'It runs steeply, so a horizontal slice cuts it across: a round or oval black ring that you can follow from slice to slice.',
  SLANTED = 'It runs at a slant, so each horizontal slice shows only a part of it, as a long oval.';
const collapse = lobe => `The whole ${lobe} can lose its air (lobar collapse).`;

// kind: central (trachea, main and intermediate bronchus), lobar, or part (a branch between a lobar bronchus and the segments)
export const BRONCHI = [
  { id: 'trachea', name: 'Trachea', kind: 'central', side: '', from: null,
    course: 'Runs down the middle of the chest and divides at the carina into the two main bronchi.', ct: ACROSS,
    size: 'About 105 mm long and 16 to 17 mm wide.', variants: 'In about 0.3% of people a bronchus to the right upper lobe arises from the trachea itself (tracheal bronchus).', sources: [MI, SUZUKI] },
  { id: 'right_main', name: 'Right main bronchus', kind: 'central', side: 'right', from: 'trachea',
    course: 'Shorter, wider and usually steeper than the left one: on average 35 degrees away from the line of the trachea, against 43 on the left. The azygos vein arches over it.', ct: SLANTED,
    size: 'About 14 mm long up to the opening of the upper lobe bronchus (3 to 26 mm), 13 mm wide.', variants: 'Its length differs a lot between people. In about 1 in 5 people the left main bronchus is the steeper one.', sources: [MI, CTISUS] },
  { id: 'right_upper', name: 'Right upper lobe bronchus', kind: 'lobar', lobe: 'RUL', side: 'right', from: 'right_main',
    course: 'Leaves the outer side of the right main bronchus just below the carina, higher than its partner on the left. The artery of the upper lobe lies in front of it. It is the only lobar bronchus that lies above its pulmonary artery.', ct: ALONG,
    size: 'About 9 mm wide; 16 to 17 mm long on the two CT scans in this app.', blocked: collapse('right upper lobe'),
    variants: 'RB1, RB2 and RB3 divide at one point in about 55% of people; in the others two of them share a stem. In fewer than 1% the whole bronchus leaves above the carina.', sources: [MI, CTISUS, SOURCE, COLLAPSE] },
  { id: 'intermedius', name: 'Bronchus intermedius', kind: 'central', side: 'right', from: 'right_main',
    course: 'The part between the upper lobe bronchus and the openings of the middle and lower lobe. It exists only on the right. The right pulmonary artery crosses in front of it; lung tissue of segment 6 touches its back wall.', ct: ACROSS,
    size: 'About 31 mm long and 12 mm wide.', blocked: 'The middle and lower lobes can collapse together. This is the most frequent pair of collapsed lobes in the right lung.',
    variants: 'In about 0.1 to 0.2% of people a small extra bronchus arises from its inner wall and points to the heart (accessory cardiac bronchus). Many end blind.', sources: [MI, CTISUS, LEE, GHAYE, UNLU] },
  { id: 'middle_lobe', name: 'Middle lobe bronchus', kind: 'lobar', lobe: 'RML', side: 'right', from: 'intermedius',
    course: 'Leaves the front wall at the lower end of the bronchus intermedius and runs forwards, outwards and down. RB6 often leaves the back wall at the same level: the two together mark this level.', ct: SLANTED,
    size: '18 to 19 mm long on the two CT scans in this app.', blocked: `${collapse('middle lobe')} When this keeps coming back or stays, it is called middle lobe syndrome; it also occurs without a visible blockage.`,
    variants: 'RB4 and RB5 lie side by side in about 79% of people. In about 4% three branches arise at once.', sources: [CTISUS, SOURCE, MIDDLE] },
  { id: 'right_lower', name: 'Right lower lobe bronchus', kind: 'lobar', lobe: 'RLL', side: 'right', from: 'intermedius',
    course: 'Continues the line of the bronchus intermedius downwards. RB6 leaves its back wall almost at once; below RB6 it is called the basal trunk.', ct: ACROSS,
    size: 'Very short: at most 5 mm on the two CT scans in this app.', blocked: collapse('right lower lobe'),
    variants: 'In 20% to 48% of right lungs, depending on the study, an extra branch to the back (B*) arises below RB6.', sources: [CTISUS, SOURCE, NAGASHIMA, COLLAPSE] },
  { id: 'right_basal', name: 'Right basal trunk', kind: 'part', lobe: 'RLL', side: 'right', from: 'right_lower',
    course: 'The part of the lower lobe bronchus below RB6. Its branches leave one after the other: RB7 to the inner side, RB8 to the front, RB9 to the outer side, RB10 to the back.', ct: ACROSS,
    size: '26 to 27 mm long on the two CT scans in this app.', variants: 'RB8 arises alone and RB9 with RB10 share a stem in about 72% of people. In about 7% these three divide at one point.',
    model: 'Here RB9 and RB10 leave the trunk close together, almost without a common stem.', sources: [SOURCE] },
  { id: 'left_main', name: 'Left main bronchus', kind: 'central', side: 'left', from: 'trachea',
    course: 'More than three times as long as the right one, narrower and usually flatter: on average 43 degrees away from the line of the trachea. It enters the lung below and behind the left pulmonary artery.', ct: SLANTED,
    size: 'About 48 mm long and 11 to 12 mm wide.', variants: 'Its length differs less between people than that of the right one.', sources: [MI, CTISUS] },
  { id: 'left_upper', name: 'Left upper lobe bronchus', kind: 'lobar', lobe: 'LUL', side: 'left', from: 'left_main',
    course: 'Starts lower than its partner on the right. The left pulmonary artery arches over it, the left superior pulmonary vein lies in front, and segment 6 of the lower lobe touches it from behind.', ct: ALONG,
    size: 'Short: 10 to 12 mm on the two CT scans in this app.', blocked: collapse('left upper lobe'),
    variants: 'In about 77% of people it divides into two: the upper division and the lingular bronchus. In most others it divides into three at once.', sources: [CTISUS, SOURCE, COLLAPSE] },
  { id: 'left_upper_division', name: 'Upper division bronchus', kind: 'part', lobe: 'LUL', side: 'left', from: 'left_upper',
    course: 'The upper branch of the left upper lobe bronchus. It runs upwards. Its partner is the right upper lobe bronchus, but here two segmental bronchi arise, not three.', ct: ACROSS,
    size: '10 to 12 mm long on the two CT scans in this app.', variants: 'The apical and posterior parts share one bronchus, LB1+2, in 64% of people. In 23% three branches arise at once.', sources: [ZHAO] },
  { id: 'lingula', name: 'Lingular bronchus', kind: 'part', lobe: 'LUL', side: 'left', from: 'left_upper',
    course: 'The lower branch of the left upper lobe bronchus. It leaves its underside and runs forwards and down. Its partner on the right is the middle lobe bronchus.', ct: SLANTED,
    size: '12 mm long on both CT scans in this app.', blocked: 'The lingula can collapse, as the middle lobe does on the right.',
    variants: 'LB4 lies above LB5 in about 74% of people. In about 4% there is no lingular bronchus: LB4 and LB5 arise separately.', sources: [CTISUS, SOURCE, MIDDLE] },
  { id: 'left_lower', name: 'Left lower lobe bronchus', kind: 'lobar', lobe: 'LLL', side: 'left', from: 'left_main',
    course: 'Continues the left main bronchus downwards and outwards. LB6 leaves its back wall, about as high as RB6 on the right. The left interlobar artery lies in front and on its outer side.', ct: SLANTED,
    size: '10 to 14 mm long down to LB6 on the two CT scans in this app.', blocked: collapse('left lower lobe'),
    variants: 'In about 37% of left lungs an extra branch to the back (B*) arises below LB6.', sources: [CTISUS, SOURCE, COLLAPSE] },
  { id: 'left_basal', name: 'Left basal trunk', kind: 'part', lobe: 'LLL', side: 'left', from: 'left_lower',
    course: 'The part of the lower lobe bronchus below LB6. LB7+8 leaves to the front, LB9 to the outer side, LB10 to the back.', ct: ACROSS,
    size: '24 to 32 mm long on the two CT scans in this app.', variants: 'It divides into LB7+8 and a common stem of LB9 and LB10 in about 71% of people, and into three branches at once in about 11%.', sources: [SOURCE] },
  { id: 'LB9_10', name: 'Common stem of LB9 and LB10', kind: 'part', lobe: 'LLL', side: 'left', from: 'left_basal',
    course: 'A short stem at the end of the left basal trunk that divides into LB9 and LB10.', ct: ACROSS,
    size: '', variants: 'Found in about 80% of people. In the others LB9 and LB10 arise separately.', sources: [SOURCE] },
];
const large = new Map(BRONCHI.map(b => [b.id, b]));
export const bronchus = id => large.get(id);
// In this model LB9 and LB10 arise from their common stem; their cards name the basal trunk, as in most descriptions.
const parentOf = id => (id === 'LB9' || id === 'LB10' ? 'LB9_10' : (large.get(id) ?? byId(id)).from);
/** The bronchi that arise directly from this one: large bronchi and segmental bronchi. */
export const branches = id => [...BRONCHI, ...SEGMENTS].filter(b => parentOf(b.id) === id).map(b => b.id).sort((a, b) => first(a) - first(b));
const first = id => SEGMENTS.findIndex(s => s.id === id || wayBack(s.id).includes(id)); // so that they come in the order of the segments
/** All bronchi beyond this one. */
export const beyond = id => branches(id).flatMap(b => [b, ...beyond(b)]);
/** The way back to the trachea, nearest bronchus first. */
export const wayBack = id => { const p = parentOf(id); return p ? [p, ...wayBack(p)] : []; };

// Bronchi that arise from the same parent. RB6 and LB6 arise on their own.
const FAMILIES = [['RB1', 'RB2', 'RB3'], ['RB4', 'RB5'], ['RB7', 'RB8', 'RB9', 'RB10'], ['LB1+2', 'LB3'], ['LB4', 'LB5'], ['LB7+8', 'LB9', 'LB10']];
export const siblings = id => (FAMILIES.find(f => f.includes(id)) ?? []).filter(x => x !== id);

// Names of the parts of heart.glb
export const ORGAN_NAMES = { heart_right_atrium: 'Right atrium', heart_right_ventricle: 'Right ventricle', heart_left_atrium: 'Left atrium', heart_left_ventricle: 'Left ventricle',
  great_aorta: 'Aorta', great_brachiocephalic_artery: 'Brachiocephalic artery', great_left_common_carotid: 'Left common carotid artery', great_left_subclavian: 'Left subclavian artery',
  great_svc: 'Superior vena cava', great_ivc: 'Inferior vena cava', great_azygos: 'Azygos vein',
  great_brachiocephalic_vein_right: 'Right brachiocephalic vein', great_brachiocephalic_vein_left: 'Left brachiocephalic vein' };
// Heart and vessels are cut out of four closed surfaces, one for each circulation. A single part is open where the next one begins.
export const SYSTEMS = { bodyVeins: /^(heart_right_atrium|great_(svc|ivc|azygos|brachiocephalic_vein.*))$/, lungArteries: /^(heart_right_ventricle|artery_.*)$/,
  lungVeins: /^(heart_left_atrium|vein_.*)$/, aorta: /^(heart_left_ventricle|great_(aorta|brachiocephalic_artery|left_.*))$/ };
// Names of the large bronchi and central vessels, which belong to no single segment
export const STEM_NAMES = { ...Object.fromEntries(BRONCHI.map(b => [`trunk_${b.id}`, b.name])),
  artery_trunk: 'Pulmonary trunk', artery_right: 'Right pulmonary artery', artery_left: 'Left pulmonary artery',
  vein_right_superior: 'Right superior pulmonary vein', vein_right_inferior: 'Right inferior pulmonary vein',
  vein_left_superior: 'Left superior pulmonary vein', vein_left_inferior: 'Left inferior pulmonary vein' };

const index = new Map(SEGMENTS.map(s => [s.id, s]));
export const byId = id => index.get(id);
export const nodeId = id => id.replace('+', '_');
export const segmentId = id => id.replace('B', 'S');
export const label = id => `${id} ${byId(id).name}`;
/** RA3 anterior segmental artery, RV3 anterior segmental vein */
export const vesselLabel = (ids, kind) => ids.length > 1 ? `Vein between ${ids.map(segmentId).join(' and ')} (approximate)` : one(ids[0], kind);
const one = (id, kind) => `${id.replace('B', kind === 'artery' ? 'A' : 'V')} ${byId(id).name} segmental ${kind}`;
export const segmentLabel = id => `${segmentId(id)} ${byId(id).name}`;
