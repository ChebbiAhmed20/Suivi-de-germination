# Suivi de germination — Club ISC

Automatic counting of sprouted seedlings in nursery trays, and a website to follow every order.

![The germination monitoring cart in the nursery](documents/img/cart_overview.webp)

*Concept of the cart: a camera above the benches films the trays, a Raspberry Pi 5 runs the model and the server, an ESP32 reads the wheel encoders and sensors, all powered by an on-board battery.*

## Purpose

In a nursery, staff check germination by walking the benches and counting seedlings by eye: slow, tiring, and late to spot a problem. This project does it with a camera, on a phone today and on a cart later:

1. **See:** each order has a QR code. The camera reads it, then photographs its trays.
2. **Count:** the model finds the tray and its cells, and says which ones have sprouted.
3. **Follow:** the website shows each order day by day, and warns when there will be fewer plants than the customer ordered.

## Two parts

| Folder | Content | What works | What's left first |
|---|---|---|---|
| [**`computer_vision/`**](computer_vision/README.md) | The model that counts, its data and its documentation | Counts a tray photo without a click, tested on public photos | **Photos of our own trays**: none yet |
| [**`website/`**](website/README.md) | The website, its server and its database | All the supervisor's pages and the phone page, tested on simulated data | A try with a real phone and a printed QR code |

The website calls the model from one file only, so each part can change alone. The architecture and every endpoint are in [`website/ENDPOINTS.md`](website/ENDPOINTS.md).

What concerns both is in [`documents/`](documents/): the [specification](documents/cahier_des_charges/Cahier_des_charges_Suivi_Germination_v1.1.md) (French), the [work plan](documents/work_plan.md) and the [project review of 23/12/2026](documents/project_review.md).

## Quick start

```powershell
pip install fastapi uvicorn python-multipart qrcode opencv-python pillow numpy ultralytics
python computer_vision/modele/v2/count_auto.py photo.jpg
```

This counts a tray photo. For the website with invented orders (needs Node.js):

```powershell
npm --prefix website/interface install
npm --prefix website/interface run build
python website/server/server.py --simulated
```

Then open <http://127.0.0.1:8000>.

## Not in git

The public datasets, the cut cells, the training runs, the customers' data and photos: too large, private, or made again by the scripts. The trained models are in git.
