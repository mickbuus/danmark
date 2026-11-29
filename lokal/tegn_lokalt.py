#!/usr/bin/env python3
"""Prøve: gentegn rå celler med Stable Diffusion XL, låst til fotoets kanter (ControlNet canny).

Fotoet bruges to gange: som udgangsbillede (så farver og flader følger virkeligheden) og som kanttegning, der
tvinger modellen til at holde huse, tage og veje præcis på plads. Hver celle tegnes med et par indstillinger,
så vi kan se, hvor meget frihed modellen skal have. Resultatet lægges i /ud sammen med en sammenligning.
Første kørsel henter ca. 10 GB modeller til /modeller.
"""
import os, time
from pathlib import Path
import numpy as np, cv2, torch
from PIL import Image
from diffusers import StableDiffusionXLControlNetImg2ImgPipeline, ControlNetModel, AutoencoderKL

IND, UD = Path(os.environ.get('IND', '/ind')), Path(os.environ.get('UD', '/ud'))
PROMPT = ("isometric illustrated city map, hand-drawn digital illustration, clean straight building edges, tidy red tile "
          "roofs and grey slate roofs, simplified facades with rows of windows, lush green rounded trees, light warm-grey "
          "streets and paving, soft even daylight, gentle short shadows, crisp line work, miniature city game art, highly detailed")
NEGATIV = "photo, photorealistic, blurry, noise, cars, people, text, labels, watermark, distorted, warped, melted, low quality"
# (navn, hvor meget der males om 0-1, hvor hårdt kanterne låses)
INDSTILLINGER = [('forsigtig', 0.45, 0.9), ('fri', 0.65, 0.8)]

assert torch.cuda.is_available(), 'intet grafikkort fundet - kør containeren med --gpus all'
print('grafikkort:', torch.cuda.get_device_name(0), f'{torch.cuda.get_device_properties(0).total_memory / 2**30:.0f} GB', flush=True)


def hent(klasse, navn, **kw):
    try: return klasse.from_pretrained(navn, torch_dtype=torch.float16, variant='fp16', use_safetensors=True, **kw)
    except Exception: return klasse.from_pretrained(navn, torch_dtype=torch.float16, **kw)


# Den fulde ControlNet (2,5 GB) kan ikke ligge på et 8 GB-kort ved siden af UNet'en (5 GB): CUDA out of memory.
# Den lille udgave (0,3 GB) passer. Har kortet mere hukommelse: KONTROLNET=diffusers/controlnet-canny-sdxl-1.0
KONTROLNET = os.environ.get('KONTROLNET', 'diffusers/controlnet-canny-sdxl-1.0-small')
print('kontrolnet:', KONTROLNET, flush=True)
controlnet = hent(ControlNetModel, KONTROLNET)
vae = AutoencoderKL.from_pretrained('madebyollin/sdxl-vae-fp16-fix', torch_dtype=torch.float16)
pipe = hent(StableDiffusionXLControlNetImg2ImgPipeline, 'stabilityai/stable-diffusion-xl-base-1.0', controlnet=controlnet, vae=vae)
pipe.enable_model_cpu_offload()      # holder kun den del af modellen på kortet, der er i brug (nødvendigt med 8 GB)
pipe.enable_vae_tiling()
pipe.set_progress_bar_config(disable=True)

UD.mkdir(parents=True, exist_ok=True)
for fil in sorted(IND.glob('*.jpg')) + sorted(IND.glob('*.png')):
    bgr = cv2.imread(str(fil))
    foto = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    graa = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    kanter = cv2.Canny(graa, 60, 150)
    kantbillede = Image.fromarray(np.dstack([kanter] * 3))
    raekke = [bgr]
    for navn, styrke, laas in INDSTILLINGER:
        t = time.time()
        ud = pipe(prompt=PROMPT, negative_prompt=NEGATIV, image=foto, control_image=kantbillede, strength=styrke,
                  controlnet_conditioning_scale=laas, num_inference_steps=30, guidance_scale=6.0,
                  generator=torch.Generator('cpu').manual_seed(7)).images[0]
        ud_bgr = cv2.cvtColor(np.array(ud), cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(UD / f'{fil.stem}_{navn}.png'), ud_bgr)
        raekke.append(ud_bgr)
        print(f'{fil.stem} {navn}: {time.time() - t:.0f} s, topforbrug {torch.cuda.max_memory_allocated() / 2**30:.1f} GB', flush=True)
    cv2.imwrite(str(UD / f'sammenlign_{fil.stem}.jpg'), np.hstack(raekke), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f'Færdig. Se {UD}/sammenlign_*.jpg (foto | forsigtig | fri).')
