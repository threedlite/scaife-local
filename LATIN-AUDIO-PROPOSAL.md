# Proposal: Latin dactylic hexameter audio from the hesiod pipeline

Date: 2026-11-19. Written for the `hesiod` project (https://github.com/threedlite/hesiod),
placed here beside `AUDIO-PROPOSAL.md` because this repository is where the packages
will be served; move it into the hesiod repository when that checkout is at hand.

Sections 1–2 are facts checked on 2026-11-19 against the hesiod repository on GitHub
(branch `main`, last push 2026-10-03), hypotactic.com, the hesiod and scaife-local
documents, and the files on this machine. Section 3 onward is the design; each
choice says which fact it rests on. Nothing in this document has been built.

## 0. Summary

- **Scope.** Latin dactylic hexameter only (the user's decision): Vergil, Ovid's
  *Metamorphoses*, Lucretius, Lucan, Statius, Silius, Valerius Flaccus, the hexameter
  satirists and didactic poets. Elegy, lyric and drama are out. About 94,000
  hexameter lines are scanned on hypotactic.com; about 80,000 of them have a Perseus
  text in this repository's `canonical-latinLit` clone.
- **The one Latin recording that may be used.** David Chamberlain's reading of
  *Metamorphoses* 10, 739 lines, one AAC clip per line at
  `https://hypotactic.com/homer/audio/met10/line_<n>.mp4`, about 75 minutes, licensed
  CC BY 4.0 on the page. No other openly licensed Latin verse recording in restored
  pronunciation was found (section 1.5). So the Latin voice must come from the Greek
  model: 23 hours of the same reader's Greek, adapted with 1.2 hours of his Latin.
- **The scansion comes for free.** hypotactic's Latin data (JSON, June 2025, CC BY-SA
  4.0) gives every syllable of every hexameter line as text with macrons plus
  long/short/elided and features (caesura, hiatus, synizesis, diastole, systole).
  That is exactly what the Greek pipeline derives with its scanner and lexicon, so
  the Latin text pipeline is a phonemizer over given quantities, not a scanner.
- **Design.** A `latin2ipa` module (Allen, *Vox Latina*; stress by the penultimate
  law from the given weights; feet from the quantities), hypotactic lines mapped to
  Perseus `<l n>` by book and text similarity as `parse_hypotactic.py` already does
  for the Iliad, Met 10 aligned with Montreal Forced Aligner, and the acoustic model
  adapted in three measured steps, cheapest first: phone mapping with no training,
  fine-tuning `fs2_full` on Met 10 with a joint phone vocabulary, joint retraining.
  Each step is scored against held-out Met 10 lines, which is a real reference the
  Greek corpora never had. The same WORLD conversion gives the same female voice;
  packages use the same `<Author>/<Work>/book_N/line_n.mp4` layout and
  `package.yaml`, keyed to `urn:cts:latinLit:…` version URNs. The viewer needs no
  code: `sv_pdl/localaudio/urns.py` already maps the `latinLit` namespace.
- **Cost, worst reasonable case.** Text tables and mapping: hours of machine time.
  Alignment and three adaptation runs: under a day on the M4, with the one retraining
  option at 7.5 h as measured for Greek. Bulk synthesis: 80,000 lines, about 135 hours
  of audio, about 11 hours at the measured 12.9 × real time, twice that worst case;
  storage 6.5 GB at 96 kb/s, 2.2 GB at 32 kb/s.

## 1. Verified facts

### 1.1 The hesiod pipeline as it stands

Source: the repository's `README.md`, `scripts/corpora.py`, `scripts/parse_hypotactic.py`,
`greek2ipa/from_spans.py`, `greek2ipa/rules.py`, `train/fs2.py`, `train/phone_vocab.json`,
`scripts/run_corpora.sh`, `scripts/convert_voice.py`, `PERSEUS_AUDIO.md`, `LICENSE`.

- **Training data.** Chamberlain's Iliad, 15,632 usable lines, about 23 hours,
  downloaded from `https://hypotactic.com/homer/audio/{book}/line_{n}.mp4`,
  transcribed from his reading pages (`parse_hypotactic.py` reads the syllable spans of
  `iliad{N}.html`: classes `syll long|short foot<k> word<k> hemi<k> [footend] [wordend]`,
  line divs `id="line<idx>"`), mapped to Perseus `tlg0012.tlg001.perseus-grc2` by text
  similarity because hypotactic numbers lines sequentially and Perseus keeps the
  vulgate numbering (`data/iliad/line_map.csv`).
- **Phonemization.** `greek2ipa/rules.py`: Allen's *Vox Graeca* tables; `from_spans.py`
  takes a line as syllable dicts `{s, q, foot, word, hemi, footend, wordend}` and gives
  words → syllables → phones with per-syllable quantity, accent (from diacritics: acute,
  grave, circumflex, none) and foot. Phone inventory: 40 phones
  (`train/phone_vocab.json`), vowels with length as separate symbols (`a`, `aː`, `e`,
  `eː`, `ɛː`, `i`, `iː`, `o`, `oː`-less: `uː`, `ɔː`, `y`, `yː`), diphthongs, and consonants
  including aspirates and `r̥`, `ŋ`, `h`.
- **Alignment.** Montreal Forced Aligner trained from scratch on the corpus
  (`align/run_align.sh`, `align/dictionary.txt`, `align/phones.txt`).
- **Acoustic model.** `train/fs2.py`: FastSpeech2-style, `d=256`, 4 encoder and 4
  decoder FFT blocks, duration, pitch and energy predictors; input embeddings: phone
  (vocab + 3 specials), quantity (3 values), accent (4 values), foot (7 values: 0 is the
  pause/fallback value the model only ever saw on pauses, `PERSEUS_AUDIO.md` §1).
  Targets: 100-bin log-mel at 24 kHz for the pretrained Vocos vocoder
  (`charactr/vocos-mel-24khz`). Trained on the Apple GPU; a full retraining is 7.5 h
  (`PERSEUS_AUDIO.md` §5). Checkpoint `train/runs/fs2_full/best.pt`, 174 MB float32.
- **Voice.** WORLD conversion to a female voice, `convert_voice.py`, release setting
  `--semitones 7 --alpha1 1.14 --alpha2 1.14 --tilt 0 --h1 0 --breath 0`; timing
  unchanged. The unconverted synthesis is not distributed (`LICENSE` item 6).
- **Quality control.** A phone recognizer (`train/phone_ctc.py`) trained on the same
  corpus; phone error rate per line, retries at four duration scales, a flagged list
  (2.0 % of lines at the present threshold). Results: Iliad unseen 2.4 %, Hesiod 3.1 %,
  Hymns 2.9 %, Odyssey 2.7 %, real Chamberlain 3.2 %, Doric bucolic about 5 %.
- **Synthesis and packaging.** `scripts/synth_hesiod.py --corpus <name> --ckpt … --package`
  then `scripts/run_corpora.sh <name>` (synthesis, QC, conversion, package, 600-line
  check). Corpora are declared in `scripts/corpora.py`: Perseus TEI directory, author
  and work display strings, `books` flag, line-id scheme. Packages:
  `<Author>/<Work>/book_N/line_n.mp4`, AAC-LC mono 44.1 kHz 96 kb/s, `_lettered`
  variants where TEI `@n` carries letters. Throughput measured for Phase 10: 60,479
  lines, 88 h of audio, 6 h 49 min wall clock, all stages (12.9 × real time).
- **Licence.** Everything CC BY-SA 4.0; the attribution notice names Chamberlain's
  Iliad audio and scansion (CC BY 4.0), Perseus canonical-greekLit (CC BY-SA 4.0),
  the Perseus treebank (CC BY-SA 3.0), Allen for the pronunciation.

### 1.2 hypotactic.com: Latin scansion and the one Latin recording

- **Scope of the site.** "Currently pretty much all of non-fragmentary Early, Classical
  and Silver Latin verse is here" (`/latin/about.html`); "well over 250,000 lines of
  verse"; the scansion was produced with the author's code and corrected, not all
  hand-scanned. Convention: brevis in longo is tagged long.
- **The data zip.** `https://hypotactic.com/hypotactic_data_6_17_2025.zip`, 29.1 MB,
  dated 2025-06-17, 27 JSON files, one per author (`vergil.json`, `ovid.json`,
  `lucretius.json`, `statius.json`, `silius.json`, `lucan.json`, `flaccus.json`,
  `horace.json`, `juvenal.json`, `persius.json`, `manilius.json`, `catullus.json`,
  `cicero.json`, `germanicus.json`, `grattius.json`, `calpurnius.json`, `columella.json`,
  `petronius.json`, `ennius.json`, `unknown.json`, and the elegiac, lyric and dramatic
  authors). Each file: `{"licence": "https://creativecommons.org/licenses/by-sa/4.0/",
  "scansion credit": "David Chamberlain; June 2025; hypotactic.com; …", "<Author>":
  {"<Work>": {"<Work> <book>": [poem, …]}}}`; a poem is `{"poem metre", "poem title",
  "poem number", "poem content": [line, …]}`; a line is `{"line number": "1", "metre":
  "hexameter", "segments": [{"speaker": "", "words": [{"text": "Arma", "syllables":
  [{"text": "Ar", "length": "long", "resolution": "", "features": ""}, …]}]}]}`.
  Measured over the zip: 2,722 poems; metres `elegy` 1,697, `hendecasyllables` 329,
  **`hexameter` 277 poems, 93,964 lines**; syllable lengths `long` 858,883, `short`
  535,279, `elided` 33,736, `unk` 11; features `caesura` 817 (sparse: not marked on
  most lines), `hiatus` 146, `diastole` 141, `synizesis` 83, `hardening` 78,
  `hypermetric` 22, `semihiatus` 19, `systole` 15, a few combinations. Text carries
  macrons and uses consonantal `j` (`Trōjae`). Line numbers are strings and follow
  the poem's own numbering (Aeneid 1: 1–756).
  Hexameter lines by work (the largest): Ovid *Metamorphoses* 11,978; Vergil *Aeneid*
  9,896, *Georgics* 2,187, *Eclogues* 830; Statius *Thebaid* 9,750, *Silvae* 3,328
  (its hexameter poems), *Achilleid* 1,126; Silius *Punica* 12,215 (17 books); Lucan
  *Bellum Civile* 8,060 (10 books); Lucretius 7,405 (6 books); Valerius Flaccus 5,595
  (8 books); Manilius 4,280 (5 books); Horace *Sermones* 2,121, *Epistulae* 1,491,
  *Ars Poetica* 476; Juvenal 3,869 (16 satires); Persius 650; Appendix Vergiliana
  1,958; Ilias Latina 1,070; Cicero *Aratea* 769; Germanicus *Aratea* 725; Calpurnius
  759; Grattius 541; Columella 10 436; Catullus hexameter poems 475; Petronius 488;
  Ennius *Annales* fragments 167; Martial's few hexameter epigrams 46.
  **Licence of the data: CC BY-SA 4.0** (the `licence` field of every file). The HTML
  pages say CC BY 4.0 for "the tagging of individual syllables" (about page); the JSON
  is the later and stricter statement, so the package licence stays CC BY-SA 4.0, as
  for the Greek packages.
- **The HTML interface.** `https://hypotactic.com/latin/index.html?Use_Id=<id>` loads
  `<id>.html`; `metre.js` marks feet and caesurae dynamically from the long/short/elided
  classes. There is no audio in the Latin interface (no audio code in `metre.js`).
- **Metamorphoses 10 with audio.** `https://hypotactic.com/homer/met10.html`
  (173 KB): 84 `<div class="line">` blocks (lines 1–85 of the book, the page is a sample
  of the reading interface), each word a `<span class="word <pos> <morph>"
  data-lemma="…" data-trans="…">`, each syllable a `<span class="syll long|short|elided
  dactyl|spondee [footstart] [footend] [caesura]">`, macrons as `<span class="ē">ē</span>`.
  No line ids: the player (`js/playMet.js`) takes `#booknum` = `met10` and the line's
  index on the page: `file = "./audio/" + book + "/line_" + line + ".mp4"`. Footer:
  "Audio and text annotations licensed as CC-BY, © 2016 David Chamberlain", link to
  CC BY 4.0. **The audio folder holds the whole book**: `line_1.mp4` to `line_739.mp4`
  answer HTTP 200, `line_740.mp4` 404. `line_1.mp4`: AAC, 48 kHz, mono, 6.144 s,
  87 kb/s, 67,057 bytes, dated 2017-03-27 (the Iliad clips are 44.1 kHz; the Latin
  clips are a later recording at a different rate). At 6 s a line the book is about
  75 minutes. hypotactic's `ovid.json` has `Metamorphoses 10` as one poem of 739
  lines numbered 1–739, and Perseus `phi0959.phi006.perseus-lat2` book 10 has 739
  `<l>` numbered 1–739 with the same first line (`Inde per inmensum croceo velatus
  amictu`), so for this book the three keys coincide line for line.
- **Chamberlain's own description** (`/my-reading-of-homer-work-in-progress/`): the
  Iliad reading gives each line eight beats; "reconstructed pronunciation", a "very
  conservative pitch accent"; Met 10 is linked as "with audio, and annotated with
  morphology, translations, etc."; he is "posting metrically tagged versions of as
  much hexameter verse (Latin and Greek) as I can handle". He does not describe the
  Latin pronunciation he used. **What he does in Latin (final -m, v, c, ae, vowel
  length, stress against ictus) has to be heard and measured from the 739 clips
  before the phonemizer is fixed** (section 3.1), exactly as the Greek phonemization
  followed his practice rather than a textbook alone.

### 1.3 Perseus Latin texts in this repository

`data-sources/canonical-latinLit` is the viewer's mount (46 textgroups). Editions
present for the hexameter works, with `<l>` counts measured here (a quick survey;
the catalogue step in section 3.5 counts by hypotactic metre, not by textgroup):

| Work | File | `<l>` | Top-level divs |
|---|---|---|---|
| Vergil, *Aeneid* | `phi0690.phi003.perseus-lat2` | 9,897 | 13 (12 books + 1) |
| Vergil, *Georgics* | `phi0690.phi002.perseus-lat2` | 2,188 | 4 |
| Vergil, *Eclogues* | `phi0690.phi001.perseus-lat2` | 830 | 10 |
| Ovid, *Metamorphoses* | `phi0959.phi006.perseus-lat2` | 12,002 | 15 |
| Lucretius | `phi0550.phi001.perseus-lat1` | 7,432 | 6 |
| Statius, *Thebaid* | `phi1020.phi001.perseus-lat2` | 9,742 | 12 |
| Statius, *Achilleid* | `phi1020.phi003.perseus-lat2` | 1,127 | 2 |
| Statius, *Silvae* (mixed metres) | `phi1020.phi002.perseus-lat2` | 3,901 | 43 |
| Silius Italicus | `phi1345.phi001.perseus-lat2` | 12,220 | 17 |
| Valerius Flaccus | `phi1035.phi001.perseus-lat2` | 5,598 | 8 |
| Juvenal | `phi1276.phi001.perseus-lat2` | 3,878 | 21 |
| Persius | `phi0969.phi001.perseus-lat2` | 664 | 0 |
| Catullus (64, 62 hexameter) | `phi0472.phi001.perseus-lat2` | 2,318 (all poems) | 119 |
| Lucan | `phi0917.phi001` (present; not in the quick count) | | |
| Horace, *Sermones*, *Epistulae*, *Ars* | `phi0893.phi004–006` (present; not in the quick count) | | |
| Germanicus, Grattius | `phi0845.phi002`, `phi1212` (present) | | |
| Manilius | not in the clone | | |

Lines in the editions above that are hexameter: about 80,000. Perseus spells `i`/`u`
(no `j`, `v` in some editions, `v` in others) and has no macrons; hypotactic has
macrons and `j`. Matching is therefore on normalised letters (as `parse_hypotactic.py`
does with `norm()`), and quantities come from hypotactic's syllables, never from the
Perseus spelling.

### 1.4 The viewer side (this repository)

`AUDIO-PROPOSAL.md` and `AUDIO-RELEASE.md` describe what exists: Django app
`sv_pdl/localaudio`, `package.yaml` manifests in `audio-manifests/`, host staging under
`data-sources/audio/<package>/`, `ingest_audio` with a TEI coverage check, JSON and
file endpoints, the play icon in the line gutter, the "Audio" sidebar widget with the
CC BY-SA attribution, and 15 Greek packages (4.35 GB) as release assets `audio-v1` on
`threedlite/scaife-local`. `sv_pdl/localaudio/urns.py` maps three namespaces to clone
directories, `latinLit` among them (`PerseusDL-canonical-latinLit-local`), so a Latin
package needs only a manifest whose `works:` values are `urn:cts:latinLit:…` version
URNs. The reference rule (Appendix A.1 there) holds for Latin: multi-book works are
cited `book.line` (`cited_by_book: true`), single-poem works `line`.

### 1.5 Other Latin audio, and why none of it is usable

The project's rule (`PERSEUS_AUDIO.md` §4.5): audio may be used only if clearly
licensed CC BY-SA or CC BY, and every source is listed with its licence. Checked
2026-11-19:

- Johan Winge, alatius.com: *Metamorphoses* 1 complete and prose texts, "Copyright
  2007, 2008, 2017 by Johan Winge", no licence stated. Not usable without his
  permission; a request would be the one way to a second hour (section 6).
- Dickinson College Commentaries: *Aeneid* 4.1–30 read by Meghan Reedy, CC BY-SA. Thirty
  lines; another voice; a possible test item, not training data.
- "Veras Audire et Reddere Voces" (ACL SRW 2025, Zenodo, CC BY 4.0): 100 Aeneid lines
  of AI-generated speech from a general-purpose model with orthographic substitutions.
  Not a human reference and not in restored pronunciation; useless here.
- Commercial audiobooks, LibriVox Latin (mostly ecclesiastical or unstated
  pronunciation): out by licence or by pronunciation.

So the Latin reference is Chamberlain's Met 10 alone: 739 lines, about 75 minutes, in
the reader whose 23 Greek hours trained the model.

## 2. The problem in one paragraph

The Greek model learnt one reader's voice, his realisation of a quantitative metre
(long : short duration ratio, eight beats a line) and his pitch accent from 23 hours.
Latin hexameter is the same metre read by the same man, with a different phone
inventory (no aspirates or `y`; `w`, `f`, `kʷ`, nasalised final vowels), a stress accent
instead of a pitch accent, and 1.2 hours of evidence. The design question is how much
of the Greek model carries over, and the answer is to be measured, not assumed: the 739
clips are a real reference, so every option below is scored by phone error rate,
duration ratio and pitch behaviour against held-out Chamberlain lines, which the Greek
corpora could never do except on the Iliad itself.

## 3. Design

### 3.1 Text pipeline: `latin2ipa` over hypotactic's syllables

A module beside `greek2ipa`, same contract: a line as syllables with quantities in,
words → syllables → phones with quantity, accent and foot out, flags for anything
decided by default.

- **Input.** hypotactic JSON lines: `text` with macrons, `length` (`long`, `short`,
  `elided`, `unk`), `features`. Letters only after normalisation (`j` → `i` consonantal,
  `v`/`u` by position); macrons are kept as the vowel-length signal, since the data
  marks vowel length on the letter and syllable weight on the syllable separately.
- **Phones (Allen, *Vox Latina*).** Vowels `a aː e eː i iː o oː u uː` (and `y yː` for
  Greek loans); diphthongs `ae` → `ai`, `oe` → `oi`, `au`, `eu`, `ei`, `ui`; consonants
  `p b t d k g kʷ gʷ f s h m n l r j w`, `ŋ` before velars and in `gn`, geminates as
  doubled phones; final `m` before a vowel as nasalisation of the preceding vowel
  (elided or not), elided final vowels dropped from the phone string but kept as a
  flag; `s` final, `h`, `x` = `ks`, `z` = `dz` or `zz` in Greek names. **Every rule is
  checked against the 739 clips before it is fixed:** the alignment of 3.2 and the phone
  recognizer of 3.4 show where his practice differs from the textbook (whether he
  nasalises final -m, drops `h`, says `w` or `v`, realises `ae` as a diphthong), and
  the module follows him, as `greek2ipa` follows his Iliad.
- **Quantity.** From hypotactic: long, short, elided; `unk` (11 syllables in the whole
  corpus) flagged and read short. No scanner is needed for scanned lines. For Perseus
  lines with no hypotactic match (section 3.5) a Latin hexameter scanner over
  macronised text is the fallback; the Greek `prosody/scanner.py` logic applies with a
  Latin lexicon, and the first version simply skips and flags such lines.
- **Accent.** Latin stress by the penultimate law from the given syllable weights
  (antepenult if the penult is light, else the penult; monosyllables by class; enclitics
  `-que`, `-ve`, `-ne` shift stress to the preceding syllable). Encoded in the existing
  accent embedding as `A` on the stressed syllable and `0` elsewhere; `C` and `G` unused.
  Whether this gives a plausible Latin stress through a model that learnt a pitch accent
  is one of the things 3.4 measures.
- **Foot.** The quantities decide the six feet deterministically for a hexameter line
  (dactyl or spondee per foot, the fifth normally a dactyl, elisions removed); hemi from
  the caesura when hypotactic marks it (817 lines) or from the usual position (penthemimeral
  after the first long of the third foot, else hephthemimeral) otherwise. Foot numbers
  1–6 as for Greek; never 0.
- **Output tables.** `data/<corpus>/lines.csv` (`work, phi, book, n, text, text_clean,
  source`) and `phones.csv` in the shapes `synth_hesiod.py` reads, so the synthesis
  and packaging scripts run unchanged with `--corpus vergil` and so on; `corpora.py`
  gains Latin entries with `src` under `canonical-latinLit`, author and work strings
  as the app and the viewer show them, `books` per work.
- **Tests.** Invented lines in the shape of the JSON (a line with an elision, a
  nasalised final, an enclitic, a Greek name, an `unk` syllable), the stress law on
  three-syllable and enclitic cases, the foot derivation for a line with elisions, the
  normalisation that matches hypotactic `Trōjae` to Perseus `Troiae`.

### 3.2 Met 10: download, map, align

- **Download** the 739 clips once (CC BY 4.0, attribution recorded) into the hesiod
  data directory with the Iliad clips; decode and trim with `decode_trim.py` (the
  Iliad path), resample to the 24 kHz the model uses.
- **Transcripts** from `ovid.json`, Metamorphoses 10 (739 lines, numbered 1–739, the
  same count and first line as the audio folder and as Perseus), phonemized by 3.1.
  The audio index equals the hypotactic line number for this book; the mapping code
  still runs (as for the Iliad) and records similarity, so a drift would be seen, not
  assumed away.
- **Alignment.** Montreal Forced Aligner with a Latin dictionary generated by 3.1.
  1.2 hours is thin for training an aligner from scratch; the first attempt adapts
  the project's Greek MFA model (`mfa adapt`) with the shared phones mapped and the
  Latin-only phones added, and the fallback is a from-scratch Latin model with more
  iterations. Acceptance as for the Iliad: `alignment_qc.py` scores, transcripts
  checked by alignment, lines that fail excluded by the existing exclusion mechanism.
  This step also produces the first measurements of his Latin phonetics (durations of
  final -m syllables, presence of `h`), which feed back into 3.1.
- **Split.** 10 % of lines (74) held out and never used for adaptation or recognizer
  training; chosen by seed over the whole book so that every part of it is represented.

### 3.3 A Latin phone recognizer for QC

The Greek `phone_ctc` recognizer cannot score Latin. Train a joint recognizer on the
Iliad plus the Met 10 training split with the joint phone vocabulary (section 3.4), or
a Latin-only one on the 665 training lines with the Greek weights as initialisation.
Its PER on the 74 held-out real clips is the floor every synthesis is compared with,
as the real Iliad's 3.2 % is for Greek. If the held-out PER of real audio is poor
(above about 8 %), the recognizer is too weak to gate synthesis and the project
needs the listening gate of 3.4 more than planned.

### 3.4 The acoustic model: three options, measured in order

All three are scored on the 74 held-out lines: recognizer PER, long : short duration
ratio and its match to his, F0 movement on stressed against unstressed syllables, and
mel-cepstral distortion against his clip (the one metric the Greek work never had). A
listening gate by the user on 20 lines side by side with the originals decides
between options that the metrics do not separate.

1. **Phone mapping, no training.** Latin phones mapped onto the nearest Greek phones
   (`w` → `u`-glide, `f` → `pʰ`, `kʷ` → `k`+`u`, nasal vowels → vowel + `n`, `j` → `i`),
   stress as accent `A`, feet 1–6. Zero cost; the baseline, and the measurement of how
   much the shared voice and metre already give. `PERSEUS_AUDIO.md` §1 found the Greek
   model robust outside its training distribution once foot 0 is avoided, which makes
   this baseline worth having.
2. **Fine-tune `fs2_full` on Met 10 with a joint vocabulary.** Add the Latin-only phones
   to `phone_vocab.json` (new embedding rows initialised from the mapped Greek phone),
   keep quantity, accent and foot embeddings, fine-tune for a few epochs at a low
   learning rate on the 665 lines, with early stopping on the held-out set; freeze the
   decoder or the Vocos side as a variant. Cost: minutes to an hour per run on the M4.
   Risk: forgetting of the Greek, which does not matter since the Greek packages are
   already made and the checkpoint is kept separately (`train/runs/fs2_latin/`).
3. **Joint retraining** on the Iliad plus Met 10 with a language embedding (two values)
   added to the inputs, 7.5 h as measured for a full run. Only if 2 is clearly short of
   1's voice quality or of the held-out reference; it is the option that lets Latin stress
   and Greek pitch accent live in one model without the accent embedding meaning two
   things.

The option chosen is recorded with its figures, and the shipped packages name the
checkpoint in the package label as the Greek ones name `chamberlain_tts`.

### 3.5 Corpus, mapping and packaging

- **Catalogue by metre.** From the hypotactic JSON: every poem with `metre ==
  "hexameter"` whose author and work have a Perseus edition in the clone. Works whose
  books mix metres (Statius *Silvae*, Catullus, Horace) take only their hexameter
  poems; elegy, lyric and drama are left out by the label, not by a list of names.
- **Line mapping** hypotactic → Perseus, per work and book: match by normalised text
  with the similarity rule of `parse_hypotactic.py` (`line_map.csv` with `sim`), since
  numbering drifts where editions differ (lines omitted, transposed or lettered). Unmatched
  Perseus lines (hypotactic lacks them) and unmatched hypotactic lines (Perseus lacks
  them) are listed per work; the former are the fallback-scanner cases of 3.1, the latter
  are not synthesised (nothing to attach them to in the viewer). The coverage figure per
  work (lines with a clip ÷ TEI `<l>`) goes in the manifest comments and in this file's
  table when measured, as `AUDIO-PROPOSAL.md` Appendix A does for Greek.
- **Packages.** One per corpus as for Greek (`vergil_chamberlain_tts_female_lettered.zip`
  and so on), `<Author>/<Work>/book_N/line_n.mp4`, lettered variants where TEI `@n` has
  letters, AAC-LC mono 96 kb/s or, if the delivery decision in `PERSEUS_AUDIO.md` §5 goes
  that way, 32 kb/s. Package names say `latin` nowhere: the author names do.
- **Manifests** in `audio-manifests/` of this repository, the same keys:
  `works: {"Vergil/Aeneid": urn:cts:latinLit:phi0690.phi003.perseus-lat2}`,
  `cited_by_book: true`, the attribution block (section 4). `ingest_audio` runs its TEI
  coverage check against the Latin file through `tei_path_for_version`, which already
  knows the `latinLit` directory.
- **Release.** Assets on a new tag of this repository (`audio-v2`), by the procedure in
  `AUDIO-RELEASE.md`; the release notes record the hesiod commit and the model option
  chosen in 3.4.

### 3.6 Scale, worst reasonable case

| | Figure | Basis |
|---|---|---|
| Lines with a Perseus text and a hypotactic scansion | ~80,000 (Manilius absent from the clone; Silvae and Catullus partial) | sections 1.2–1.3 |
| Audio | ~135 h | 6.1 s a line (Met 10 line 1; the Greek mean is 5.2 s) |
| Compute, bulk run | ~11 h on the M4; **22 h worst case** | 12.9 × real time measured on the Greek Phase 10, halved for safety |
| Storage | 6.5 GB at 96 kb/s; 2.2 GB at 32 kb/s | 46 MB per hour as measured for Greek |
| Text tables and mapping | hours | 27 JSON files, 94k lines; a text-similarity pass per work |
| Alignment and adaptation | under a day; the retraining option 7.5 h | `PERSEUS_AUDIO.md` §5 |
| QC flags at the Greek rate | ~1,600 lines (2 %); more if the Latin PER floor is higher | section 3.3 |

Compute is not the constraint; the 1.2 hours of reference and the QC are.

## 4. Licences and attribution

The Latin packages inherit the Greek packages' licence, CC BY-SA 4.0, because the
scansion data is CC BY-SA 4.0 and Perseus canonical-latinLit is CC BY-SA 4.0;
Chamberlain's Met 10 audio (CC BY 4.0) is compatible with a BY-SA release, as his Iliad
is. The attribution notice gains three items, in the shape of the existing ones:

1. Audio of Ovid, *Metamorphoses* 10: David Chamberlain, hypotactic.com, © 2016,
   licensed CC BY 4.0; recordings `https://hypotactic.com/homer/audio/met10/line_{n}.mp4`;
   reading page `https://hypotactic.com/homer/met10.html`. The Latin voice was adapted
   from his Greek and Latin recordings.
2. Latin scansion: David Chamberlain, hypotactic.com, `hypotactic_data_6_17_2025.zip`
   (June 2025), licensed CC BY-SA 4.0 (the `licence` field of each file).
3. Latin texts: Perseus Digital Library, canonical-latinLit, licensed CC BY-SA 4.0,
   with the edition files named per work in the manifests.

Pronunciation: W. S. Allen, *Vox Latina*, as *Vox Graeca* is cited for Greek; where
Chamberlain's practice differs, his practice is followed and the difference noted in
the module's docstring.

## 5. Order of work, each step with its gate

1. **Text tables** for Met 10 and one large corpus (Vergil): `latin2ipa`, catalogue,
   mapping, `lines.csv`/`phones.csv`, tests. Gate: the Met 10 phone strings agree with the
   alignment of step 2 on every line not excluded; Vergil's mapping covers above 99 % of
   TEI lines with similarity above the Iliad's threshold.
2. **Met 10 download and alignment**; the first phonetic measurements of his Latin;
   `latin2ipa` corrected to them. Gate: alignment QC at the Iliad's acceptance rate.
3. **Recognizer** (3.3). Gate: held-out real-audio PER; if above ~8 %, the listening
   gate carries more weight in step 4.
4. **Adaptation**, options 1 → 2 → 3 (3.4), each measured on the 74 held-out lines;
   the user listens to 20 lines of each. Gate: the chosen option's held-out PER within
   two points of real audio and a listening verdict of "his Latin, in the female voice".
5. **Pilot package**: Vergil *Eclogues* (830 lines, 10 poems, single-level citation) end
   to end through `run_corpora.sh`, manifest, ingest, viewer. Gate: 0 missing, 0 extra in
   the coverage check; clips play in the gutter beside the Latin.
6. **Bulk run** in order of size and readership: Aeneid, Metamorphoses, Georgics,
   Lucretius, Lucan, Statius, Silius, Valerius Flaccus, Horace's hexameters, Juvenal,
   Persius, the didactic and minor poets, Catullus 64 and 62. Each corpus: QC figures
   in `reports/`, package, manifest, release asset.
7. **Documents**: hesiod `README.md` (Latin corpora, the adaptation and its figures),
   `LICENSE` (section 4), `scripts/corpora.py` docstring; this repository's `README.md`
   audio section, `AUDIO-RELEASE.md` (the new tag), `audio-manifests/`. Current state,
   not history.

## 6. Decisions for the user (not taken here)

1. **Voice.** The same female conversion as the Greek packages (one voice across the
   viewer) or a second voice for Latin; `PERSEUS_AUDIO.md` §4.5 shows how a voice is
   placed at the same distance from his.
2. **More reference audio.** Whether to ask Johan Winge (alatius.com, *Metamorphoses* 1
   complete, no licence stated) or David Chamberlain himself for Latin recordings under
   CC BY; a second hour would double the adaptation data and give a second book to hold
   out.
3. **Scope edges.** Horace's hexameter satire and epistles, Juvenal and Persius are
   hexameter but conversational in register; in or out. Statius *Silvae* and Catullus:
   hexameter poems only, by the metre label. Manilius: when the clone has him.
4. **Bitrate and delivery**, together with the Greek decision in `PERSEUS_AUDIO.md` §5.
5. **Where this document lives**: here, or in the hesiod repository.

## 7. Open points not verified

- Chamberlain's Latin pronunciation choices (section 1.2): to be heard and measured.
- Whether MFA adaptation from the Greek model to Latin converges on 1.2 hours.
- Whether the hypotactic text of each work is close enough to the Perseus edition for
  the similarity mapping (editions differ; the Iliad precedent worked, Latin is
  unmeasured until step 1).
- The 48 kHz Met 10 clips against the Iliad's 44.1 kHz: both resample to 24 kHz for
  the model; no issue expected, to be confirmed by the alignment.
- The exact `<l>` counts for Lucan, Horace, Germanicus and Grattius in the clone (the
  quick survey missed them on a language attribute); the catalogue step counts them.

## 8. Sources read for this proposal (2026-11-19)

- hesiod repository: https://github.com/threedlite/hesiod (`README.md`, `LICENSE`,
  `PERSEUS_AUDIO.md`, `scripts/corpora.py`, `scripts/parse_hypotactic.py`,
  `scripts/synth_hesiod.py`, `scripts/run_corpora.sh`, `scripts/convert_voice.py`,
  `greek2ipa/from_spans.py`, `greek2ipa/rules.py`, `train/fs2.py`, `train/phone_vocab.json`).
- hypotactic.com: `/homer/met10.html`, `/homer/js/playMet.js`, `/homer/audio/met10/line_{1,85,86,100,…,739,740}.mp4`
  (HEAD), `/homer/iliad1.html`, `/latin/index.html`, `/latin/metre.js`, `/latin/about.html`,
  `/my-reading-of-homer-work-in-progress/`, `/hypotactic_data_6_17_2025.zip`.
- This repository: `AUDIO-PROPOSAL.md`, `AUDIO-RELEASE.md`, `audio-manifests/*.package.yaml`,
  `scaife/scaife-viewer-2026-08-10-001/sv_pdl/localaudio/urns.py`,
  `data-sources/canonical-latinLit/data/`.
- Other audio checked for licence: https://alatius.com/latin/ (no licence),
  Dickinson College Commentaries *Aeneid* 4.1–30 (CC BY-SA), "Veras Audire et Reddere
  Voces" (ACL SRW 2025; CC BY 4.0; synthetic).
- Latin phonology tooling noted for 3.1: CLTK `cltk.phonology.lat` transcriber
  (Allen reconstruction, macronize/syllabify options), `loquax` (PyPI). Neither is
  required; `latin2ipa` follows `greek2ipa`'s own rule-table design.
