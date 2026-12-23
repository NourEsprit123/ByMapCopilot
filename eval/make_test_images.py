"""Crée 11 images de test (affiches, menu, étiquettes, images dégradées) et leur fichier de valeurs attendues.
Toutes les images sont dessinées ici : aucune donnée réelle. Usage : python eval/make_test_images.py
"""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    from arabic_reshaper import reshape
    from bidi.algorithm import get_display
    HAS_AR = True
except ImportError:
    HAS_AR = False

OUT = Path(__file__).parent
IMG = OUT / "images"
IMG.mkdir(exist_ok=True)
FONTS = [
    "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans-Bold.ttf",
]
random.seed(7)


def font(size: int):
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def ar(text: str) -> str:
    return get_display(reshape(text))


def poster(lines, bg, fg, accent, size=(900, 600)):
    """lines : [(texte, taille, 'normal'|'accent')], centrées verticalement."""
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, size[0] - 20, size[1] - 20], outline=accent, width=6)
    total = sum(int(s * 1.5) for _, s, _ in lines)
    y = (size[1] - total) // 2
    for text, s, kind in lines:
        f = font(s)
        w = d.textlength(text, font=f)
        x = (size[0] - w) / 2
        if kind == "accent":
            d.rounded_rectangle([x - 20, y - 6, x + w + 20, y + s * 1.25], 14, fill=accent)
            d.text((x, y), text, font=f, fill=bg)
        else:
            d.text((x, y), text, font=f, fill=fg)
        y += int(s * 1.5)
    return img


def degrade(img, blur=0.0, rotate=0.0, brightness=1.0, noise=0.0):
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor=(90, 90, 90))
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if noise:
        n = Image.effect_noise(img.size, 40).convert("RGB")
        img = Image.blend(img, n, noise)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return img


S = {
    "cafe": dict(nom="Café Sidi", categorie="Café", ville="Sidi Bouzid"),
    "pizza": dict(nom="Pizza Roma", categorie="Pizzeria", ville="Sidi Bouzid"),
    "boutique": dict(nom="Boutique Yasmine", categorie="Boutique de vêtements", ville="Sidi Bouzid"),
    "librairie": dict(nom="Librairie Nour", categorie="Librairie", ville="Sidi Bouzid"),
    "boulangerie": dict(nom="Boulangerie El Baraka", categorie="Autre", ville="Sidi Bouzid"),
    "meubles": dict(nom="Meubles Dar Home", categorie="Autre", ville="Sidi Bouzid"),
    "fleuriste": dict(nom="Fleuriste Yasmin", categorie="Autre", ville="Sidi Bouzid"),
    "nakhla": dict(nom="مخبزة النخيل", categorie="Autre", ville="Tunis"),
}


def E(produits=(), prix=None, debut=None, fin=None, cond=None):
    return dict(produits=list(produits), prix_ou_remise=prix, date_debut=debut, date_fin=fin, conditions=cond)


cafe_lines = [("CAFÉ SIDI", 64, "normal"), ("Café + croissant", 46, "normal"),
              ("4 dinars", 70, "accent"), ("Jusqu'au 25 décembre", 36, "normal")]
pizza_lines = [("PIZZA ROMA", 64, "normal"), ("Pizza thon", 46, "normal"),
               ("2 achetées, 1 offerte", 52, "accent"), ("Ce week-end", 40, "normal")]
WARM = ((255, 244, 224), (60, 30, 20), (200, 70, 30))
BLUE = ((230, 242, 255), (20, 40, 80), (20, 90, 170))

CASES = [  # (nom de fichier, boutique, image, attendu, note)
    ("01_affiche_cafe", "cafe", poster(cafe_lines, *WARM),
     E(["café", "croissant"], "4 dinars", None, "25 décembre"), "affiche simple"),
    ("02_affiche_pizza", "pizza", poster(pizza_lines, *BLUE),
     E(["pizza thon"], "2 achetées, 1 offerte", "ce week-end", "ce week-end"), "offre par quantité"),
    ("03_menu_pizzeria", "pizza", poster([
        ("PIZZA ROMA - MENU", 48, "normal"), ("Margherita ..... 8 DT", 34, "normal"),
        ("Thon ..... 10 DT", 34, "normal"), ("Reine ..... 11 DT", 34, "normal"),
        ("MENU FAMILLE : 2 pizzas + 1 boisson = 25 dinars", 30, "accent")], *BLUE),
     E(["pizzas", "boisson"], "25 dinars"), "menu avec prix distracteurs"),
    ("04_etiquette_canape", "meubles", poster([
        ("Canapé 3 places", 58, "normal"), ("900 dinars", 78, "accent"),
        ("Paiement en 6 fois sans frais", 36, "normal")], *WARM, size=(800, 500)),
     E(["canapé 3 places"], "900 dinars", None, None, "paiement en 6 fois sans frais"), "étiquette de prix"),
    ("05_affiche_soldes", "boutique", poster([
        ("BOUTIQUE YASMINE", 56, "normal"), ("SOLDES -30%", 80, "accent"),
        ("sur les robes", 44, "normal"), ("du 21 au 31 décembre", 38, "normal")], *BLUE),
     E(["robes"], "-30%", "21 décembre", "31 décembre"), "période du X au Y"),
    ("06_librairie", "librairie", poster([
        ("LIBRAIRIE NOUR", 58, "normal"), ("Un livre acheté", 46, "normal"),
        ("le deuxième à moitié prix", 50, "accent"), ("Sur place uniquement", 36, "normal")], *WARM),
     E(["livre"], "le deuxième à moitié prix", None, None, "sur place uniquement"), "remise sans chiffre"),
    ("07_etiquette_baguette", "boulangerie", poster([
        ("Boulangerie El Baraka", 44, "normal"), ("Baguette", 64, "normal"),
        ("250 millimes", 72, "accent")], *BLUE, size=(800, 480)),
     E(["baguette"], "250 millimes"), "unité millimes"),
    ("09_affiche_cafe_floue", "cafe", degrade(poster(cafe_lines, *WARM), blur=2.2, rotate=3),
     E(["café", "croissant"], "4 dinars", None, "25 décembre"), "image dégradée : floue et inclinée"),
    ("10_affiche_pizza_sombre", "pizza", degrade(poster(pizza_lines, *BLUE), blur=1.2, rotate=-5,
                                                 brightness=0.55, noise=0.18),
     E(["pizza thon"], "2 achetées, 1 offerte", "ce week-end", "ce week-end"),
     "image dégradée : sombre, bruitée, inclinée"),
    ("11_fleuriste_sans_prix", "fleuriste", poster([
        ("FLEURISTE YASMIN", 54, "normal"), ("Bouquet de roses", 54, "normal"),
        ("Offre spéciale", 60, "accent")], *WARM),
     E(["bouquet de roses"]), "piège : aucun prix sur l'affiche"),
]
if HAS_AR:
    CASES.insert(7, ("08_affiche_arabe", "nakhla", poster([
        (ar("مخبزة النخيل"), 64, "normal"), (ar("كرواسون بـ 2 دينار"), 58, "accent"),
        (ar("حتى 30 جانفي"), 44, "normal")], *WARM),
        E(["كرواسون"], "2 دينار", None, "30 جانفي"), "texte arabe"))
else:
    print("arabic-reshaper et python-bidi manquants : image arabe ignorée (pip install arabic-reshaper python-bidi)")

with open(OUT / "dataset_photos.jsonl", "w", encoding="utf-8") as f:
    for i, (name, shop, img, exp, note) in enumerate(CASES, 1):
        img.save(IMG / f"{name}.png")
        f.write(json.dumps(dict(id=i, file=f"images/{name}.png", shop=S[shop],
                                expected=exp, note=note), ensure_ascii=False) + "\n")
print(f"{len(CASES)} images créées dans {IMG}")