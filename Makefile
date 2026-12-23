CFLAGS = -O2 -Wall -Wextra -Wno-missing-field-initializers -std=gnu11 $(shell pkg-config --cflags xft)
LDLIBS = -lEGL -lGLESv2 -lX11 -lXext -lXrandr -lXft -lm

all: rottie

rottie: rottie.c x11.c
	$(CC) $(CFLAGS) -s -o $@ rottie.c $(LDLIBS)

UV = uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas
pets: assets
	$(UV) bake.py rottweiler
	$(UV) bake.py maine-coon

assets:
	mkdir -p assets
	curl -fL -o assets/rottweiler-dog.glb https://mint.gg/free-3d-models/download/rottweiler-dog.glb
	curl -fL -o assets/labrador-retriever-rigged.glb https://grab3d.com/dl/labrador-retriever-rigged/labrador-retriever-rigged.glb
	curl -fL -o assets/maine-coon-cat-rigged.glb https://grab3d.com/dl/maine-coon-cat-rigged/maine-coon-cat-rigged.glb

check: all
	./rottie --selftest

# Windows build. Default: MinGW on Windows. From Linux: make windows WINCC='uv run --with ziglang python -m ziglang cc -target x86_64-windows-gnu' WINDRES='uv run --with ziglang python -m ziglang rc win.rc win.res'
WINCC = gcc
WINDRES = windres win.rc -O coff -o win.res

windows: rottie.c win.c win_gl.h win.rc
	$(WINDRES)
	$(WINCC) -O2 -Wall -Wextra -Wno-missing-field-initializers -Wno-cast-function-type -std=gnu11 -UNDEBUG -s -static -Wl,--subsystem,windows -o snoutling.exe rottie.c win.res -lopengl32 -lgdi32 -ldwmapi -lshell32 -ladvapi32

EXT = $(HOME)/.local/share/gnome-shell/extensions/rottie@desktop-pet

install: all
	install -Dm755 -t $(EXT) rottie
	install -Dm644 -t $(EXT)/pets pets/*.pet
	install -Dm644 -t $(EXT) extension/metadata.json extension/extension.js extension/paw-symbolic.svg

.PHONY: all check install pets windows
