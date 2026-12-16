---
type: Reference
title: Structural MRI localization studies for anatomical review
description: Two proposed examples for template-only workflow exploration.
status: draft
sources:
- id: low
  resource: https://pmc.ncbi.nlm.nih.gov/articles/PMC11863782/
  title: Transcranial Magnetic Stimulation Combined With Multimodality Aphasia Therapy for Chronic Poststroke Aphasia
- id: naeser
  resource: https://pubmed.ncbi.nlm.nih.gov/21864891/
  title: TMS suppression of right pars triangularis, but not pars opercularis, improves naming in aphasia
- id: northstar
  resource: https://pubmed.ncbi.nlm.nih.gov/35337223/
  title: Differential Effects of Speech and Language Therapy and rTMS in Chronic Versus Subacute Post-stroke Aphasia
- id: fitzgerald
  resource: https://pubmed.ncbi.nlm.nih.gov/19145228/
  title: A randomized trial of rTMS targeted with MRI based neuro-navigation in treatment-resistant depression
- id: roi
  resource: https://pmc.ncbi.nlm.nih.gov/articles/PMC4571636/
  title: A Prospective, Longitudinal Study of the Effect of Remission on Cortical Thickness and Hippocampal Volume in Patients with Treatment-Resistant Depression
- id: cardenas
  resource: https://pubmed.ncbi.nlm.nih.gov/34767967/
  title: Anatomical and fMRI-network comparison of multiple DLPFC targeting strategies for repetitive transcranial magnetic stimulation treatment of depression
- id: du
  resource: https://pubmed.ncbi.nlm.nih.gov/36118495/
  title: A landmark-based approach to locate symptom-specific transcranial magnetic stimulation targets of depression
---

# Structural MRI localization studies

Accessed 2026-12-16. The user requested a first literature-guided demo for a possible language disorder and depression. Neither indication has been selected for clinical development.

## Nonfluent aphasia after stroke

Low et al. (Neurology, 2025, Methods, Participants and Repetitive Transcranial Magnetic Stimulation) identified the right inferior frontal pars triangularis on individual T1 images from the branches of the lateral fissure. The trial involved chronic nonfluent aphasia and concurrent language therapy. The difference in the composite language score was apparent at 15 weeks (Results, Figure 3).[^low] Naeser et al. (2011, abstract) compared naming outcomes across distinct neighboring regions in eight cases.[^naeser] Zumbansen et al. (2022, abstract, Results) found no significant additional effect in the chronic group at 30 days. Outcomes, follow-up and therapy context differ.[^northstar] This example does not generalize to motor speech disorders.

## Depression

Fitzgerald et al. (2009, abstract, methods) examined a left DLPFC BA 9/46 reference on individual structural scans.[^fitzgerald] The 2015 cortical thickness paper (Methods, ROI selection and Figure 1) used rostral middle frontal gyrus as a gyral proxy.[^roi] That choice is an illustrative anatomical approximation. Cardenas et al. (2022, abstract, Methods and Results) compared localization rules on 49 scans.[^cardenas] Du et al. (2022, abstract, Results) reported individual variability even when group-level localization was close.[^du]

## Translation into the prototype

The geometric nearest-to-mean rule is a project exercise. None of these sources validates this rule for clinical decisions. The [Turkish reading worksheet](../../docs/Anatomik_Hedef_Arastirma_Rehberi.md) provides links, manual steps and a proposed repeatability comparison. See [EXP-012](../experiments/workbench-atlas-ui.md) for local observations.
