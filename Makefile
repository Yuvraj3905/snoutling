CFLAGS = -O2 -Wall -Wextra -Wno-missing-field-initializers -std=gnu11 $(shell pkg-config --cflags xft)
LDLIBS = -lEGL -lGLESv2 -lX11 -lXext -lXrandr -lXft -lm

all: rottie

rottie: rottie.c x11.c remind.c
	$(CC) $(CFLAGS) -s -o $@ rottie.c $(LDLIBS)

UV = uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas --with scikit-image
pets: assets
	$(UV) bake.py
	$(UV) yuvraj.py
	$(UV) vesper.py

assets:
	mkdir -p assets
	curl -fL -o assets/rottweiler-dog.glb https://mint.gg/free-3d-models/download/rottweiler-dog.glb
	for m in labrador-retriever maine-coon-cat arctic-wolf snow-leopard golden-retriever jaguar river-otter dachshund; do \
	  curl -fL -o assets/$$m-rigged.glb https://grab3d.com/dl/$$m-rigged/$$m-rigged.glb || exit 1; done

JOBS = $(shell nproc)
check: all
	ls pets | sed -n 's/\.pet$$//p' | xargs -P $(JOBS) -n 1 ./rottie --selftest --pet

# the same self-test, stopping at any memory error or undefined behavior
check-memory:
	$(CC) $(CFLAGS) -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -o rottie-asan rottie.c $(LDLIBS)
	ls pets | sed -n 's/\.pet$$//p' | xargs -P $(JOBS) -n 1 ./rottie-asan --selftest --pet

# real pointer, private screen, every pet; needs xdotool, x11-utils, and Xvfb or Xephyr
check-live: all
	python3 tests/linux.py

# Windows build. Default: MinGW on Windows. From Linux: make windows WINCC='uv run --with ziglang python -m ziglang cc -target x86_64-windows-gnu' WINDRES='uv run --with ziglang python -m ziglang rc win.rc win.res'
WINCC = gcc
WINDRES = windres win.rc -O coff -o win.res

windows: rottie.c win.c remind.c win_gl.h win.rc
	$(WINDRES)
	$(WINCC) -O2 -Wall -Wextra -Wno-missing-field-initializers -Wno-cast-function-type -std=gnu11 -UNDEBUG -s -static -Wl,--subsystem,windows -o snoutling.exe rottie.c win.res -lopengl32 -lgdi32 -ldwmapi -lshell32 -ladvapi32 -lwinmm

EXT = $(HOME)/.local/share/gnome-shell/extensions/rottie@desktop-pet

install: all
	install -Dm755 -t $(EXT) rottie
	install -Dm644 -t $(EXT)/pets pets/*.pet pets/*.wav pets/categories.txt
	install -Dm644 -t $(EXT) extension/metadata.json extension/extension.js extension/paw-symbolic.svg

# Downloads for other people, in dist/. Built inside Ubuntu 22.04 so they also run on older systems.
VERSION = 1.3.0

package: all
	packaging/linux.sh $(VERSION)

package-docker:
	docker run --rm -v "$(CURDIR)":/src:ro -v "$(CURDIR)/dist":/out ubuntu:22.04 sh -ec 'cp -r /src /b; cd /b; rm -rf dist rottie assets; export DEBIAN_FRONTEND=noninteractive; \
	  apt-get update -q > /dev/null; apt-get install -yq --no-install-recommends build-essential pkg-config libx11-dev libxext-dev libxrandr-dev libxft-dev libegl-dev libgles-dev > /dev/null; \
	  make package; cp dist/* /out/; chown -R $(shell id -u):$(shell id -g) /out'

package-windows: windows
	mkdir -p dist/windows/snoutling
	cp -r snoutling.exe pets LICENSE dist/windows/snoutling/
	cp packaging/README-windows.txt dist/windows/snoutling/README.txt

.PHONY: all check check-memory check-live install pets windows package package-docker package-windows
