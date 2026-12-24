# Vision models that could help this project

Research of 24/12/2026. The goal is to pick models that help us **count sprouted cells** (a visible root counts) on trays photographed from the cart, with the model running **offline on a Raspberry Pi 5**, trained on an **RTX 2050 (4 GB)**.

Numbers come from vendors and papers (mostly COCO benchmarks), not from our data. Each model must be tested on our own cells before we trust it.

## Summary

| Use in the project | Best candidates | Runs on the Pi? | Licence | Verdict |
|---|---|---|---|---|
| **Cell classifier (V3: empty / sprouted)** | YOLO26n-cls · MobileNetV4 / EfficientNet (timm) | Yes (NCNN, or Hailo) | AGPL-3.0 · Apache-2.0 | **Use now** |
| **Strong features with few labels** | NVIDIA C-RADIOv4 · Meta DINOv3 | No (too big) | NVIDIA Open Model · DINOv3 licence | **Use on the PC** (teacher, labelling help) |
| **Pre-labelling our own photos** | SAM 3 · OWLv2 / Grounding DINO | No | SAM licence · Apache-2.0 | **Use on the PC** with Roboflow / FiftyOne |
| **Tray / cell detector (V1 fallback)** | RF-DETR · D-FINE · DEIMv2 · YOLO26n | Yes (slow for DETRs) | Apache-2.0 · AGPL-3.0 | Only if the OpenCV grid fails |
| **Large NVIDIA multimodal models** | Nemotron 3.5 Super VL, Nemotron 3 Nano Omni, Cosmos 3, LocateAnything-3B | No | Various; LocateAnything is research-only | **Not useful** for us |

## 1. Cell classifier — the core model (V3)

The job is small: a 128 × 128 crop of one cell → a score from 0 to 1. Around 220 crops per tray. A small classifier does this well.

- **YOLO26n-cls (Ultralytics).** Already installed. Training is one command (`yolo classify train ... imgsz=128`). It exports to **NCNN**, the fastest format on the Pi 5 CPU, and to **Hailo** (AI HAT+ / AI HAT+ 2) as INT8.
  - Licence: **AGPL-3.0**. Fine for us while the code stays public (the repo is public); a closed commercial product would need the Ultralytics licence.
- **MobileNetV4 / EfficientNet / ConvNeXt-Atto (timm, torchvision).** Same job, **Apache-2.0**. A bit more code to write. Good second model to compare against YOLO26-cls and a backup if the licence becomes a problem.

**Plan:** YOLO26n-cls first (done 24/12/2026: [V3](../06_modele/v3/README.md)), then one timm model, and compare them on the test set, by source (Broccoli, Cabai, Plug), and on root-only cells.

## 2. Foundation models — NVIDIA C-RADIOv4 and DINOv3

These are large "backbones" that have learned general visual features from huge datasets. You don't run them on the Pi; you use them on the PC.

- **NVIDIA C-RADIOv4** (2026). One encoder distilled from three teachers: SigLIP2, DINOv3 and SAM 3. Sizes: SO400M (about 400 M parameters, fits in our 4 GB GPU at half precision) and H (ViT-H, larger). NVIDIA Open Model License, which allows commercial use.
- **Meta DINOv3.** Very good features for plants. Several agriculture papers in 2026 use it (blueberries, crop detection).

**How they help us:**

1. **Few labels.** When our own photos arrive, we will have only a few hundred labelled cells. A simple classifier on top of frozen C-RADIOv4 / DINOv3 features ("linear probe") usually beats a small model trained from scratch at this size.
2. **Teacher.** The big model labels thousands of unlabelled cells. The small Pi model then learns from those labels (distillation).
3. **Finding mistakes.** Similar cells cluster together in feature space, which shows wrong labels. FiftyOne has a C-RADIOv4 plugin.

## 3. Pre-labelling helpers — SAM 3, OWLv2, Grounding DINO

These find objects from a **text prompt** ("a small green seedling", "a white root") without training.

- **SAM 3 (Meta).** Returns masks, not only boxes. It is the best text-prompted segmenter in 2026 comparisons. A CVPR 2026 workshop paper on cowpea flowers found that the wording of the prompt matters a lot: describe the colour and the plant part ("a single …").
- **OWLv2, Grounding DINO.** Same idea, boxes only. Grounding DINO ignored the extra detail in the prompts in that study.

**How they help us:** pre-label our tray photos (leaf / root / empty) so the team only corrects labels in Roboflow instead of drawing everything. They are too slow and too big for the cart.

## 4. Detectors — for the tray or the cells (V1 fallback)

If the automatic grid with OpenCV is not reliable, a detector can find the tray, or each cell, directly.

| Model | Licence | Pi 5 CPU (COCO, 640 px) | Note |
|---|---|---|---|
| YOLO26n | AGPL-3.0 | about 7–15 FPS (NCNN) | Fastest; STAL helps with small objects |
| DEIMv2-Pico | Apache-2.0 | about 6 FPS | Best Apache option for speed |
| RF-DETR-N | Apache-2.0 | about 2.4 FPS | More accurate, slower |
| D-FINE | Apache-2.0 | 0.4 FPS (X size) | Most accurate, too slow for large sizes |

One photo per tray is taken, so even 1–2 FPS would be acceptable for us.

## 5. NVIDIA's big models — why they don't fit

| Model | What it is | Why not for us |
|---|---|---|
| Nemotron 3.5 Super VL | 120 B vision-language model | Needs datacentre GPUs |
| Nemotron 3 Nano Omni | 30 B (3 B active) vision + audio + text | Too big for the Pi and our 4 GB GPU; it describes, doesn't count cells |
| Cosmos 3 | "Physical AI" world model | Made for robots and video generation |
| Nemotron-Labs-Image-30B | Image generation | Reported to need 4 × H100 |
| LocateAnything-3B | Finds objects from text | **Research-only licence**; 3 B is tight on 4 GB. Experiments only |

The NVIDIA model that **is** useful is **C-RADIOv4** (section 2).

## 6. Research close to our project

- **ADS-YOLO** (MDPI *Plants*, 2026). Detects newly emerged pepper seedlings in plug trays; also tested on spinach and muskmelon. Built on YOLO11n. Close to our task; worth reading for the small-seedling tricks.
- **SPROUT** (Klimes et al., 2026). Estimates the emergence time of each well from **a series of photos over days**, then draws emergence curves per tray (final rate, EC50, synchrony). This is what V4/V5 (follow-up over days) could become.
- **Tomato plug-tray missed-seeding detection** (2023, YOLOv5x) and **SSD MobileNet seedling counting** (MDPI 2023). Older, but the same problem.

## 7. Hardware option for the Pi

- **Raspberry Pi AI HAT+ (Hailo-8) / AI HAT+ 2 (Hailo-10H).** Ultralytics exports YOLO26 classification to Hailo as INT8. YOLO26n detection reaches about 22 ms per image on the Hailo-8. Only needed if the Pi CPU is too slow; for 220 small crops, the CPU with NCNN will probably be enough. Measure first.

## Recommended order

1. ~~Train YOLO26n-cls on the public cells~~ (done 24/12/2026: [V3](../06_modele/v3/README.md)). Then train one timm model (Apache) and compare.
2. **When our photos arrive:** C-RADIOv4 or DINOv3 features + linear probe on our few labels; compare with step 1.
3. **Labelling:** SAM 3 pre-labels → team corrects in Roboflow; FiftyOne to find wrong labels.
4. **V1:** OpenCV grid first; RF-DETR / YOLO26n detector only if needed.
5. **Later (V4/V5):** read SPROUT for per-cell emergence over time.

## Sources

- NVIDIA: [Nemotron 3 Nano Omni](https://blogs.nvidia.com/blog/nemotron-3-nano-omni-multimodal-ai-agents/), [Cosmos 3](https://nvidianews.nvidia.com/news/nvidia-launches-cosmos-3-the-open-frontier-foundation-model-for-physical-ai), [LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B), [Open models Oct 2026](https://articlesaboutai.com/nvidia-open-ai-models-october-2026/), [Image model roundup](https://www.kombitz.com/2026/11/28/ai-image-video-model-news-roundup-november-28-2026/)
- C-RADIOv4: [tech report](https://arxiv.org/html/2601.17237v1), [GitHub NVlabs/RADIO](https://github.com/NVlabs/RADIO), [SO400M in FiftyOne](https://docs.voxel51.com/model_zoo/models/nv_labs_c_radio_v4_so400m.html), [Voxel51 blog](https://voxel51.com/blog/c-radiov4-distilled-vision-foundation-model), [MarkTechPost](https://www.marktechpost.com/2026/02/06/nvidia-ai-releases-c-radiov4-vision-backbone-unifying-siglip2-dinov3-sam3-for-classification-dense-prediction-segmentation-workloads-at-scale/)
- Detectors and the Pi: [Pi 5, 75 models](https://www.visionanalysis.org/articles/best-object-detection-rpi5), [Ultralytics edge comparison](https://www.ultralytics.com/blog/best-object-detection-models-edge-devices), [Roboflow real-time models](https://roboflow.com/blog/best-real-time-computer-vision-models), [Roboflow commercial models](https://roboflow.com/blog/best-commercially-usable-object-detection-models), [JetBrains 2026](https://blog.jetbrains.com/pycharm/2026/07/best-object-detection-models-for-machine-learning-in-2026/), [Ultralytics Pi guide](https://docs.ultralytics.com/guides/raspberry-pi), [Ultralytics Hailo export](https://docs.ultralytics.com/integrations/hailo), [Arm runtime YOLO26](https://learn.arm.com/learning-paths/embedded-and-microcontrollers/yolo26-arm-runtime/compare-performance/), [Sixfab AI HAT benchmark](https://sixfab.com/blog/raspberry-pi-5-ai-hat-benchmark-deepx-vs-hailo/)
- Foundation and open-vocabulary: [Does your VFM speak plant? (CVPRW 2026)](https://arxiv.org/html/2604.09920), [SAM 3 + DINOv3 distillation](https://arxiv.org/pdf/2604.27128), [DINOv3 blueberries](https://arxiv.org/pdf/2603.02419), [SegRAG](https://arxiv.org/html/2605.17630v2), [OWLv2 + DINOv3 pipeline](https://github.com/Pratham-22/owlv2-dinov3-open-vocabulary-pipeline), [Roboflow zero-shot models](https://roboflow.com/blog/best-zero-shot-open-vocabulary-detection-models)
- Seedlings: [ADS-YOLO](https://www.mdpi.com/2223-7747/15/21/3451), [SPROUT](https://zenodo.org/records/21885605/files/Klimes%20et%20al%202026.pdf?download=1), [Tomato plug tray](https://www.sciencedirect.com/science/article/abs/pii/S0168169923001886), [Seedling counts MDPI](https://www.mdpi.com/2311-7524/9/10/1134)
