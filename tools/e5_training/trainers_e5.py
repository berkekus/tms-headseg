"""Dataset005 E5: E4 fine-tuned to DKT31 regions; standard nnU-Net sampling/loss, seed 42, ignore label 37.

Fold 0 = manual Mindboggle labels only, fold 1 = manual + charm (D-005). Weights start from E4 through
nnU-Net's -pretrained_weights (all layers except the output heads, whose class count changes)."""

import random
import numpy as np
import torch
from nnunetv2.training.nnUNetTrainer.variants.training_length.nnUNetTrainer_Xepochs import nnUNetTrainer_100epochs


class nnUNetTrainer_E5FineTune(nnUNetTrainer_100epochs):
    def __init__(self, plans, configuration, fold, dataset_json, device=torch.device("cuda")):
        if configuration != "3d_fullres" or str(fold) not in ("0", "1") or dataset_json.get("labels", {}).get("ignore") != 37:
            raise ValueError("E5 requires 3d_fullres, fold 0 or 1 and ignore label 37.")
        random.seed(42)
        np.random.seed(42)
        torch.manual_seed(42)
        super().__init__(plans, configuration, fold, dataset_json, device)
        self.save_every = 1


class nnUNetTrainer_E5Smoke(nnUNetTrainer_E5FineTune):
    def __init__(self, plans, configuration, fold, dataset_json, device=torch.device("cuda")):
        super().__init__(plans, configuration, fold, dataset_json, device)
        self.num_epochs = 5
