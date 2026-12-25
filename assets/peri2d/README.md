# Peri, drawn from scratch

Ten pictures of Peri and the frames that bring them to life, made by code. No picture is loaded and no image model is used. The app and the web still use the art in [`assets/peri`](../peri/README.md); nothing there has been changed.

| Picture | When |
|---|---|
| `peri_hello` | Greeting, with an open hand (new: the other nine are the app's moods) |
| `peri_calm` | Nothing going on |
| `peri_listening` | Microphone open |
| `peri_thinking` | Waiting for the second opinion |
| `peri_worried` | Doubtful message |
| `peri_protective` | Scam |
| `peri_calling` | Calling family |
| `peri_waiting` | Waiting for a guardian's approval |
| `peri_happy` | Approved, "I'm fine" |
| `peri_sleeping` | Night, nothing going on |

- `art/`: the ten pictures, 1600 px, WebP with transparency.
- `frames/`: the same poses at 1024 px, the size of the app's drawables, with their frames under the names the app uses: `_blinkhalf`, `_blink`, `_wink`, `_talk`, `_talkwide`, `_talko`, `_glanceleft` and `_glanceright`. Asleep she only has the three mouths. Two are new: `_joy` (laughing eyes) for hello, calm and happy, and `_smile` (mouth closed) for hello and happy, who rest with it open.

They do not cover everything the app shows: gestures, steps, outfits, scenes and the other illustrations exist only in `assets/peri`.

## How it works

[`studio.py`](studio.py) is a small illustration studio. A page keeps, for every pixel, how far the clay stands out, which way it faces and its colour. Pieces are laid on it one by one, rolled, cut or pressed, and at the end the whole page is lit once: a large softbox up and to the right (as in nearly all the existing pictures of her), light bounced off the table, soft shadows between the pieces and a little light passing through the clay.

[`peri.py`](peri.py) is the character: her pear shape, the patches of green, thumb presses, nicks and folds, the face, hands with fingers, the things she holds and the ten poses. Everything is measured on a 900 x 900 page, so a pose reads as a list of points:

```python
def calm(pg, face):
    legs(pg), head(pg, face), rest_left(pg), rest_right(pg)
```

## Painting them again

```bash
pip install numpy scipy numba pillow
cd assets/peri2d
python peri.py -s 900 -f 1                  # a quick look at every pose, in out/
python peri.py calm worried_blink --webp    # some of them, final quality
```

`-s` is the size in pixels, `-f` the samples per pixel side (1 for a look, 2 for final) and `-o` the folder. The randomness is seeded, so the same code always paints the same picture and the clay does not flicker between frames.

- A new pose: write a function like `calm` and add it to `MOODS`.
- A new expression: `GROOVES` (closed mouths), `HOLES` (open ones) and `eyes()`; add it to `FRAMES`.
- Colours: the block at the top of `peri.py`.
- The light: `KEY` and `studio_light` in `studio.py`.
