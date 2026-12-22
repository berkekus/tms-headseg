---
type: Decision
title: 'D-006: E4 Regions Move to DKT31 with Mindboggle Fine-Tuning'
description: The team accepted moving E4's cortical region map from DK40 (34 regions) to DKT31 (31 regions) and fine-tuning on Mindboggle-101's manually edited labels; thresholds, single source and model freeze remain open.
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-14T12:00:00+03:00'
decision_id: D-006
decision_state: accepted
sources:
- id: exp011
  resource: ../experiments/region-volume-labels.md
  title: EXP-011, Mindboggle pilot (E4 and charm against manual DKT31 labels)
- id: datasets
  resource: ../references/datasets.md
  title: D21 Mindboggle-101 release 3 (CC BY 4.0)
- id: note
  resource: https://claude.ai/artifact/5pFTrDV2vZi5cBZPJ6tuqY
  title: Team note "E4 bölge haritası: DK mı DKT mi? (takım kararı)", 2026-12-07
---

# D-006: E4 Regions Move to DKT31 with Mindboggle Fine-Tuning

Decision state: **accepted** on 2026-12-14. Evidence: K1 reported in chat that the team answered "yes" to the DKT switch proposed in the team note. No written team record is linked here.

Numbering: drafted as D-005 on `feat/k1-region-labels`; renumbered D-006 on 2026-12-16 when main had already used D-005 for the Workbench UI skills. The docstrings of `tools/e5_training/trainers_e5.py` and `e5_data.py` still say D-005: the Colab E5 run records the hashes of these embedded files, so they stay byte-identical until that experiment ends.

## Question

Which cortical map should E4 predict, so that it can learn from manually drawn labels instead of only from charm?

## Constraints

- On the Mindboggle pilot (OASIS-TRT-20, 20 subjects), E4 scored region Dice 0.693 and charm 0.695 on the same three subjects. E4 matches its teacher, so more training on charm labels is unlikely to help ([EXP-011](../experiments/region-volume-labels.md)).
- The only suitable manual, openly licensed labels (Mindboggle-101, CC BY 4.0) use DKT31. DKT31 has no banks of the superior temporal sulcus, frontal pole or temporal pole.
- TMS targets (precentral gyrus, middle frontal regions near DLPFC) exist under the same names in both maps.
- The project's own test hold-out stays closed until a model is frozen.

## Options

1. **DKT31** (chosen): drop the three regions and fine-tune on Mindboggle's manual labels.
2. **Stay with DK40**: fine-tuning would first need charm on all 81 Mindboggle training/tuning subjects (about 80 hours) to place the three missing regions.

## Decision

E4's region map becomes DKT31: 31 regions per hemisphere, without hemisphere in the labels as before. The new model is fine-tuned from E4's weights. Mindboggle splits:

| Role | Cohorts |
| --- | --- |
| Training | MMRR-21, NKI-RS-22, Extra-18 |
| Tuning | NKI-TRT-20 (NKI-RS-22 subjects 1427581 and 3808535 also appear here; they stay out of training) |
| Test | OASIS-TRT-20, not used for any choice |

## Consequences

- E4's region list goes from 34 to 31. `demo.py` and Workbench (Mert's and İlayda's code) need a small change before the new model is used there.
- charm still produces DK40, so the existing E4 (DK40) stays until the new model passes its thresholds.
- The improvement is unknown until the OASIS-TRT-20 test. It says nothing about stroke patients; that needs hospital data and ethics approval.

## Still open (not part of this decision)

- **Switch thresholds.** Following Ahmet's rule, they must be written before training. K1's proposal (`tools/e5_training/e5_thresholds.json`) was accepted by the team on 2026-12-18, before the 100-epoch runs.
- **Single source in Workbench** (regions only from E4, one map). Proposed in the team note's addendum; undecided.
- **Training variant**: manual labels only, or manual plus charm labels converted to DKT31. Proposed to compare both.
- **Model freeze** before the project test hold-out opens.

[Decision register](index.md) · [Current state](../current.md)
