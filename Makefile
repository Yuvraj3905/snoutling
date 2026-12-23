CFLAGS = -O2 -Wall -Wextra -Wno-missing-field-initializers -std=gnu11 $(shell pkg-config --cflags xft)
LDLIBS = -lEGL -lGLESv2 -lX11 -lXext -lXrandr -lXft -lm

all: rottie

rottie: rottie.c
	$(CC) $(CFLAGS) -s -o $@ rottie.c $(LDLIBS)

UV = uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas --with scikit-image
pets: assets
	$(UV) bake.py rottweiler
	$(UV) bake.py maine-coon
	$(UV) bake.py grumbo

assets:
	mkdir -p assets
	curl -fL -o assets/rottweiler-dog.glb https://mint.gg/free-3d-models/download/rottweiler-dog.glb
	curl -fL -o assets/labrador-retriever-rigged.glb https://grab3d.com/dl/labrador-retriever-rigged/labrador-retriever-rigged.glb
	curl -fL -o assets/maine-coon-cat-rigged.glb https://grab3d.com/dl/maine-coon-cat-rigged/maine-coon-cat-rigged.glb

check: all
	./rottie --selftest

EXT = $(HOME)/.local/share/gnome-shell/extensions/rottie@desktop-pet

install: all
	install -Dm755 -t $(EXT) rottie
	install -Dm644 -t $(EXT)/pets pets/*.pet
	install -Dm644 -t $(EXT) extension/metadata.json extension/extension.js extension/paw-symbolic.svg

.PHONY: all check install pets
