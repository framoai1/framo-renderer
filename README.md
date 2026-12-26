Framo AI video renderer (code only, no videos stored here).

GitHub Actions workflow `render.yml` runs `run-once.mjs` for one job: render -> upload mp4 (+ preview PNG) to Framo -> callback.

Since 26 Dec 2026 a job can pick one of the owner's approved FINAL designs with `spec.template`
(templates/<name>/build.py = the design kit's own builder, with the kit's pictures, fonts and sounds):

| template    | design (kit)                                                     | output                 |
|-------------|------------------------------------------------------------------|------------------------|
| nf_reel     | NF Reel Final Design Kit 23 Dec (EAEU) + nfkit18 border          | 1080x1920, 30 s        |
| mf_review   | Mobile Frame Review Final Design Kit 24 Dec                      | 1080x1920, ~70-75 s    |
| mf_compare  | Mobile Frame Comparison 18 Dec Moto Fix design (as built 26 Dec) | 1080x1920, ~80-85 s    |
| brand_image | MV/WL/MB FINAL Design Kit 25 Dec, FL 26 Dec (daily kit)          | 1080x1350, 27 s        |

Request shapes: see WORKER_SPEC.md (kept next to this repo in the Framo backup). Without `spec.template` the old
free-form renderer runs as before. Local test of one template: `python3 templates/<name>/build.py job.json out.mp4`.
