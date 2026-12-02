#!/usr/bin/env python3
"""Prøve: gentegn rå celler med Stable Diffusion XL, låst til fotoets kanter (ControlNet canny) og styret mod
kortets stil (IP-Adapter med stil.png som forbillede).

Fotoet bruges to gange: som udgangsbillede (så farver og flader følger virkeligheden) og som kanttegning, der
tvinger modellen til at holde huse, tage og veje præcis på plads. Stilbilledet påvirker kun de lag i modellen,
der styrer stil (InstantStyle), så modellen tager farver og streg fra det, men ikke dets huse.
Hver celle tegnes med nogle indstillinger, så vi kan se, hvor meget frihed og stil modellen skal have. Resultatet
lægges i /ud sammen med en sammenligning: foto | hver indstilling | stilbilledet.
Første kørsel henter modellerne til /modeller (ca. 10 GB, plus ca. 4 GB til IP-Adapteren).

Miljøvariable: KONTROLNET (model), STIL (sti til stilbillede, tom = uden), CELLER (fx "0_0 1_1"), PROEVE (navn,
der sættes foran filerne).
"""
import os, time
from pathlib import Path
import numpy as np, cv2, torch
from PIL import Image
from diffusers import StableDiffusionXLControlNetImg2ImgPipeline, ControlNetModel, AutoencoderKL

IND, UD = Path(os.environ.get('IND', '/ind')), Path(os.environ.get('UD', '/ud'))
STIL = os.environ.get('STIL', '/stil.png')
CELLER = os.environ.get('CELLER', '').split()
PROEVE = os.environ.get('PROEVE', 'stil')
LORA = os.environ.get('LORA', '')                       # sti til en .safetensors med kortets stil (lokal/traen_lora.sh)
LORA_VAEGT = float(os.environ.get('LORA_VAEGT', '1.0'))
TRIGGER = os.environ.get('TRIGGER', '')                 # ord, LoRA'en er trænet med, sættes foran prompten
PROMPT = ("isometric illustrated city map, hand-painted digital illustration, terracotta red tile roofs and dark grey "
          "slate roofs, cream and white facades with neat rows of windows, light warm-grey streets and paving, rounded "
          "trees only in parks and along streets, soft even daylight, gentle short shadows, clean crisp edges, finely "
          "detailed miniature city")
NEGATIV = ("photo, photorealistic, blurry, noise, grain, washed out, desaturated, blue tint, green roof, rooftop garden, "
           "grass on roofs, moss, cars, parked cars, vehicles, people, text, labels, watermark, 3d render, cgi, glossy, "
           "plastic, distorted, warped, melted, smeared, low quality")
PROMPT = os.environ.get('PROMPT') or PROMPT
# (navn, hvor meget der males om 0-1, hvor hårdt kanterne låses, hvor stærkt stilbilledet trækker[, guidance])
# Stilstyrke som tal: stilbilledet virker i alle lag (stærkt, men kan låne indhold fra stilbilledet).
# Som 'blok:x': kun i stilblokken (InstantStyle), som ikke låner indhold, men trækker svagere.
INDSTILLINGER = [('alle06', 0.75, 0.9, 0.6), ('alle08', 0.90, 1.0, 0.8), ('blok15', 0.90, 1.0, 'blok:1.5')]
if os.environ.get('INDSTILLINGER'): INDSTILLINGER = [tuple(i) for i in __import__('json').loads(os.environ['INDSTILLINGER'])]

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
# FARVE_CN (fx xinsir/controlnet-tile-sdxl-1.0): en ekstra ControlNet, der får et sløret foto at se og holder
# fotoets farver og flader. Så kan modellen tegne mere frit (høj ommaling) uden at græs bliver til sand.
# FARVE_VAEGT: hvor hårdt farverne låses; FARVE_SLOER: hvor meget fotoet sløres (pixels, gaussisk sigma).
FARVE_CN = os.environ.get('FARVE_CN', '')
FARVE_VAEGT = float(os.environ.get('FARVE_VAEGT', '0.5'))
FARVE_SLOER = float(os.environ.get('FARVE_SLOER', '6'))
if FARVE_CN:
    print('farve-kontrolnet:', FARVE_CN, FARVE_VAEGT, FARVE_SLOER, flush=True)
    controlnet = [controlnet, hent(ControlNetModel, FARVE_CN)]
vae = AutoencoderKL.from_pretrained('madebyollin/sdxl-vae-fp16-fix', torch_dtype=torch.float16)
pipe = hent(StableDiffusionXLControlNetImg2ImgPipeline, 'stabilityai/stable-diffusion-xl-base-1.0', controlnet=controlnet, vae=vae)
stil = None
if STIL and Path(STIL).exists():
    pipe.load_ip_adapter('h94/IP-Adapter', subfolder='sdxl_models', weight_name='ip-adapter_sdxl.bin')
    stil = Image.open(STIL).convert('RGB')
    print('stilbillede:', STIL, flush=True)
if LORA:
    pipe.load_lora_weights(str(Path(LORA).parent), weight_name=Path(LORA).name, adapter_name='stil')
    pipe.set_adapters(['stil'], adapter_weights=[LORA_VAEGT])
    print('lora:', LORA, LORA_VAEGT, flush=True)
# CPU-offload holder kun den del af modellen på kortet, der er i brug. Nødvendigt med 8 GB, men gør det langsomt.
# Med 12 GB eller mere ligger hele modellen på kortet. OFFLOAD=1/0 tvinger det ene eller det andet.
hukommelse = torch.cuda.get_device_properties(0).total_memory / 2**30
offload = os.environ.get('OFFLOAD', '1' if hukommelse < 12 else '0') == '1'
if offload: pipe.enable_model_cpu_offload()
else: pipe.to('cuda')
print('cpu-offload:', 'til' if offload else 'fra', flush=True)
pipe.enable_vae_tiling()
pipe.set_progress_bar_config(disable=True)
# TRIN: antal skridt (standard 30). SAMPLER=dpmpp: DPM++ 2M Karras i stedet for standard (Euler), ofte skarpere.
TRIN = int(os.environ.get("TRIN", 30))
if os.environ.get("SAMPLER") == "dpmpp":
    from diffusers import DPMSolverMultistepScheduler
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)

UD.mkdir(parents=True, exist_ok=True)
filer = sorted(IND.glob('*.jpg')) + sorted(IND.glob('*.png'))
if CELLER: filer = [f for f in filer if f.stem in CELLER]
# TEGN_TIL=<mappe>: tegn til kortet i stedet for en prøve. Første indstilling bruges, cellen gemmes som
# <mappe>/<celle>.png (samme navne som pipeline/tegn.py), færdige celler springes over, ingen sammenligning.
TEGN_TIL = Path(os.environ['TEGN_TIL']) if os.environ.get('TEGN_TIL') else None
if TEGN_TIL:
    TEGN_TIL.mkdir(parents=True, exist_ok=True)
    INDSTILLINGER = INDSTILLINGER[:1]
    # ORDEN=<fil>: tegn kun cellerne i filen (navne som 12_40, adskilt af mellemrum/linjeskift) og i den rækkefølge
    if os.environ.get('ORDEN'):
        orden = Path(os.environ['ORDEN']).read_text().split()
        efter_navn = {f.stem: f for f in filer}
        filer = [efter_navn[c] for c in orden if c in efter_navn]
    vandfil = TEGN_TIL.parent / 'vandceller.txt'
    kendt_vand = set(vandfil.read_text().split()) if vandfil.exists() else set()
    filer = [f for f in filer if not (TEGN_TIL / f'{f.stem}.png').exists() and f.stem not in kendt_vand]
    print(f'{len(filer)} celler mangler at blive tegnet', flush=True)
# SPRING_VAND=0.97: spring celler over, hvor mindst den andel af det rå foto er åbent vand (mørkt, roligt, ikke
# rødligt; samme kendetegn som vand.py). Vandet tegnes aldrig af modellen, så de celler er spild af tid. Bruges kun med
# TEGN_TIL; de oversprungne skrives i <TEGN_TIL>/../vandceller.txt.
SPRING_VAND = float(os.environ.get('SPRING_VAND', '0') or 0)


def vandandel(bgr):
    lille = cv2.resize(bgr, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(lille, cv2.COLOR_BGR2GRAY).astype(np.float32)
    b, gr, r = [lille[..., i].astype(np.float32) for i in range(3)]
    mid = cv2.blur(g, (9, 9)); spr = np.sqrt(np.maximum(cv2.blur(g * g, (9, 9)) - mid ** 2, 0))
    return float(((mid > 25) & (mid < 125) & (spr < 6) & (b >= r - 2) & (gr >= r - 2)).mean())


for nr, fil in enumerate(filer, 1):
    bgr = cv2.imread(str(fil))
    if bgr is None: print(f'{fil.stem}: kan ikke læses, springes over', flush=True); continue
    if TEGN_TIL and SPRING_VAND and vandandel(bgr) >= SPRING_VAND:
        with open(TEGN_TIL.parent / 'vandceller.txt', 'a') as v: v.write(fil.stem + '\n')
        print(f'{nr}/{len(filer)} {fil.stem}: vand, springes over', flush=True)
        continue
    original = bgr
    # FJERN_BILER=1: mal fotoets køretøjer ud (biler.py), før kanter og udgangsbillede laves
    if os.environ.get('FJERN_BILER'):
        import biler
        bgr, bilmaske = biler.fjern(bgr)
        print(f'{fil.stem}: {cv2.connectedComponents(bilmaske)[0] - 1} køretøjer malet ud', flush=True)
    foto = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    graa = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    kanter = cv2.Canny(graa, 60, 150)
    # Kanter i beplantning (grønt i fotoet) og små løsrevne stumper fra løv og skygger låser modellen fast på noget,
    # den så tegner som klodser. Fjern dem; husenes og gadernes lange kanter bliver.
    if os.environ.get('FJERN_GROENT'):   # valgfrit: uden kanter tegner modellen parker som slørede klatter
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        groen = cv2.inRange(hsv, (30, 35, 25), (95, 255, 255))
        groen = cv2.morphologyEx(groen, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        kanter[cv2.dilate(groen, np.ones((7, 7), np.uint8)) > 0] = 0
    n, etiket, stat, _ = cv2.connectedComponentsWithStats(kanter, connectivity=8)
    kanter[np.isin(etiket, np.where(stat[:, cv2.CC_STAT_AREA] < int(os.environ.get('MIN_KANT', 40)))[0])] = 0
    # UDGLAT=1 (eller 'rumlig,farve', standard 12,28): udgangsbilledet glattes (mean shift), så flader beholder fotoets farve (græs forbliver grønt),
    # mens smådetaljer som biler forsvinder. Så kan der males mindre om, og stilen kommer fra LoRA'en.
    if os.environ.get('UDGLAT'):
        sp, sr = (float(x) for x in (os.environ['UDGLAT'].split(',') if ',' in os.environ['UDGLAT'] else (12, 28)))
        foto = Image.fromarray(cv2.cvtColor(cv2.pyrMeanShiftFiltering(bgr, sp, sr, maxLevel=2), cv2.COLOR_BGR2RGB))
    if os.environ.get('GEM_KANTER'): cv2.imwrite(str(UD / f'kanter_{fil.stem}.png'), kanter)
    kantbillede = Image.fromarray(np.dstack([kanter] * 3))
    raekke = [original]
    for navn, styrke, laas, stilstyrke, *rest in INDSTILLINGER:
        vejledning = rest[0] if rest else 6.0
        t = time.time()
        ekstra = {}
        if stil is not None:
            # InstantStyle: kun den blok i UNet'en, der bærer stil, får stilbilledet at se.
            if isinstance(stilstyrke, str): pipe.set_ip_adapter_scale({'up': {'block_0': [0.0, float(stilstyrke.split(':')[1]), 0.0]}})
            else: pipe.set_ip_adapter_scale(stilstyrke)
            ekstra['ip_adapter_image'] = stil
        # BESKRIVELSER: mappe med <celle>.txt fra beskriv.py (kørt på fotoet). Med en LoRA trænet på beskrivelser
        # passer prompten så til det, cellen indeholder; den faste PROMPT lægges bagefter som stilbeskrivelse.
        beskrivelse = Path(os.environ.get('BESKRIVELSER', '/beskrivelser')) / f'{fil.stem}.txt'
        tekst = beskrivelse.read_text(encoding='utf-8') + ', ' + PROMPT if beskrivelse.exists() else \
            (TRIGGER + ', ' if TRIGGER else '') + PROMPT
        styring, laase = kantbillede, laas
        if FARVE_CN:
            sloeret = cv2.GaussianBlur(cv2.cvtColor(np.array(foto), cv2.COLOR_RGB2BGR), (0, 0), FARVE_SLOER)
            styring = [kantbillede, Image.fromarray(cv2.cvtColor(sloeret, cv2.COLOR_BGR2RGB))]
            laase = [laas, FARVE_VAEGT]
        ud = pipe(prompt=tekst,negative_prompt=NEGATIV, image=foto, control_image=styring, strength=styrke,
                  controlnet_conditioning_scale=laase, num_inference_steps=TRIN, guidance_scale=vejledning,
                  generator=torch.Generator('cpu').manual_seed(7), **ekstra).images[0]
        ud_bgr = cv2.cvtColor(np.array(ud), cv2.COLOR_RGB2BGR)
        if TEGN_TIL:
            cv2.imwrite(str(TEGN_TIL / f'{fil.stem}.png'), ud_bgr)
            print(f'{nr}/{len(filer)} {fil.stem}: {time.time() - t:.0f} s', flush=True)
            break
        cv2.imwrite(str(UD / f'{PROEVE}_{fil.stem}_{navn}.png'), ud_bgr)
        raekke.append(ud_bgr)
        # FORFIN='skala,styrke[,kantlås]' (fx 1.5,0.3): forfinende omgang. Tegningen skaleres op og males let om
        # med samme LoRA og fotoets kanter, så der kommer flere detaljer, og skaleres ned igen til cellens størrelse.
        if os.environ.get('FORFIN'):
            t = time.time()
            skala, fstyrke, *flaas = (float(x) for x in os.environ['FORFIN'].split(','))
            n = int(round(bgr.shape[1] * skala / 64) * 64)
            stor = ud.resize((n, n), Image.LANCZOS)
            stor_kant = Image.fromarray(np.dstack([cv2.resize(kanter, (n, n), interpolation=cv2.INTER_NEAREST)] * 3))
            fin = pipe(prompt=tekst, negative_prompt=NEGATIV, image=stor, control_image=stor_kant, strength=fstyrke,
                       controlnet_conditioning_scale=flaas[0] if flaas else 0.5, num_inference_steps=30,
                       guidance_scale=vejledning, generator=torch.Generator('cpu').manual_seed(7), **ekstra).images[0]
            fin_bgr = cv2.resize(cv2.cvtColor(np.array(fin), cv2.COLOR_RGB2BGR), (bgr.shape[1], bgr.shape[0]),
                                 interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(UD / f'{PROEVE}_{fil.stem}_{navn}_fin.png'), fin_bgr)
            raekke.append(fin_bgr)
            print(f'{fil.stem} {navn} forfinet ({n} px): {time.time() - t:.0f} s', flush=True)
        print(f'{fil.stem} {navn}: {time.time() - t:.0f} s, topforbrug {torch.cuda.max_memory_allocated() / 2**30:.1f} GB', flush=True)
    if TEGN_TIL: continue
    if stil is not None and not os.environ.get('UDEN_STIL_I_SAMMENLIGNING'):
        raekke.append(cv2.cvtColor(np.array(stil.resize(foto.size)), cv2.COLOR_RGB2BGR))
    # OpenAI-tegningen af samme udsnit, hvis den er lagt i FACIT-mappen som <celle>.png
    facit = Path(os.environ.get('FACIT', '/facit')) / f'{fil.stem}.png'
    if facit.exists(): raekke.append(cv2.resize(cv2.imread(str(facit)), (bgr.shape[1], bgr.shape[0])))
    cv2.imwrite(str(UD / f'sammenlign_{PROEVE}_{fil.stem}.jpg'), np.hstack(raekke), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f'Færdig. Se {UD}/sammenlign_{PROEVE}_*.jpg (foto | ' + ' | '.join(i[0] for i in INDSTILLINGER) + (' | stil)' if stil else ')'))
