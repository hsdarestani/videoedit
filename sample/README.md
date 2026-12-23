# Sample project and technical exports

Use `python scripts/fetch_assets.py` to acquire the pinned licensed sources, then `python scripts/validate_samples.py` to create the sample SQLite working project and three 720p asset packages under `sample/exports/`.

The source is FitnessScape's [Squat exercise demonstration video](https://commons.wikimedia.org/wiki/File:Squat_-_exercise_demonstration_video.webm), licensed CC BY 3.0. The output edits apply trimming, transcoding, grading and actual source-frame extraction; the guided variant adds a tracked knee angle and the educational variant demonstrates German text timing without providing invented fitness guidance. The source contains an original embedded SQUAT title.

See `source/LICENSE-and-attribution.md` for credit, license and checksums. The portrait RickyBennison CC BY-SA test clip is used in engine tests, not in the distributed three technical demo variants. None of this is client content or Ayman-approved material. Outputs remain pending manual review; the source itself has cropped body regions.
