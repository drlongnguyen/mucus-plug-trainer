# Mucus Plug Trainer

A learning app for the 18 lung segments and their airways, leading up to reading mucus plugs on chest CT. Stage 1 (the map) and stage 2 (following airways on CT) are built. For learning only, not for clinical use.

## Use it online

Open https://drlongnguyen.github.io/mucus-plug-trainer/. Nothing to install. Quiz answers are saved only in your own browser.

The first CT scan takes a moment to load (about 30 MB).

To review the anatomy text, choose each segment in Explore and check what it arises from, its neighbours and its variants. Comments are welcome under Issues on this page, or directly to the author.

## Use it on a Mac without internet

1. Double-click `Start Trainer.command`. The app opens in your browser. It works offline.
2. Keep the Terminal window open while you use the app. Close that window to stop it.

- **Explore:** arteries (blue), veins (red), the heart and the great vessels can be added to the bronchi or the lungs. Look at both lungs or at one of them, also from its inner side, from above and from below. **Horizontal cut** shows a real CT slice beside the 3D view, seen from below, with a slider from top to base: lung or soft-tissue window, segment colours, vessels and airways on and off, names on pointing. Click a branch or choose a segment to see its name, where it arises, its neighbours and common variants. Drag to rotate, scroll to zoom.
- **Cards:** with the bronchi you read about the bronchus; with the lungs about the lung, the lobe or the segment: where it lies, where to look on horizontal CT slices, its share of the lungs, what lies beside it, its bronchus, artery and veins. Arteries, veins, the four chambers and the great vessels have cards of their own. Buttons on a card lead from one part to the next, for example from a segment to its artery and on to the heart, and switch on what is needed to see it. In the horizontal cut the chosen vessel or part of the heart is coloured.
- **Large bronchi:** the trachea, main, lobar and basal bronchi have their own names, colours and cards, like the segmental bronchi. Grey is for the trachea and central bronchi, one sand colour for all lobar bronchi; the lobe colours begin at the segmental bronchi. Choose one and everything it supplies stays in colour. Among the coloured lungs these bronchi stay grey, because there a colour stands for a segment number.
- **English and Vietnamese:** switch at the top right, or add `?lang=vi` to the address.
- **Quiz:** name the yellow branch, or find a named branch on the tree. Segments you get wrong come back more often.
- **CT:** scroll a real chest CT in three linked views. Once a radiologist has checked the airway names on a scan, a tour leads to each segment, and you can practise finding and naming them without labels.
- **Reading cases** (in CT): a worked example with 17 mucus plugs, step by step, then 13 whole scans to read alone. Mark every plug, choose its segment, tick off the 18 segments; then the app compares your marks with those of the experts who read the same scans. Some scans have no plug.
- **Progress:** your last 40 questions against the 90% target, and results per segment.

On a Mac, your answers are kept in `progress/answers.jsonl`. Copy that file to back them up; delete it to start again.

## Check the airway names (for a radiologist)

Open **CT**, choose a scan, then **Check names**. For each of the 18 segments, mark the yellow airway as right, wrong or not sure, then copy the result and send it to the author. Only segments marked as right are then taught and scored on that scan.

## Know the limits

- The anatomy text (`app/public/js/segments.js` for the bronchi, `app/public/js/anatomy.js` for lungs, vessels and heart) is a draft. It was revised after one round of comments and compared with the studies below, but has not been checked by a radiologist. Once it has, set `TEXT_CHECKED` in that file.
- The 3D lungs in Explore are simulated: the source model has bronchi, ribs, diaphragm and heart, but no lungs. Their surface is the lung surface of a real CT (AeroPath patient 7), bent gently and as a whole until it lies against ribs, diaphragm, spine, heart and great vessels of this body, as in quiet breathing (3.5 litres together). The hilum is open where the main bronchi and central vessels enter, the left lung leaves a cardiac notch, and the base is hollow over the diaphragm. The curves of the three fissures come from the same CT; they were moved (8 to 21 mm on average) until every bronchus lies in its own lobe. The borders inside a lobe are estimates: each point goes to the nearest bronchus or artery on a way that avoids crossing veins, guided by a short table of where each segment belongs, compared with published anatomical plates (no artwork was copied) and with the two CT scans, and evened. The arrangement was also compared with axial CT anatomy. Segment sizes were adjusted to the medians of 253 people with normal CT (Kumeda 2026, below), measured in deep breath: 15 of the 18 lie within the middle half of those people. The two segments of the middle lobe are a little larger (RS4 5.7% and RS5 6.2% of both lungs), because the bronchi of this body leave the middle lobe more room, and left S3 is a little smaller (6.9%).
- One bronchus was turned: in the source model RB7 points inwards, up to 4 mm into the right atrium. In both CT scans it runs almost straight down and a little forwards, 47 and 28 degrees away from that. It was turned to the mean of these two directions; its length stayed (50 mm; on CT 49 and 51 mm).
- The source model draws the bronchi of each side, from the main bronchus to the base, as one tube. For the names and colours it was divided, mostly by flat cuts; where three branches leave together (right upper lobe), every point belongs to the nearest centre line. Nothing was added or moved. Where one bronchus ends and the next begins is a convention: here a lobar bronchus begins at the wall line of the central bronchus it leaves, so the left main bronchus and the bronchus intermedius end at the first lobar opening.
- Arteries and veins come from the same source model, 190 pieces, none drawn in. The pieces were joined into one smooth surface for the arteries and one for the veins, with rounded corners where branches leave, and then divided by name. Six pieces of veins that ran through the wall of the heart in the source were moved out to its surface, by up to 7 mm. The source has no artery for RB7, and no vein that runs beside it. Five pieces (FJ2939 to FJ2943) are named after LB1+2 in the source, but join the inferior pulmonary vein and run beside the LB6 bronchus: here they are the vein of LB6. Two pieces (FJ3054, FJ3055) are named after RB7 but run beside the RB6 bronchus: here they belong to RB6. Some veins named after RB6 and RB8 also do not fit their bronchus; those keep the source's name, with a note on the card.
- Veins run between segments, but the source gives each to one. Pieces that run along the border of two segments of a lobe are named after both and light up for both. This relies on the estimated borders, so it is approximate.
- Heart and great vessels (`app/public/data/heart.glb`) come from the same source model. It has no walls of the ventricles: they were rebuilt, 9 mm on the left and 3.8 mm on the right, from the position of the coronary vessels. Where pieces of the source ran through each other, the bronchi stayed, and the arch of the azygos vein was moved 8 mm up and 9 mm to the right, over the right main bronchus. The lower part of the superior vena cava was taken from the right atrium. The aorta keeps its course, but in the source its arch and its descending part are two pieces of 25 and 17 mm with a step between them; here the width falls evenly from 25 to 17.6 mm, as in healthy men (Kawel-Boehm 2025, https://doi.org/10.1016/j.jocmr.2025.101853). The heart is at rest, in a lying person.
- Left out of the source model, because they lie about 15 cm below the diaphragm: FJ2041 and FJ2044, both "Right anterior segmental artery" (FMA8620).
- The horizontal cut in Explore shows another person (AeroPath patient 4), not the 3D model. The levels are matched at the top of the lungs, the carina, the middle lobe bronchus and the base; shapes differ. Vessels, heart, organs and bones were named by software (TotalSegmentator) and not checked one by one. The four chambers of the heart and the large lung vessels are not told apart by it: the names of the chambers were written on one slice by hand, and the levels that show each vessel well were read from the pictures. Patient 7 is not used there, because it is the test scan of the CT tab.
- Reading cases: the key is the agreement of two readers (a pulmonologist with 12 years of experience and a radiology resident) of the study by Sonoda et al.; it was made for that study and is not perfect. It gives places, not segments. The lobe of each plug was found by software; the segment is only an estimate from its place in the lobe, right for about 80% of points when tried on two scans with known names. The order of the cases says nothing. These scans were made to look for lung nodules; nothing is known about asthma or COPD.
- The Vietnamese text was translated by Claude and has not been checked by a radiologist.
- The coloured segments on CT come from the real scan. The lobes were found by software and follow the visible fissures, usually within a few millimetres (the fissure between the right upper and middle lobes is very faint on patient 7). The borders between segments inside a lobe are estimates: every point goes to the nearest segmental bronchus. True borders follow the veins between segments.
- Segments shown in grey on CT have an airway name that is in doubt on that scan: the reviewer was unsure, or this project held the name back because the segment map does not fit it.
- On patient 4 all 18 names are confirmed. The map drawn from them gives LS9 only 1.6% of both lungs (normally about 4%) and almost nothing of the outer side, where it usually lies. This may be how this patient is built, or a sign that one outer branch counted to LB7+8 belongs to LB9. The app says so.
- The tree is one person's anatomy. Real patients vary. It shows no clear medial branch for LB7+8.

## Sources

Authors, licences and changes are also in the app (**Credits and licences**, at the bottom of every page); the full list with the licence texts is in `app/public/licences.txt`.

- 3D model: BodyParts3D, Mitsuhashi et al. 2009, https://doi.org/10.1093/nar/gkn613 (CC BY 4.0). Changed, see above.
- CT scans and airway outlines: AeroPath, https://doi.org/10.5281/zenodo.10069289 (CC BY 4.0), Støverud et al. 2024, https://doi.org/10.1371/journal.pone.0311416, patients 7 and 4. Changed: cropped, resampled, stored in 8 bits. Airway names, lobes and segments added by this project. The lung surface and the fissures of patient 7 are also used, bent to fit, in the 3D lungs in Explore.
- Reading cases, scans: LIDC-IDRI, Armato et al., https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX (CC BY 3.0), and Armato et al. 2011, https://doi.org/10.1118/1.3528204; The Cancer Imaging Archive, Clark et al. 2013, https://doi.org/10.1007/s10278-013-9622-7; downloaded from the NCI Imaging Data Commons, Fedorov et al. 2023, https://doi.org/10.1148/rg.230180. Changed: cropped, very thin slices averaged in pairs, stored in 8 bits. We acknowledge the National Cancer Institute and the Foundation for the National Institutes of Health, and their critical role in the creation of the free publicly available LIDC/IDRI Database.
- Reading cases, key: Sonoda et al. 2025, https://doi.org/10.1183/23120541.00377-2025; masks from https://github.com/miscelllaneous/MucusPlugDetector (MIT licence)
- Rule for mucus plugs: Dunican et al. 2018, https://doi.org/10.1172/JCI95693
- Vessels, heart, organs and bones on the slices of the horizontal cut: found with TotalSegmentator 2.16, https://github.com/wasserth/TotalSegmentator (Apache 2.0), tasks `total` and `lung_vessels`; Wasserthal et al. 2023, https://doi.org/10.1148/ryai.230024
- Lobes: found with lungmask, https://github.com/JoHof/lungmask (Apache 2.0)
- Branching percentages: Adamczyk et al. 2013, https://doi.org/10.12659/PJR.883765 (CT virtual bronchoscopy, 100 adults, Table 4)
- Subsuperior bronchus on the right and the artery of RB7: Nagashima et al. 2017, https://doi.org/10.1007/s11748-017-0754-4 (3D CT, 270 patients)
- Large bronchi, sizes: Mi et al. 2015, https://doi.org/10.1371/journal.pone.0123177 (CT, 2107 adults). Lengths of lobar bronchi: measured by this project on the two CT scans in the app
- Large bronchi, course: CTisus, https://www.ctisus.com/learning/features/mdct/mdct-syllabus-chest-row-ct
- Large bronchi, variants: Ghaye 2001, https://doi.org/10.1148/radiographics.21.1.g01ja06105; Unlu 2016, https://doi.org/10.1097/RTI.0000000000000229; Suzuki 2010, https://doi.org/10.1007/s11604-009-0405-5; Zhao 2009, https://doi.org/10.1007/s00276-008-0404-8
- Collapse of lobes: Lee 1994, https://doi.org/10.2214/ajr.163.1.8010243; Woodring 1996, https://doi.org/10.1097/00005382-199621000-00003; Gudbjartsson 2012, https://doi.org/10.1159/000336238
- Segment volumes: Kumeda et al. 2026, https://doi.org/10.1016/j.xjon.2026.101580 (253 people with normal CT)
- Lungs, lobes, lung vessels, heart and great vessels: 43 papers, books and web pages, named with a link on each card (`app/public/js/anatomy.js`). Among them: volumes of the lobes, Bakker et al. 2025, https://doi.org/10.1007/s00330-024-11123-6; arteries and veins, Nagashima et al. 2015, https://doi.org/10.1007/s11748-015-0531-1, Murota et al. 2025, https://doi.org/10.1007/s11604-024-01670-9, Fourdrain et al. 2018, https://doi.org/10.1007/s00276-017-1914-z, Polaczek et al. 2020, https://doi.org/10.21037/jtd.2020.01.34; the heart, Kawel-Boehm et al. 2025, https://doi.org/10.1016/j.jocmr.2025.101853
- Borders between segments S1+2 and S4, and S6 and S7: https://doi.org/10.21037/tlcr.2019.12.21 (3D reconstruction, 500 patients)

## For developers

- Tests: `app/tests/run_all.sh`, or the same tests side by side: `app/tests/run_parallel.sh`
- Rebuild the 3D model: see the top of `app/tools/build_model.py`.
- Rebuild a CT scan: see the top of `app/tools/build_scan.py`; the slices of the horizontal cut: `app/tools/build_cut.py`; the reading cases: `app/tools/fetch_lidc.py`, then `app/tools/build_reading.py`.
- Texts: the English text is the key, `app/public/js/vi.js` and `vi-anatomy.js` hold the Vietnamese. `app/tests/i18n.test.mjs` fails when one is missing.
- Rebuild the 3D lungs: `app/tools/build_lungs.py` (after `build_model.py` and `build_heart.py`; it needs the built patient 7 scan); the vessels: `app/tools/build_vessels.py`; the heart: `app/tools/build_heart.py`. After a radiologist has checked the names, correct `app/tools/scan_names/<scan>.json` and fill in `check` (who, when, and which segments were confirmed). The built scan files are on the `gh-pages` branch, under `scans/`.

3D model: BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International. 3D display: three.js (MIT).
