#!/bin/bash
# Træn en SDXL-LoRA (kun UNet, rang 32, bf16) på de tegnede celler. Gemmer hver 2. epoke i /ud, så vi kan
# sammenligne, hvor meget træning der er godt. 80 celler x 4 gentagelser / 2 pr. skridt x 10 epoker = 1.600 skridt.
set -euo pipefail
python /lora/forbered.py
accelerate launch --num_cpu_threads_per_process 4 --mixed_precision bf16 sdxl_train_network.py \
  --pretrained_model_name_or_path stabilityai/stable-diffusion-xl-base-1.0 \
  --vae madebyollin/sdxl-vae-fp16-fix \
  --dataset_config /lora/datasaet.toml \
  --output_dir /ud --output_name "${NAVN:-kortstil}" --save_model_as safetensors \
  --network_module networks.lora --network_dim "${RANG:-32}" --network_alpha "${ALPHA:-16}" --network_train_unet_only \
  --learning_rate "${LR:-1e-4}" --lr_scheduler cosine --lr_warmup_steps 50 --optimizer_type AdamW8bit \
  --max_train_epochs "${EPOKER:-10}" --save_every_n_epochs 2 \
  --mixed_precision bf16 --save_precision fp16 --full_bf16 \
  --gradient_checkpointing --sdpa --cache_latents --cache_text_encoder_outputs \
  --max_data_loader_n_workers 2 --persistent_data_loader_workers \
  --noise_offset 0.0357 --min_snr_gamma 5 --seed 7 \
  --logging_dir /ud/log
