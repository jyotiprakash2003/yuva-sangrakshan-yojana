"""Draws frontend/public/avatars/lokpal.png (v7 Lokpal, 24x24 pixel grid scaled to 1024 px). Usage: python make_lokpal_avatar.py out.png"""
import sys
from PIL import Image, ImageDraw
G = [
"........................",
"........................",
"........KKKKKK..........",
"......KKWWWWWWKK........",
"....KKWWWWWwWWWWKK......",
"...KWWWWWWWwWWWWWWK.....",
"...KwwwwwwwwwwwwwwK.....",
"...KGSSSSSSSSSSSSGK.....",
"...KGSKKKSSSSKKKSGK.....",
"...KKKKKKKSSKKKKKKK.....",
"...KKLLLLKKKKLLLLKK.....",
"...KSKLPLKSSKLPLKSK.....",
"...KSKLLLKSSKLLLKSK..KK.",
"...KSSKKKSSsSKKKSSK.KOOK",
"....KSSSSSSsSSSSSK..OLLO",
"....KSGGGGGGGGGGSK..OLLO",
"....KGGSSKKKKSSGGK..KOOK",
".....KSSSSSSSSSSK....KK.",
"......KKSSSSSSKK....H...",
".......KKSSSSKK.....HH..",
"...KKKKJJCCCCJJKKKK.H...",
"..KJJJJJjCCCCjJJJJJK....",
".KJJJJJJJCCCCJJJJJJJ....",
".KJJJJJJJCCCCJJJJJJJ....",
]
P = {
".": (126, 104, 142), "K": (35, 31, 40), "W": (242, 238, 228), "w": (214, 207, 193),
"S": (201, 138, 94), "s": (169, 110, 72), "G": (190, 185, 178), "L": (214, 229, 236),
"P": (35, 31, 40), "M": (236, 232, 224), "t": (150, 92, 70), "J": (75, 70, 82),
"j": (58, 54, 64), "C": (242, 238, 228), "O": (201, 162, 39), "H": (107, 74, 46),
}
N, PX = 24, 42
img = Image.new("RGBA", (1024, 1024), P["."] + (255,))
d = ImageDraw.Draw(img)
off = (1024 - N * PX) // 2
for y, row in enumerate(G):
    row = row[:N].ljust(N, ".")
    for x, ch in enumerate(row):
        if ch != ".":
            d.rectangle([off + x * PX, off + y * PX, off + (x + 1) * PX - 1, off + (y + 1) * PX - 1], fill=P[ch] + (255,))
# extend the body to the bottom edge like the other avatars
last = G[-1][:N].ljust(N, ".")
for x, ch in enumerate(last):
    if ch != "." and ch not in "OHL":
        d.rectangle([off + x * PX, off + N * PX, off + (x + 1) * PX - 1, 1023], fill=P[ch] + (255,))
img.save(sys.argv[1])
img.resize((256, 256), Image.NEAREST).save(sys.argv[1].replace(".png", "-preview.png"))
