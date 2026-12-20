# Mucus Plug Trainer

A learning app for the 18 lung segments and their airways, leading up to reading mucus plugs on chest CT. Stage 1 (the map) is built. For learning only, not for clinical use.

## Use it online

Open https://drlongnguyen.github.io/mucus-plug-trainer/. Nothing to install. Quiz answers are saved only in your own browser.

To review the anatomy text, choose each segment in Explore and check what it arises from, its neighbours and its variants. Comments are welcome under Issues on this page, or directly to the author.

## Use it on a Mac without internet

1. Double-click `Start Trainer.command`. The app opens in your browser. It works offline.
2. Keep the Terminal window open while you use the app. Close that window to stop it.

- **Explore:** click a branch or choose a segment to see its name, where it arises, its neighbours and common variants. Drag to rotate, scroll to zoom.
- **Quiz:** name the yellow branch, or find a named branch on the tree. Segments you get wrong come back more often.
- **Progress:** your last 40 questions against the 90% target, and results per segment.

On a Mac, your answers are kept in `progress/answers.jsonl`. Copy that file to back them up; delete it to start again.

## Know the limits

- The anatomy text (`app/public/js/segments.js`) is a draft. It was revised after one round of comments and compared with the studies below, but has not been checked by a radiologist. Once it has, set `TEXT_CHECKED` in that file.
- Segment territories are computed from the nearest bronchi and arteries. They are approximate, not true segment borders.
- The tree is one person's anatomy. Real patients vary. It shows no clear medial branch for LB7+8.

## Sources

- Branching percentages: Adamczyk et al. 2013, https://doi.org/10.12659/PJR.883765 (CT virtual bronchoscopy, 100 adults, Table 4)
- Borders between segments S1+2 and S4, and S6 and S7: https://doi.org/10.21037/tlcr.2019.12.21 (3D reconstruction, 500 patients)

## For developers

- Tests: `app/tests/run_all.sh`
- Rebuild the 3D model: see the top of `app/tools/build_model.py`.

3D model: BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International. 3D display: three.js (MIT).
