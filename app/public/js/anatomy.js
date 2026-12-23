// Cards for lungs, lobes, lung segments, lung vessels, heart and great vessels. The bronchi have theirs in segments.js.
// Drafted by Claude on 2026-12-23 from the sources beside each card, NOT yet checked by a radiologist. "CT scans in this app": measured by this project
// on AeroPath patients 4 and 7, both breathing in.
//
// Every part has one id. Bronchi: RB3, right_upper. Lung segments: RS3; lobes: lobe_RUL; lungs: lung_right. Vessels, heart and great vessels: the name of
// the part in the 3D file, artery_RB3, vein_RB4__RB5, heart_left_atrium, great_aorta.
import { BRONCHI, CTISUS, LOBES, MIDDLE, NAGASHIMA, ORGAN_NAMES, SEGMENTS, STEM_NAMES, bronchus, beyond, byId, label, nodeId, segmentId, segmentLabel, vesselLabel, wayBack } from './segments.js';
import { t } from './i18n.js';

const doi = (text, id) => ({ text, url: `https://doi.org/${id}` });
const GRAY = { text: 'Gray’s Anatomy, 1918 edition', url: 'https://archive.org/details/anatomyofhumanbo1918gray' };
const LOYOLA = { text: 'Loyola University, silhouette sign', url: 'https://www.meddean.luc.edu/lumen/meded/medicine/pulmonar/cxr/atlas/silouhette2.htm' };
const KUMEDA = doi('Kumeda 2026, CT of 253 people', '10.1016/j.xjon.2026.101580');
const BAKKER = doi('Bakker 2025, CT of 7306 people', '10.1007/s00330-024-11123-6');
const KOSTER = doi('Koster 2016, review of the fissures', '10.2147/COPD.S103807');
const ARIYUREK = doi('Ariyürek 2001, CT of 186 patients', '10.1007/s003300100852');
const MOIZ = doi('Moiz 2022, CT of 382 people', '10.7759/cureus.32062');
const AZYGOS_LOBE = doi('Yurasakpong 2021, pooled data on the azygos lobe', '10.1002/ca.23737');
const FRANQUET = doi('Franquet 2000, aspiration diseases', '10.1148/radiographics.20.3.g00ma01673');
const NACHIAPPAN = doi('Nachiappan 2017, imaging of tuberculosis', '10.1148/rg.2017160032');
const FOOTE = doi('Foote 1979, right medial basal segment', '10.1148/133.3.583');
const CHUJO = doi('Chujo 2014, CT of 2150 people', '10.1097/LBR.0000000000000059');
const NAGASHIMA_UPPER = doi('Nagashima 2015, 3D CT of 263 adults', '10.1007/s11748-015-0531-1');
const FOURDRAIN = doi('Fourdrain 2018, 3D CT of 44 patients', '10.1007/s00276-017-1914-z');
const MUROTA = doi('Murota 2025, CT of 108 left upper lobes', '10.1007/s11604-024-01670-9');
const SUBOTICH = doi('Subotich 2009, 140 lung operations', '10.1002/ca.20834');
const MAKI = doi('Maki 2020, 3D CT of 539 patients', '10.1007/s00595-020-01991-y');
const POLACZEK = doi('Polaczek 2020, CT of 135 patients', '10.21037/jtd.2020.01.34');
const SHIINA = doi('Shiina 2018, 3D CT of 194 patients', '10.1111/1759-7714.12621');
const XU = doi('Xu 2021, CT of 310 patients', '10.3779/j.issn.1009-3419.2021.104.01');
const HAO = doi('Hao 2025, 3D CT of 2007 patients', '10.1111/1440-1681.70058');
const DUNICAN = doi('Dunican 2018, the mucus plug score', '10.1172/JCI95693');
const MATSUOKA = doi('Matsuoka 2003, CT of 85 healthy people', '10.2214/ajr.180.2.1800513');
const TANG = doi('Tang 2022, mucus plugs over three years', '10.1164/rccm.202110-2265OC');
const MUMMY = doi('Mummy 2022, mucus plugs and ventilation', '10.1148/radiol.2021204616');
const KAWEL = doi('Kawel-Boehm 2025, normal values on MRI', '10.1016/j.jocmr.2025.101853');
const TRUONG = doi('Truong 2012, CT of 3171 people', '10.1161/CIRCIMAGING.111.968610');
const KOVACS = doi('Kovacs 2009, pressures in 1187 people', '10.1183/09031936.00145608');
const CRONIN = doi('Cronin 2007, CT of 200 patients', '10.1016/j.acra.2006.11.004');
const KIM = doi('Kim 2005, CT of 104 patients', '10.1148/radiol.2351032106');
const MAHLON = doi('Mahlon 2007, CT of 112 patients', '10.1016/j.jvir.2007.06.002');
const LIN = doi('Lin 2009, CT of 103 healthy adults', '10.1016/j.acra.2009.02.013');
const KUZO = doi('Kuzo 2007, MRI of 10 volunteers', '10.2214/AJR.06.5035');
const AZYGOS = doi('Kim 2024, the azygos vein', '10.3348/jksr.2023.0079');
const MIRJALILI = doi('Mirjalili 2012, CT of 153 adults', '10.1002/ca.22091');
const OVERGAARD = doi('Overgaard 2023, left superior vena cava', '10.1097/RLU.0000000000004555');
const ARCHES = doi('Popieluszko 2018, pooled data on the aortic arch', '10.1016/j.jvs.2017.06.097');
const ZHANG = doi('Zhang 2026, MRI of 200 healthy adults', '10.1002/jmri.70146');
const WALSH = doi('Walsh 2017, CT of 100 patients', '10.1007/s10840-017-0245-7');
const MURLIMANJU = doi('Murlimanju 2017, 110 lungs', '10.1007/s00276-016-1716-8');

// ---- lung segments
const ASPIRATION = 'Material that is breathed in by mistake most often ends up in the posterior segments of the upper lobes and the superior segments of the lower lobes.';
// share: % of both lungs, median and middle half of 253 people. beside: parts of the heart and great vessels.
const LUNG_SEGMENTS = {
  RB1: { share: [6, 5, 7], beside: ['great_svc', 'great_brachiocephalic_vein_right'],
    place: 'The top of the right lung. It reaches a little above the first rib, into the root of the neck.',
    ct: 'The front half of the right lung, from the highest slices down to the carina or 2 cm above it. RS2 lies behind it.',
    know: 'Scars of old tuberculosis usually lie in the apical and upper zones of the lungs.',
    variants: 'In about 0.3% of people the azygos vein runs through the top of the right lung in a fold of pleura and cuts off a small extra lobe (azygos lobe).', sources: [KUMEDA, NACHIAPPAN, AZYGOS_LOBE] },
  RB2: { share: [6, 5, 7], place: 'The back of the right upper lobe, against the ribs. Below it the oblique fissure separates it from RS6.',
    ct: 'The back half of the right lung above the carina. Further down it moves to the outer side and ends about 2 to 4 cm below the carina, where RS6 takes over the back.',
    know: ASPIRATION, sources: [KUMEDA, FRANQUET] },
  RB3: { share: [8, 7, 9], beside: ['great_svc', 'great_aorta'], place: 'The front of the right upper lobe, behind the breastbone and the front ribs. Below it the horizontal fissure separates it from the middle lobe.',
    ct: 'The front of the right lung, from about 1 cm above the carina to 4 cm below it. On the same slices RS6 already lies at the back.',
    know: 'When it loses its air, the edge of the ascending aorta becomes blurred on a chest X-ray (silhouette sign).', sources: [KUMEDA, LOYOLA] },
  RB4: { share: [4, 4, 5], place: 'The outer part of the middle lobe, between the horizontal fissure above and the oblique fissure below and behind.',
    ct: 'The outer front part of the right lung, about 4 to 9 cm below the carina. RS5 lies on its inner side.',
    know: 'The middle lobe can lose its air again and again, or for good, with or without a visible blockage (middle lobe syndrome). Poor exchange of air with the neighbouring lobes probably plays a part.',
    variants: 'An extra fissure between RS4 and RS5 is seen in about 2% of people.', sources: [KUMEDA, MIDDLE, ARIYUREK] },
  RB5: { share: [5, 4, 6], beside: ['heart_right_atrium'], place: 'The inner front part of the middle lobe, beside the heart.',
    ct: 'The front inner corner of the right lung, about 5 to 10 cm below the carina, against the right border of the heart.',
    know: 'When it loses its air, the right border of the heart becomes blurred on a chest X-ray (silhouette sign).', sources: [KUMEDA, LOYOLA] },
  RB6: { share: [6, 5, 7], place: 'The top of the right lower lobe, at the back, behind the oblique fissure. Its upper end lies higher than the whole middle lobe.',
    ct: 'The back of the right lung, from about the level of the carina to 6 cm below it. The oblique fissure in front of it separates it from the upper and middle lobes, so what lies at the back here is already lower lobe.',
    know: ASPIRATION, variants: 'A fissure between it and the basal segments (superior accessory fissure) is seen in about 1 to 2% of people.', sources: [KUMEDA, FRANQUET, ARIYUREK, MOIZ] },
  RB7: { share: [2, 2, 3], beside: ['great_ivc', 'heart_right_atrium'], place: 'The small inner part of the base of the right lower lobe, towards the heart and the inferior vena cava. In 64% of people all of it lies in front of the inferior pulmonary vein.',
    ct: 'A small area on the inner side of the right lung, about 7 to 12 cm below the carina, between the heart in front and RS10 behind.',
    know: 'Disease here often hides the edge of the inferior vena cava on a chest X-ray.',
    variants: 'An extra fissure that sets it apart (inferior accessory fissure) was seen in 20% of people in one study and in 1% in another.', sources: [KUMEDA, CHUJO, FOOTE, ARIYUREK, MOIZ] },
  RB8: { share: [6, 5, 6], place: 'The front of the base of the right lower lobe, just behind the oblique fissure. It rests on the diaphragm.',
    ct: 'The outer side of the right lung, about 6 to 12 cm below the carina, behind the oblique fissure and the middle lobe.', sources: [KUMEDA] },
  RB9: { share: [4, 3, 5], place: 'The outer part of the base of the right lower lobe, between the ribs and the diaphragm.',
    ct: 'The outer back part of the right lung, about 7 to 13 cm below the carina, between RS8 in front and RS10 behind.', sources: [KUMEDA] },
  RB10: { share: [6, 5, 7], place: 'The back and lowest part of the right lower lobe, beside the spine. It reaches deep down behind the diaphragm and the liver.',
    ct: 'The back of the right lung beside the spine, about 7 to 15 cm below the carina. The lowest slices of the right lung show almost nothing else.', sources: [KUMEDA] },
  'LB1+2': { share: [8, 8, 10], beside: ['great_aorta', 'great_left_subclavian', 'great_left_common_carotid'], place: 'The top and the back of the left upper lobe. The aortic arch and the left subclavian artery leave their marks on its inner side. Behind and below it the oblique fissure separates it from LS6.',
    ct: 'The highest slices of the left lung show only this segment. Further down LS3 takes the front; LS1+2 keeps the back and the outer side until about the level of the carina.',
    know: 'Scars of old tuberculosis usually lie in the apical and upper zones of the lungs. Its posterior part is also a frequent place for material that is breathed in by mistake.', sources: [KUMEDA, GRAY, NACHIAPPAN, FRANQUET] },
  LB3: { share: [8, 7, 10], beside: ['artery_trunk', 'heart_right_ventricle'], place: 'The front of the left upper lobe, beside the pulmonary trunk and the upper part of the heart.',
    ct: 'The front of the left lung, from about 4 cm above the carina to 3 cm below it.', sources: [KUMEDA] },
  LB4: { share: [4, 3, 5], beside: ['heart_left_ventricle'], place: 'The upper part of the lingula, the tongue of the left upper lobe. It lies below LS3 and in front of the oblique fissure.',
    ct: 'Its height differs a lot between people: about 0 to 4 cm below the carina on one CT scan in this app, 3 to 8 cm on the other. Look for it between LS3 in front and LS6 behind.',
    know: 'Like the middle lobe on the right, the lingula can lose its air again and again.', variants: 'On the left an extra fissure like the horizontal one on the right can separate the lingula: seen in 9% of people in one study and in 1% in another.', sources: [KUMEDA, MIDDLE, ARIYUREK, MOIZ] },
  LB5: { share: [3, 2, 4], beside: ['heart_left_ventricle'], place: 'The lower tip of the lingula. It lies in front of the left ventricle and rests on the diaphragm.',
    ct: 'The front of the left lung beside the heart, from about 4 cm below the carina down to 10 or 12 cm.',
    know: 'When the lingula loses its air, the left border of the heart becomes blurred on a chest X-ray (silhouette sign).', sources: [KUMEDA, LOYOLA] },
  LB6: { share: [5, 4, 6], beside: ['great_aorta'], place: 'The top of the left lower lobe, at the back, behind the oblique fissure and beside the descending aorta.',
    ct: 'The back of the left lung, from about 2 cm above the carina to 5 cm below it. What lies at the back here is already lower lobe.',
    know: ASPIRATION, sources: [KUMEDA, FRANQUET] },
  'LB7+8': { share: [6, 5, 7], beside: ['heart_left_ventricle'], place: 'The front and inner part of the base of the left lower lobe, behind the oblique fissure. It rests on the diaphragm.',
    ct: 'The middle and outer part of the left lung, about 6 to 12 cm below the carina, behind the lingula.', sources: [KUMEDA] },
  LB9: { share: [4, 3, 5], place: 'The outer part of the base of the left lower lobe, between the ribs and the diaphragm.',
    ct: 'The outer side of the left lung, about 6 to 13 cm below the carina, between LS7+8 in front and LS10 behind. On the CT of the horizontal cut (patient 4) it is unusually small.',
    variants: 'An extra fissure between LS7+8 and LS9 is seen in about 2% of people.', sources: [KUMEDA, ARIYUREK] },
  LB10: { share: [6, 5, 7], beside: ['great_aorta'], place: 'The back and lowest part of the left lower lobe, beside the descending aorta and the spine. It reaches deep down behind the diaphragm and the spleen.',
    ct: 'The back of the left lung beside the aorta and the spine, about 6 to 15 cm below the carina.',
    know: 'When it loses its air, the edge of the descending aorta becomes blurred on a chest X-ray (silhouette sign).', sources: [KUMEDA, LOYOLA] },
};

// ---- lobes and lungs. Volumes: mean of men and women, litres.
const MEAN = 'On average {m} litres in men and {w} litres in women, after breathing in and lying down (people of 45 to 80 years without lung disease).';
const LOBE_CARDS = {
  RUL: { m: 1.19, w: 0.89, bronchus: 'right_upper', place: 'The top and front of the right lung. The horizontal fissure separates it from the middle lobe below, the oblique fissure from the lower lobe behind.',
    ct: 'On both CT scans in this app it reaches from the highest slice to about 4 cm below the carina. From the carina downwards the lower lobe (RS6) already lies behind it.',
    variants: 'The horizontal fissure is often incomplete: in 20 to 90% of people, depending on the study. In about 3% it is missing. Through the gaps air can pass from lobe to lobe, also behind a blocked bronchus.', sources: [BAKKER, KOSTER, MOIZ] },
  RML: { m: 0.56, w: 0.40, bronchus: 'middle_lobe', place: 'The front of the right lung, between the horizontal fissure above and the oblique fissure behind. By far the smallest lobe.',
    ct: 'On both CT scans in this app it lies about 4 to 11 cm below the carina, always in front of the oblique fissure.',
    variants: 'The horizontal fissure is often incomplete: in 20 to 90% of people, depending on the study. Then middle and upper lobe are partly joined.', sources: [BAKKER, KOSTER] },
  RLL: { m: 1.51, w: 1.24, bronchus: 'right_lower', place: 'The back and the base of the right lung, behind and below the oblique fissure. Usually the largest lobe.',
    ct: 'It begins at the back, near the level of the carina, and becomes larger from slice to slice. From about 11 cm below the carina the right lung is almost only lower lobe.',
    variants: 'The oblique fissure of the right lung is incomplete in 17 to 85% of people, depending on the study.', sources: [BAKKER, KOSTER] },
  LUL: { m: 1.47, w: 1.09, bronchus: 'left_upper', place: 'The top and front of the left lung, in front of the oblique fissure. Its lower part, the lingula, corresponds to the middle lobe on the right.',
    ct: 'On both CT scans in this app it reaches from the highest slice to about 12 cm below the carina, always in front of the oblique fissure.',
    variants: 'The oblique fissure of the left lung is incomplete in 19 to 74% of people, depending on the study.', sources: [BAKKER, KOSTER] },
  LLL: { m: 1.37, w: 1.08, bronchus: 'left_lower', place: 'The back and the base of the left lung, behind and below the oblique fissure, beside the descending aorta.',
    ct: 'It begins at the back, about 2 cm above the carina, a little higher than on the right, and becomes larger from slice to slice.',
    variants: 'The oblique fissure of the left lung is incomplete in 19 to 74% of people, depending on the study.', sources: [BAKKER, KOSTER] },
};
const PLUGS = 'Plugs tend to come back in the same place: in people with asthma, a segment with a mucus plug had one again three years later five times as often as a segment without. A plugged segment is also ventilated less.';
const LUNG_CARDS = {
  right: { m: 3.26, w: 2.53, main: 'right_main', artery: 'artery_right', veins: ['vein_right_superior', 'vein_right_inferior'], lead: 'Three lobes, ten segments: ten points of the mucus plug score.',
    place: 'Larger than the left lung, but shorter, because the liver pushes the diaphragm up on this side. Two fissures divide it: the oblique and the horizontal one.',
    hilum: 'From top to bottom: upper lobe bronchus, artery, bronchus intermedius, veins. From front to back: upper vein, artery, bronchus. In 16% of lungs the order differs.',
    marks: 'On the inner side: a shallow hollow for the heart, a wide groove of the superior vena cava in front, the arch of the azygos vein just above the hilum, and the groove of the oesophagus behind it.',
    beside: ['heart_right_atrium', 'great_svc', 'great_ivc', 'great_azygos', 'great_aorta'] },
  left: { m: 2.84, w: 2.17, main: 'left_main', artery: 'artery_left', veins: ['vein_left_superior', 'vein_left_inferior'], lead: 'Two lobes, eight segments: eight points of the mucus plug score.',
    place: 'Smaller than the right lung, because the heart takes up more room on this side. One fissure divides it, the oblique one.',
    hilum: 'From top to bottom: artery, main bronchus, veins. From front to back: upper vein, artery, bronchus. In 48% of lungs the order differs.',
    marks: 'On the inner side: a deep hollow for the heart, the arch of the aorta just above the hilum, and the groove of the descending aorta behind it.',
    beside: ['heart_left_ventricle', 'great_aorta', 'great_left_subclavian', 'artery_trunk'] },
};

// ---- lung arteries
const BESIDE_BRONCHUS = 'It runs beside {bronchus}: on a slice two round dots of similar size, the artery white, the bronchus black. When mucus fills {bronchus}, both dots are white. Follow them towards the hilum: the plug ends at an open, black part of the bronchus, the artery stays white.';
const WIDTH = 'The inside of a bronchus is usually a little narrower than the artery beside it. It widens with age: in 41% of people over 65 it was wider than the artery.';
const BASAL_RIGHT = 'Comes from the lower end of the right pulmonary artery, which runs down on the outer side of the basal trunk and gives off one branch after the other.',
  BASAL_LEFT = 'Comes from the lower end of the left pulmonary artery, which runs down on the outer side of the basal trunk and gives off one branch after the other.';
const BASAL_MANY_RIGHT = 'The arteries of the basal segments differ a lot: 11 patterns were found in 44 right lungs.', BASAL_MANY_LEFT = 'The arteries of the basal segments differ a lot: 15 patterns were found in 44 left lungs.';
const TONGUE = 'Usually leaves the left pulmonary artery deep in the fissure between the lobes and runs forwards beside the lingular bronchus.',
  TONGUE_VARIANTS = 'In 61% of people the lingula gets blood only from the part of the artery in the fissure, in 5% only from its front part near the pulmonary trunk, and in 33% from both. In 24% a branch also comes from the artery of the basal segment LS8.';
const ARTERIES = {
  RB1: { course: 'Comes from the first branch of the right pulmonary artery, which passes in front of the right upper lobe bronchus and supplies most of the upper lobe.', variants: 'In about 86% of people all of it comes from this first branch. In about 13% one part comes from RA3.', sources: [NAGASHIMA_UPPER, CTISUS] },
  RB2: { course: 'Often has two sources: a branch of the first upper lobe artery that turns back over the upper lobe bronchus, and an ascending artery that rises from the part of the right pulmonary artery between the lobes.', variants: 'Both sources together are found in about 46% of people. In 5% it shares a stem with RA6, the artery of the lower lobe.', sources: [NAGASHIMA_UPPER] },
  RB3: { course: 'Usually comes from the first branch of the right pulmonary artery, together with RA1, and runs forwards.', variants: 'In about 68% of people all of it comes from this first branch. In the others a part comes from a second branch or from the ascending artery.', sources: [NAGASHIMA_UPPER] },
  RB4: { course: 'Leaves the front of the right pulmonary artery between the lobes, near the level of the middle lobe bronchus, and runs outwards.', variants: 'The middle lobe has two arteries in about 55% of people.', sources: [FOURDRAIN, CTISUS] },
  RB5: { course: 'Leaves the front of the right pulmonary artery between the lobes, alone or in one stem with RA4, and runs forwards beside the heart.', variants: 'The middle lobe has two arteries in about 55% of people. In about 3% a middle lobe artery comes from the artery of the basal segments.', sources: [FOURDRAIN, SUBOTICH] },
  RB6: { course: 'Leaves the back of the right pulmonary artery, opposite the middle lobe artery, and runs backwards.', variants: 'A single artery in about 91% of people. In 39% it leaves higher than the middle lobe artery.', sources: [FOURDRAIN] },
  RB8: { course: BASAL_RIGHT, variants: BASAL_MANY_RIGHT, sources: [FOURDRAIN] },
  RB9: { course: BASAL_RIGHT, variants: BASAL_MANY_RIGHT, sources: [FOURDRAIN] },
  RB10: { course: BASAL_RIGHT, variants: 'In about 6% of people the artery of RS7 has no origin of its own and usually comes from this one. The arteries of the basal segments differ a lot: 11 patterns were found in 44 right lungs.', sources: [NAGASHIMA, FOURDRAIN] },
  'LB1+2': { course: 'Several branches from the top and the back of the left pulmonary artery, where it arches over the left upper lobe bronchus.', variants: 'Usually one to four branches; two are the most frequent (32%). In 58% of people a branch for the posterior part comes straight from the left pulmonary artery.', sources: [MUROTA] },
  LB3: { course: 'Usually the first branch of the left pulmonary artery. It leaves the front of the artery, close to the superior vein, and runs forwards.', variants: 'A single stem in 79% of people.', sources: [MUROTA] },
  LB4: { course: TONGUE, variants: TONGUE_VARIANTS, sources: [MUROTA] },
  LB5: { course: TONGUE, variants: TONGUE_VARIANTS, sources: [MUROTA] },
  LB6: { course: 'Leaves the back of the left pulmonary artery deep in the fissure, often higher than the artery of the lingula, and runs backwards.', variants: 'A single artery in 66% of people in one study. In a larger one, two stems were found in 25% and three in 2%.', sources: [FOURDRAIN, MAKI] },
  'LB7+8': { course: BASAL_LEFT, variants: 'In 24% of people it also gives off a branch to the lingula. The arteries of the basal segments differ a lot: 15 patterns were found in 44 left lungs.', sources: [MUROTA, FOURDRAIN] },
  LB9: { course: BASAL_LEFT, variants: BASAL_MANY_LEFT, sources: [FOURDRAIN] },
  LB10: { course: BASAL_LEFT, variants: BASAL_MANY_LEFT, sources: [FOURDRAIN] },
};
const CENTRAL_ARTERIES = {
  artery_trunk: { side: '', from: ['heart_right_ventricle'], into: ['artery_right', 'artery_left'], lead: 'Carries all the blood from the right ventricle to the lungs.',
    course: 'Runs upwards and backwards, first in front of the aorta, then on its left side. Below the aortic arch it divides into the right and the left pulmonary artery.',
    ct: 'A large round or oval vessel in front, to the left of the ascending aorta, from about the level of the carina to 3 cm below it. Where it divides, it runs on backwards into the right or the left artery.',
    size: 'About 5 cm long and 25 mm wide. The pressure in it is low: on average 14 mmHg at rest.', sources: [GRAY, TRUONG, KOVACS] },
  artery_right: { side: 'right', from: ['artery_trunk'], lead: 'Carries blood low in oxygen to the whole right lung.',
    course: 'Runs to the right behind the ascending aorta and the superior vena cava. It crosses in front of the bronchus intermedius and then turns down on its outer side, between the lobes.',
    ct: 'One of the easiest landmarks: 1 to 3 cm below the carina it lies lengthways across the picture, behind the aorta and the superior vena cava and in front of the bronchi.',
    size: '18.6 mm wide when full and 14.3 mm when empty (men of 20 to 29 years).', variants: 'A first branch to the upper lobe is always present. In about 86% of people at least one more artery, the ascending artery, reaches the upper lobe from below.', sources: [CTISUS, KAWEL, NAGASHIMA_UPPER, FOURDRAIN] },
  artery_left: { side: 'left', from: ['artery_trunk'], lead: 'Carries blood low in oxygen to the whole left lung.',
    course: 'Shorter than the right one and higher. It arches over the left upper lobe bronchus and runs down behind it, then on the outer side of the lower lobe bronchus.',
    ct: 'From the level of the carina to about 2 cm below it, it runs backwards over the left bronchus. Further down it is a round white spot behind and outside the bronchus.',
    size: '', variants: 'The left upper lobe gets between 3 and 8 arteries, 4 on average. They differ more than those of the right upper lobe.', sources: [CTISUS, MUROTA] },
};

// ---- lung veins
const ALONE = 'It runs on its own, not beside {bronchus}, often along the border of the segment. A white branch without a bronchus beside it is usually a vein.';
const BASAL_VEIN_RIGHT = 'Joins the other veins of the base in a short common stem, which meets RV6 and opens as the right inferior pulmonary vein.',
  BASAL_VEIN_LEFT = 'Joins the other veins of the base in a common stem behind the lower lobe bronchus, which meets LV6 and opens as the left inferior pulmonary vein.';
const LEFT_BELOW = 'The veins of the left lower lobe differ least of all: in 194 patients none had an unusual course.';
const VEINS = {
  RB1: { to: 'vein_right_superior', course: 'Runs down in front of the upper lobe bronchus, partly along the border between RS1 and RS3.', variants: 'In 57% of people all of it joins the vein in front of the bronchus. In 26% one part runs with the central vein between RB2 and RB3.', sources: [NAGASHIMA_UPPER] },
  RB2: { to: 'vein_right_superior', course: 'The central vein of the upper lobe. It runs between RB2 and RB3 and lies in the angle between the two bronchi.', variants: 'In about 2 to 8% of people it runs down behind the bronchus intermedius.', sources: [NAGASHIMA_UPPER, XU, POLACZEK] },
  RB3: { to: 'vein_right_superior', course: 'Runs backwards from the front of the upper lobe to the superior pulmonary vein.', variants: 'In about 58% of people a branch of it also takes blood from the middle lobe.', sources: [XU] },
  RB4: { to: 'vein_right_superior', course: 'Joins RV5 to form the middle lobe vein, which runs to the lower edge of the superior pulmonary vein.', variants: 'In about 32% of people a vein of the middle lobe, mostly this one, crosses the horizontal fissure and joins the veins of the upper lobe.', sources: [POLACZEK, HAO] },
  RB5: { to: 'vein_right_superior', course: 'Joins RV4 to form the middle lobe vein, which runs to the lower edge of the superior pulmonary vein, close to the heart.', variants: 'The middle lobe vein opens straight into the left atrium in 8 to 25% of people, depending on the study, and into the inferior vein in 3 to 7%.', sources: [POLACZEK, SHIINA] },
  RB6: { to: 'vein_right_inferior', course: 'Two or three branches from the top of the lower lobe that join into one stem and run to the inferior pulmonary vein.', variants: 'In about 8% of people it opens straight into the left atrium, in about 2% it joins the superior vein.', model: 'Some veins named after RB6 in the source run beside the basal bronchi, so their names are in doubt.', sources: [POLACZEK, SHIINA] },
  RB8: { to: 'vein_right_inferior', course: BASAL_VEIN_RIGHT, variants: 'In 1 to 2% of people it is missing. Then the blood leaves through RV9 and RV5.', model: 'The vein named after RB8 in the source runs beside RB10, so its name is in doubt.', sources: [POLACZEK] },
  RB9: { to: 'vein_right_inferior', course: BASAL_VEIN_RIGHT, sources: [POLACZEK] },
  RB10: { to: 'vein_right_inferior', course: BASAL_VEIN_RIGHT, sources: [POLACZEK] },
  'LB1+2': { to: 'vein_left_superior', course: 'Takes up LV3 and then, in front of the left main bronchus, the veins of the lingula. Together they form the superior pulmonary vein.', variants: 'Rarely (1 to 2%) a part of it runs to the inferior vein.', sources: [POLACZEK] },
  LB3: { to: 'vein_left_superior', course: 'Runs backwards from the front of the upper lobe and joins LV1+2 in front of the bronchus.', sources: [POLACZEK] },
  LB4: { to: 'vein_left_superior', course: 'Runs backwards from the lingula, alone or in one stem with LV5, and joins the superior pulmonary vein from below.', variants: 'In about 4% of people a part of the blood of the lingula leaves through the inferior vein.', sources: [POLACZEK] },
  LB5: { to: 'vein_left_superior', course: 'Runs backwards from the tip of the lingula, alone or in one stem with LV4, and joins the superior pulmonary vein from below.', variants: 'In about 4% of people a part of the blood of the lingula leaves through the inferior vein.', sources: [POLACZEK] },
  LB6: { to: 'vein_left_inferior', course: 'Runs down from the top of the lower lobe and meets the common stem of the basal veins behind the lower lobe bronchus.', variants: LEFT_BELOW, model: 'In the source some pieces of it were named after LB1+2. They join the inferior vein beside LB6, so this model counts them here.', sources: [POLACZEK, SHIINA] },
  'LB7+8': { to: 'vein_left_inferior', course: BASAL_VEIN_LEFT, variants: LEFT_BELOW, sources: [POLACZEK, SHIINA] },
  LB9: { to: 'vein_left_inferior', course: BASAL_VEIN_LEFT, variants: LEFT_BELOW, sources: [POLACZEK, SHIINA] },
  LB10: { to: 'vein_left_inferior', course: BASAL_VEIN_LEFT, variants: LEFT_BELOW, sources: [POLACZEK, SHIINA] },
};
/** Veins on the border of two segments, as named in vessels.glb. */
export const SHARED = [['RB2', 'RB3'], ['RB4', 'RB5'], ['RB8', 'RB9'], ['RB9', 'RB10'], ['LB1+2', 'LB3'], ['LB3', 'LB4'], ['LB7+8', 'LB9']];
const FOUR = 'Four separate openings into the left atrium, two on each side, are found in 82% of people.';
const NARROW = 'In this model the left pulmonary veins are narrower than normal, as in the source.';
const CENTRAL_VEINS = {
  vein_right_superior: { side: 'right', of: ['RB1', 'RB2', 'RB3', 'RB4', 'RB5'], lead: 'Takes blood rich in oxygen from the upper and middle lobe to the left atrium.',
    course: 'The foremost structure of the right hilum. It passes in front of the right pulmonary artery and behind the superior vena cava.', ct: 'In front of the right pulmonary artery and the bronchus intermedius, about 3 to 5 cm below the carina.',
    size: 'Its opening is about 12 mm wide.', variants: 'In 8 to 25% of people, depending on the study, the middle lobe vein has its own opening into the left atrium.', sources: [GRAY, KIM, POLACZEK, SHIINA] },
  vein_right_inferior: { side: 'right', of: ['RB6', 'RB7', 'RB8', 'RB9', 'RB10'], lead: 'Takes blood rich in oxygen from the right lower lobe to the left atrium.',
    course: 'The lowest structure of the right hilum. Its stem is very short: RV6 and the common stem of the basal veins meet just before the heart.', ct: 'Runs almost flat to the left atrium, about 5 to 7 cm below the carina, behind the basal trunk.',
    size: 'Its opening is about 13 mm wide.', variants: FOUR, sources: [GRAY, KIM, CRONIN, POLACZEK] },
  vein_left_superior: { side: 'left', of: ['LB1+2', 'LB3', 'LB4', 'LB5'], lead: 'Takes blood rich in oxygen from the left upper lobe with the lingula to the left atrium.',
    course: 'The foremost structure of the left hilum. It lies in front of the left main bronchus and the upper lobe bronchus.', ct: 'In front of the left upper lobe bronchus, about 2 to 4 cm below the carina.',
    size: 'Its opening is about 10 mm wide.', variants: 'In about 11% of people both left veins join in a common stem longer than 1 cm.', model: NARROW, sources: [GRAY, KIM, POLACZEK] },
  vein_left_inferior: { side: 'left', of: ['LB6', 'LB7+8', 'LB9', 'LB10'], lead: 'Takes blood rich in oxygen from the left lower lobe to the left atrium.',
    course: 'The lowest structure of the left hilum. It runs in front of the descending aorta.', ct: 'Between the left atrium and the descending aorta, about 4 to 7 cm below the carina.',
    size: 'Its opening is about 9 to 10 mm wide.', variants: 'In about 11% of people both left veins join in a common stem longer than 1 cm.', model: NARROW, sources: [GRAY, KIM, POLACZEK] },
};

// ---- heart and great vessels. cut: where to find it on the CT of the horizontal cut (see cutview.js)
const VOLUME = 'Holds about {full} mL when full and {empty} mL when empty (men of 20 to 29 years, lying down).';
const WALLS = 'The source has only the inner surface of the ventricles. Their walls were rebuilt from the position of the coronary vessels.';
const STUMP = 'Only its first part is shown.';
const ORGANS = {
  heart_right_atrium: { blood: ['Receives blood low in oxygen from the whole body and passes it to the right ventricle.', ['great_svc', 'great_ivc', 'heart_right_ventricle']],
    place: 'The right border of the heart. The superior vena cava enters it from above, the inferior vena cava from below.', ct: 'On the right side of the heart, about 3 to 10 cm below the carina, beside the middle lobe.',
    size: [VOLUME, { full: 102, empty: 49 }], beside: ['RB5', 'RB7', 'RB3'], sources: [GRAY, KAWEL] },
  heart_right_ventricle: { blood: ['Pumps blood low in oxygen into the pulmonary trunk and on to both lungs.', ['heart_right_atrium', 'artery_trunk']],
    place: 'The front of the heart, right behind the breastbone.', ct: 'The part of the heart that lies furthest to the front, right behind the breastbone.',
    size: [VOLUME, { full: 174, empty: 83 }], more: 'Its wall is thin, because the pressure in the lung arteries is low: on average 14 mmHg. With each beat its base moves about 19 mm towards the tip of the heart.', beside: ['LB3', 'LB4'], model: WALLS, sources: [GRAY, KAWEL, KOVACS, ZHANG] },
  heart_left_atrium: { blood: ['Receives blood rich in oxygen from the four pulmonary veins and passes it to the left ventricle.', ['vein_right_superior', 'vein_right_inferior', 'vein_left_superior', 'vein_left_inferior', 'heart_left_ventricle']],
    place: 'The back of the heart, below the carina, in front of the oesophagus and the spine.', ct: 'The part of the heart that lies furthest to the back, about 3 to 8 cm below the carina, with a pulmonary vein at each corner.',
    size: [VOLUME, { full: 68, empty: 28 }], more: 'Behind the right pulmonary veins the right lower lobe lies only about 1 mm away from it.', beside: ['RB7'], sources: [GRAY, KAWEL, WALSH] },
  heart_left_ventricle: { blood: ['Pumps blood rich in oxygen into the aorta and on to the whole body.', ['heart_left_atrium', 'great_aorta']],
    place: 'The left border and the tip of the heart. About two thirds of the heart lie to the left of the midline.', ct: 'On the left side of the heart, about 5 to 11 cm below the carina. Its wall is the thickest.',
    size: [VOLUME, { full: 155, empty: 57 }], more: 'Its wall is about 8 mm thick at the base and 6 mm near the tip. With each beat its base moves about 14 mm towards the tip.', beside: ['LB4', 'LB5', 'LB7+8'], model: WALLS, sources: [GRAY, KAWEL, ZHANG] },
  great_aorta: { blood: ['Carries blood rich in oxygen from the left ventricle to the whole body.', ['heart_left_ventricle', 'great_brachiocephalic_artery', 'great_left_common_carotid', 'great_left_subclavian']],
    place: 'Rises behind the breastbone, arches backwards and to the left over the left hilum, and runs down on the left side of the spine.', ct: 'Above the carina the arch lies lengthways, like a band. From the carina downwards you see the aorta twice: the ascending part in front, the descending part beside the spine.',
    size: 'Inner width about 27 mm in the ascending part and 19 mm in the descending part (men).', beside: ['RB3', 'LB1+2', 'LB6', 'LB10'], model: 'The descending part was rebuilt with an even width, because the pieces of the source did not match.', sources: [GRAY, KAWEL] },
  great_brachiocephalic_artery: { blood: ['Carries blood to the right arm and to the right side of the head and neck.', ['great_aorta']],
    place: 'The first and largest branch of the aortic arch. It runs up and to the right, in front of the trachea.', ct: 'Above the aortic arch, in front of the trachea: the first of three round vessels from right to left.',
    size: '4 to 5 cm long.', variants: 'The arch has three separate branches in 81% of people. In 14% this artery and the left common carotid artery share their origin.', model: STUMP, sources: [GRAY, ARCHES] },
  great_left_common_carotid: { blood: ['Carries blood to the left side of the head and neck.', ['great_aorta']],
    place: 'The second branch of the aortic arch. It runs up on the left side of the trachea.', ct: 'Above the aortic arch, to the left of the trachea: the middle one of three round vessels, usually the smallest.',
    size: '', beside: ['LB1+2'], variants: 'In 14% of people it shares its origin with the brachiocephalic artery.', model: STUMP, sources: [GRAY, ARCHES] },
  great_left_subclavian: { blood: ['Carries blood to the left arm.', ['great_aorta']],
    place: 'The third branch of the aortic arch. It runs up along the inner side of the left lung and leaves a groove there.', ct: 'Above the aortic arch, the vessel furthest to the back and to the left. It touches LS1+2.',
    size: '', beside: ['LB1+2'], variants: 'In about 3% of people the left vertebral artery leaves the arch between this artery and the left common carotid artery.', model: STUMP, sources: [GRAY, ARCHES] },
  great_svc: { blood: ['Brings blood low in oxygen from the head, the neck and the arms to the right atrium.', ['great_brachiocephalic_vein_right', 'great_brachiocephalic_vein_left', 'great_azygos', 'heart_right_atrium']],
    place: 'Runs straight down on the right side of the ascending aorta, in front of the right hilum.', ct: 'To the right of the ascending aorta, from about 3 cm above the carina to 4 cm below it.',
    size: 'About 7 cm long. Its cross-section is 1.1 to 4.4 cm² in healthy people: it changes with breathing and filling.', beside: ['RB1', 'RB3'], variants: 'In up to 0.5% of people a second superior vena cava lies on the left.',
    model: 'In the source it ends too high. Its lower part was cut from the upper end of the right atrium.', sources: [MAHLON, LIN, OVERGAARD] },
  great_ivc: { blood: ['Brings blood low in oxygen from the legs and the belly to the right atrium.', ['heart_right_atrium']],
    place: 'Runs up behind the liver and through the diaphragm. Only about 2.5 cm of it lie in the chest.', ct: 'Below the heart, on the right in front of the spine, close to RS7. Further down it lies at the back of the liver.',
    size: '', more: 'Breathing in pulls more blood through it: from 74 to 114 mL with each heartbeat.', beside: ['RB7'], sources: [GRAY, FOOTE, KUZO] },
  great_azygos: { blood: ['Brings blood from the wall of the chest to the superior vena cava.', ['great_svc']],
    place: 'Runs up on the right side of the spine and arches forwards over the right main bronchus to the superior vena cava.', ct: 'The arch lies at the level of the carina or just above it, on the right side of the trachea. Below that it is a small round spot in front of the spine.',
    size: '', beside: ['RB6', 'RB10', 'RB1'], variants: 'Its arch lies at the level of the vertebrae T5 to T6 in most people.', model: 'In the source its arch ran through the right main bronchus. It was moved 8 mm up and 9 mm to the right.', sources: [AZYGOS, MIRJALILI] },
  great_brachiocephalic_vein_right: { blood: ['Brings blood from the right arm and the right side of the head to the superior vena cava.', ['great_svc']],
    place: 'Runs almost straight down behind the right collarbone, along the inner side of the right lung.', ct: 'Above the carina, on the right in front, beside RS1.',
    size: 'About 2.5 cm long.', beside: ['RB1'], sources: [GRAY] },
  great_brachiocephalic_vein_left: { blood: ['Brings blood from the left arm and the left side of the head to the superior vena cava.', ['great_svc']],
    place: 'Crosses from left to right behind the breastbone, in front of the branches of the aortic arch.', ct: 'Just above the aortic arch it lies lengthways across the picture, right behind the breastbone.',
    size: 'About 6 cm long, more than twice as long as the right one.', beside: ['LB1+2'], sources: [GRAY] },
};

// ---- ids
export const artery = id => `artery_${nodeId(id)}`, vein = id => `vein_${nodeId(id)}`;
const shared = ([a, b]) => `vein_${nodeId(a)}__${nodeId(b)}`;
const veinsOf = id => [...(VEINS[id] ? [vein(id)] : []), ...SHARED.filter(p => p.includes(id)).map(shared)];
const bronchusOf = id => SEGMENTS.find(s => segmentId(s.id) === id)?.id; // RS3 -> RB3
/** The segments a vessel belongs to: artery_RB3 -> [RB3], vein_RB4__RB5 -> [RB4, RB5], the central ones -> []. */
const owners = id => (/^(artery|vein)_[RL]B/.test(id) ? id.replace(/^[a-z]+_/, '').split('__').map(n => SEGMENTS.find(s => nodeId(s.id) === n).id) : []);

/** bronchus, segment, lobe, lung, artery, vein, heart, great; null for an unknown id */
export function groupOf(id) {
  if (byId(id) || bronchus(id)) return 'bronchus';
  if (bronchusOf(id)) return 'segment';
  const g = id?.split('_')[0];
  return { lobe: LOBE_CARDS, lung: LUNG_CARDS }[g]?.[id.slice(5)] ? g : LISTS[g]?.includes(id) ? g : null;
}
export const LISTS = {
  artery: [...Object.keys(CENTRAL_ARTERIES), ...Object.keys(ARTERIES).map(artery)],
  vein: [...Object.keys(CENTRAL_VEINS), ...Object.keys(VEINS).map(vein), ...SHARED.map(shared)],
  heart: Object.keys(ORGANS).filter(k => k.startsWith('heart')), great: Object.keys(ORGANS).filter(k => k.startsWith('great')),
  segment: SEGMENTS.map(s => segmentId(s.id)), lobe: LOBES.map(l => `lobe_${l.id}`), lung: ['lung_right', 'lung_left'],
};
export const isCentral = id => id in CENTRAL_ARTERIES || id in CENTRAL_VEINS;

/** 'right', 'left', or '' for the middle of the chest */
export function sideOf(id) {
  const g = groupOf(id), side = s => ({ R: 'right', L: 'left' }[s[0]]);
  if (g === 'bronchus') return (bronchus(id) ?? byId(id)).side;
  if (g === 'segment') return side(id);
  if (g === 'lobe') return side(id.slice(5));
  if (g === 'lung') return id.slice(5);
  if (g === 'artery' || g === 'vein') return (CENTRAL_ARTERIES[id] ?? CENTRAL_VEINS[id])?.side ?? side(owners(id)[0]);
  return '';
}

export function nameOf(id) {
  const g = groupOf(id);
  if (g === 'bronchus') return bronchus(id) ? t(bronchus(id).name) : label(id);
  if (g === 'segment') return segmentLabel(bronchusOf(id));
  if (g === 'lobe') return t(LOBES.find(l => l.id === id.slice(5)).name);
  if (g === 'lung') return t(id === 'lung_right' ? 'Right lung' : 'Left lung');
  return owners(id).length ? vesselLabel(owners(id), g) : t(ORGAN_NAMES[id] ?? STEM_NAMES[id]);
}
/** RA3, RV3, RS4 | RS5; for the others the whole name */
export const shortName = id => (owners(id).length > 1 ? owners(id).map(segmentId).join(' | ') : owners(id).length ? owners(id)[0].replace('B', id[0] === 'a' ? 'A' : 'V') : nameOf(id));

/** The same place in the other display: bronchi or lungs. Vessels and organs belong to both. */
export function inShape(id, shape) {
  const g = groupOf(id);
  if (shape === 'lungs' && g === 'bronchus') {
    const b = bronchus(id);
    return !b ? segmentId(id) : b.lobe ? `lobe_${b.lobe}` : b.side ? `lung_${b.side}` : null;
  }
  if (shape === 'bronchi') return g === 'segment' ? bronchusOf(id) : g === 'lobe' ? LOBE_CARDS[id.slice(5)].bronchus : g === 'lung' ? LUNG_CARDS[id.slice(5)].main : id;
  return id;
}

const inside = id => { // the segments of a lobe, a lung, a large bronchus or a vessel
  const g = groupOf(id);
  return g === 'segment' ? [bronchusOf(id)] : g === 'lobe' ? SEGMENTS.filter(s => s.lobe === id.slice(5)).map(s => s.id) : g === 'lung' ? SEGMENTS.filter(s => s.side === id.slice(5)).map(s => s.id)
    : g === 'bronchus' ? (byId(id) ? [id] : beyond(id).filter(byId)) : id in CENTRAL_VEINS ? CENTRAL_VEINS[id].of : id === 'artery_trunk' ? SEGMENTS.map(s => s.id)
      : id in CENTRAL_ARTERIES ? SEGMENTS.filter(s => s.side === CENTRAL_ARTERIES[id].side).map(s => s.id) : owners(id);
};
export const segmentsOf = inside;

/** Everything that keeps its colour when this part is chosen: what belongs to it, and the way back to the trachea or to the heart. */
export function related(id) {
  const g = groupOf(id), all = inside(id), out = new Set([id]), add = list => list.forEach(x => out.add(x));
  const arteries = list => list.flatMap(s => (ARTERIES[s] ? [artery(s)] : [])), veins = list => list.flatMap(veinsOf);
  if (g === 'bronchus') add([...wayBack(id), ...beyond(id), ...arteries(all), ...veins(all)]);
  else if (g === 'segment' || g === 'lobe' || g === 'lung') add([...all, ...all.map(segmentId), ...all.flatMap(wayBack), ...arteries(all), ...veins(all)]);
  else if (g === 'artery') {
    add(id in CENTRAL_ARTERIES ? arteries(all) : [...all, ...all.map(segmentId)]);
    if (id === 'artery_trunk') add(['artery_right', 'artery_left', 'heart_right_ventricle']); else add(['artery_trunk', `artery_${sideOf(id)}`]);
  } else if (g === 'vein') add([...(id in CENTRAL_VEINS ? veins(all) : [...all, ...all.map(segmentId), VEINS[all[0]].to]), 'heart_left_atrium']);
  else if (g) add(ORGANS[id].blood[1]);
  return out;
}

// ---- the cards
/** {code, name, lead, rows, sources}. A text is a string or [string, values]; a value {t: text} is translated too.
 * rows: [title, text] or [title, {to: ids, varies: ids, text}] for buttons that lead to other parts. */
export function card(id) {
  const g = groupOf(id), key = id.slice(5), some = rows => rows.filter(([, x]) => x && (!x.to || x.to.length));
  if (g === 'segment') {
    const b = bronchusOf(id), s = byId(b), d = LUNG_SEGMENTS[b], [n, low, high] = d.share, near = [...s.neighbours, ...s.mayTouch];
    const mine = own => near.filter(x => (byId(x).lobe === s.lobe) === own).map(segmentId);
    return { code: id, name: ['{name} segment', { name: { t: s.name } }], lead: { t: LOBES.find(l => l.id === s.lobe).name }, sources: d.sources, rows: some([
      ['Where it lies', d.place], ['On horizontal CT slices', d.ct], ['Size', ['About {n}% of both lungs together (middle half of people: {low} to {high}%).', { n, low, high }]],
      ['Lies beside', { to: d.beside ?? [] }], ['Next to it in the same lobe', { to: mine(true) }], ['Across a fissure', { to: mine(false), varies: s.mayTouch.map(segmentId) }],
      ['Its bronchus', { to: [b] }], ['Its artery', ARTERIES[b] ? { to: [artery(b)] } : 'Not in this model: the source has none.'], ['Its veins', veinsOf(b).length ? { to: veinsOf(b) } : 'Not in this model: the source has none.'],
      ['Worth knowing', d.know], ['Common variants', d.variants]]) };
  }
  if (g === 'lobe') {
    const d = LOBE_CARDS[key];
    return { name: { t: LOBES.find(l => l.id === key).name }, sources: d.sources, rows: some([['Where it lies', d.place], ['Segments', { to: inside(id).map(segmentId) }], ['On horizontal CT slices', d.ct], ['Size', [MEAN, { m: d.m.toFixed(2), w: d.w.toFixed(2) }]],
      ['Its bronchus', { to: [d.bronchus] }], ['Common variants', d.variants]]) };
  }
  if (g === 'lung') {
    const d = LUNG_CARDS[key];
    return { name: { t: key === 'right' ? 'Right lung' : 'Left lung' }, lead: d.lead, sources: [GRAY, BAKKER, MURLIMANJU, TANG, MUMMY], rows: some([['Where it lies', d.place], ['Lobes', { to: LOBES.filter(l => l.side === key).map(l => `lobe_${l.id}`) }],
      ['Size', [MEAN, { m: d.m.toFixed(2), w: d.w.toFixed(2) }]], ['Order at the hilum', d.hilum], ['Marks of the neighbours', d.marks], ['Lies beside', { to: d.beside }],
      ['Its bronchus', { to: [d.main] }], ['Its artery', { to: [d.artery] }], ['Its veins', { to: d.veins }], ['About mucus plugs', PLUGS]]) };
  }
  if (id in CENTRAL_ARTERIES) {
    const d = CENTRAL_ARTERIES[id];
    return { name: { t: STEM_NAMES[id] }, lead: d.lead, sources: d.sources, rows: some([['Arises from', { to: d.from }], ['Divides into', { to: d.into ?? inside(id).filter(s => ARTERIES[s]).map(artery) }],
      ['How it runs', d.course], ['On horizontal CT slices', d.ct], ['Usual size', d.size], ['Common variants', d.variants]]) };
  }
  if (id in CENTRAL_VEINS) {
    const d = CENTRAL_VEINS[id];
    return { name: { t: STEM_NAMES[id] }, lead: d.lead, sources: d.sources, rows: some([['Opens into', { to: ['heart_left_atrium'] }], ['Collects', { to: [...new Set(d.of.flatMap(veinsOf))] }],
      ['How it runs', d.course], ['On horizontal CT slices', d.ct], ['Usual size', d.size], ['Common variants', d.variants], ['About this 3D model', d.model]]) };
  }
  if (g === 'artery') {
    const [b] = owners(id), d = ARTERIES[b], segment = segmentId(b);
    return { code: shortName(id), name: ['{name} segmental artery', { name: { t: byId(b).name } }], lead: ['Brings blood low in oxygen to {segment}.', { segment }], sources: [...d.sources, DUNICAN, MATSUOKA], rows: some([
      ['Arises from', { to: [`artery_${sideOf(id)}`] }], ['How it runs', d.course], ['On horizontal CT slices', [BESIDE_BRONCHUS, { bronchus: b }]], ['Compared with its bronchus', WIDTH],
      ['Its segment', { to: [segment] }], ['Its bronchus', { to: [b] }], ['Common variants', d.variants]]) };
  }
  if (g === 'vein') {
    const all = owners(id);
    if (all.length > 1) {
      const [a, b] = all.map(segmentId);
      return { name: ['Vein between {a} and {b}', { a, b }], lead: ['Takes blood rich in oxygen away from both segments.', {}], sources: [POLACZEK], rows: [['Drains into', { to: [VEINS[all[0]].to] }],
        ['How it runs', 'It lies on the border of the two segments and takes blood from both. Surgeons follow such veins to find the border.'], ['On horizontal CT slices', 'A white branch without a bronchus beside it, in the gap between the bronchi of the two segments.'],
        ['Its segments', { to: [a, b] }], ['About this 3D model', 'The borders between segments are estimated, so it is not certain which veins are shared.']] };
    }
    const d = VEINS[all[0]], segment = segmentId(all[0]);
    return { code: shortName(id), name: ['{name} segmental vein', { name: { t: byId(all[0]).name } }], lead: ['Takes blood rich in oxygen away from {segment}.', { segment }], sources: d.sources, rows: some([
      ['Drains into', { to: [d.to] }], ['How it runs', d.course], ['On horizontal CT slices', [ALONE, { bronchus: all[0] }]], ['Its segment', { to: [segment] }], ['Its bronchus', { to: all }], ['Common variants', d.variants], ['About this 3D model', d.model]]) };
  }
  const d = ORGANS[id];
  return { name: { t: ORGAN_NAMES[id] }, lead: d.blood[0], sources: d.sources, rows: some([['Joined to', { to: d.blood[1] }], ['Where it lies', d.place], ['On horizontal CT slices', d.ct], ['Usual size', d.size], ['Worth knowing', d.more],
    ['Lung segments beside it', { to: (d.beside ?? []).map(segmentId) }], ['Common variants', d.variants], ['About this 3D model', d.model]]) };
}
/** A text of a card in the chosen language. */
export const say = x => (!x ? '' : typeof x === 'string' ? t(x) : x.t ? t(x.t) : t(x[0], Object.fromEntries(Object.entries(x[1]).map(([k, v]) => [k, v.t ? t(v.t) : v]))));
