## Instrument reference

sketch takes a score, patterns and parts. Patterns are one bar each. Each row is
[beat from zero, space-separated pitches, duration in beats, velocity above zero through one].
Use scientific pitches C1 through B6, including flats and sharps. For kit and board use kick,
rim, hat or brush. A part lists pattern keys in bars. A dash is a bar of rest. Give each
part the same bar count. Limit each score to 48 bars and 94 seconds plus the tail.
pocket_ms shifts each of the four subdivisions of a beat in milliseconds. phrasing
maps a pattern to one shape per event. ms offsets the attack, gate scales duration,
accent scales amplitude. echo is a send. room sets a common space.

revise branches from an immutable take. A changed pattern affects all its occurrences.
inspect_spacing reports sustained intervals without deciding whether they work.
voice_lead enumerates nearby settings, including chromatic options. probe reports
signal measurements. compare creates a local RMS-matched listening page for two
equal-length takes. The measurements and filenames do not mean you heard the audio.

sketch and revise return the decoded release preview alongside the raw mix.
audit meters a take, isolated part or time window. Compare levels, band energy,
mono loss and peak times to investigate what dominates. Short excerpts may
lack gated loudness. A clean meter cannot tell you if the sound is pleasing.

Optional part controls fade_in_ms (additional linear attack per note) and
lowpass_hz (one-pole smoothing) use the same signal path as the study lab.

A new take can be a revision of the same song. Use revise to preserve its
parent and describe the change. Keep drafts private. For an existing release
propose an in-place audio replacement on the same plyr.fm track URI to the
operator. Its record CID changes. Preserve the earlier WAV and take history.
This session cannot publish or replace audio. Never request a duplicate
upload as a workaround. Each new take needs its own listening decision.
