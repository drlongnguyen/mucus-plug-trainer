# Mucus Plug Trainer

A learning app for the 18 lung segments and their airways, leading up to reading mucus plugs on chest CT. Stage 1 (the map) and stage 2 (following airways on CT) are built. For learning only, not for clinical use.

## Use it online

Open https://drlongnguyen.github.io/mucus-plug-trainer/. Nothing to install. Quiz answers are saved only in your own browser.

The first CT scan takes a moment to load (about 30 MB).

To review the anatomy text, choose each segment in Explore and check what it arises from, its neighbours and its variants. Comments are welcome under Issues on this page, or directly to the author.

## Use it on a Mac without internet

1. Double-click `Start Trainer.command`. The app opens in your browser. It works offline.
2. Keep the Terminal window open while you use the app. Close that window to stop it.

- **Explore:** arteries (blue) and veins (red) can be added to the bronchi or the lungs. Click a branch or choose a segment to see its name, where it arises, its neighbours and common variants. Drag to rotate, scroll to zoom.
- **Quiz:** name the yellow branch, or find a named branch on the tree. Segments you get wrong come back more often.
- **CT:** scroll a real chest CT in three linked views. Once a radiologist has checked the airway names on a scan, a tour leads to each segment, and you can practise finding and naming them without labels.
- **Progress:** your last 40 questions against the 90% target, and results per segment.

On a Mac, your answers are kept in `progress/answers.jsonl`. Copy that file to back them up; delete it to start again.

## Check the airway names (for a radiologist)

Open **CT**, choose a scan, then **Check names**. For each of the 18 segments, mark the yellow airway as right, wrong or not sure, then copy the result and send it to the author. Only segments marked as right are then taught and scored on that scan.

## Know the limits

- The anatomy text (`app/public/js/segments.js`) is a draft. It was revised after one round of comments and compared with the studies below, but has not been checked by a radiologist. Once it has, set `TEXT_CHECKED` in that file.
- The 3D lungs in Explore are simulated: the model has no lung surface, so they were shaped from its ribs, diaphragm and heart, and the fissures and segment borders were estimated from its bronchi and arteries. The arrangement was compared with published anatomical plates; no artwork was copied. The two right fissures are flat surfaces that keep the bronchi on their own side, with slopes measured on CT, set at the 4th and 6th rib cartilages. Lobe sizes lie within the range of 32 volunteers on supine CT (https://pmc.ncbi.nlm.nih.gov/articles/PMC7490509/).
- Arteries and veins come from the same source model, 190 meshes, none drawn in. The source has no artery for RB7. Five pieces (FJ2939 to FJ2943) are named after LB1+2 in the source, but join the inferior pulmonary vein and run beside the LB6 bronchus: here they are the vein of LB6. Two pieces (FJ3054, FJ3055) are named after RB7 but run beside the RB6 bronchus: here they belong to RB6. Some veins named after RB6 and RB8 also do not fit their bronchus; those keep the source's name, with a note on the card.
- Veins run between segments, but the source gives each to one. Pieces that run along the border of two segments of a lobe are named after both and light up for both. This relies on the estimated borders, so it is approximate.
- Left out of the source model, because they lie about 15 cm below the diaphragm: FJ2041 and FJ2044, both "Right anterior segmental artery" (FMA8620).
- The coloured segments on CT come from the real scan. The lobes were found by software and follow the visible fissures, usually within a few millimetres (the fissure between the right upper and middle lobes is very faint on patient 7). The borders between segments inside a lobe are estimates: every point goes to the nearest segmental bronchus. True borders follow the veins between segments.
- Segments shown in grey on CT have an airway name that is in doubt on that scan: the reviewer was unsure, or this project held the name back because the segment map does not fit it.
- The tree is one person's anatomy. Real patients vary. It shows no clear medial branch for LB7+8.

## Sources

- CT scans and airway outlines: AeroPath, https://doi.org/10.5281/zenodo.10069289 (CC BY 4.0), patients 7 and 4. Changed: cropped, resampled, stored in 8 bits. Airway names, lobes and segments added by this project.
- Lobes: found with lungmask, https://github.com/JoHof/lungmask (Apache 2.0)
- Branching percentages: Adamczyk et al. 2013, https://doi.org/10.12659/PJR.883765 (CT virtual bronchoscopy, 100 adults, Table 4)
- Borders between segments S1+2 and S4, and S6 and S7: https://doi.org/10.21037/tlcr.2019.12.21 (3D reconstruction, 500 patients)

## For developers

- Tests: `app/tests/run_all.sh`, or the same tests side by side: `app/tests/run_parallel.sh`
- Rebuild the 3D model: see the top of `app/tools/build_model.py`.
- Rebuild a CT scan: see the top of `app/tools/build_scan.py`. Rebuild the 3D lungs: `app/tools/build_lungs.py`; the vessels: `app/tools/build_vessels.py`. After a radiologist has checked the names, correct `app/tools/scan_names/<scan>.json` and fill in `check` (who, when, and which segments were confirmed). The built scan files are on the `gh-pages` branch, under `scans/`.

3D model: BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International. 3D display: three.js (MIT).
