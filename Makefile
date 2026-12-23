APP_ID     := io.github.niccokunzmann.ChildTimeKeeper
# The old ID: still published for installations from before 0.1.39, and the ID
# of the FlatPark package.
OLD_APP_ID := io.github.childtimekeeper.ChildTimeKeeper
MANIFEST   := packaging/flatpak/$(APP_ID).yml
PREFIX     ?= /usr/local
SYSCONFDIR ?= /etc
APPDIR     := $(PREFIX)/share/child-time-keeper
PYTHON_VER := 3.13
UV         ?= uv
HUGO       ?= hugo

.PHONY: help sync dev run run-dry test lint format flatpak-deps flatpak flatpak-bundle flatpak-run flatpark-payload flatpark-registry \
        site site-serve icons gallery gpg-key install uninstall clean

help:
	@echo "Development (uses uv):"
	@echo "  make sync           create .venv with all dependencies"
	@echo "  make dev            sync and install the pre-commit hooks (once per clone)"
	@echo "  make run            run the app (performs REAL lock/standby/shutdown)"
	@echo "  make run-dry        run with a throw-away config; actions are only logged"
	@echo "  make test           run the unit tests"
	@echo "  make lint           run all pre-commit hooks (ruff check + format) on all files"
	@echo "  make format         format the code and apply safe ruff fixes"
	@echo "Flatpak:"
	@echo "  make flatpak-deps   regenerate packaging/flatpak/python3-deps.json from uv.lock"
	@echo "  make flatpak        build and install the Flatpak for the current user"
	@echo "  make flatpak-bundle build child-time-keeper.flatpak (single-file installer)"
	@echo "  make flatpark-payload  build the tree FlatPark repackages (child-time-keeper-*-flatpark-*.tar.xz)"
	@echo "  make flatpark-registry the folder for registry/$(OLD_APP_ID) in a flatpark/flatpark PR (PAYLOAD_URL=...)"
	@echo "  make site           build the Hugo site into website/public (needs ./repo)"
	@echo "  make site-serve     preview the Hugo site at http://localhost:1313/"
	@echo "  make icons          render the website's favicons from the app icon (rsvg-convert)"
	@echo "  make gallery        screenshots of the app for the website's gallery"
	@echo "  make gpg-key        create a signing key for the Flatpak repository"
	@echo "Native install (alternative to Flatpak, needs root):"
	@echo "  sudo make install   install to $(PREFIX) with a system-wide autostart entry"
	@echo "  sudo make uninstall"

sync:
	$(UV) sync

dev: sync
	uv run pre-commit install
	uv run pre-commit run --hook-stage manual prepare-ai-repository || true

run: sync
	$(UV) run child-time-keeper

run-dry: sync
	CTK_DRY_RUN=1 CTK_NO_AUTOSTART=1 CTK_CONFIG_DIR=$${CTK_CONFIG_DIR:-$$(mktemp -d)} \
		$(UV) run child-time-keeper

test:
	$(UV) run pytest -q

# Screenshots of the app in its stages, for the Gallery page (website/content/gallery/).
gallery: sync
	NOTE="$(NOTE)" SDL_VIDEODRIVER=offscreen $(UV) run python packaging/pages/gallery.py

# ------------------------------------------------------------------ Flatpak

lint:
	uv run pre-commit run --all-files

format:
	uv run ruff check --fix .
	uv run ruff format .

flatpak-deps:
	$(UV) lock
	$(UV) run python tools/gen_flatpak_deps.py

flatpak:
	flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
	flatpak-builder --user --install-deps-from=flathub --force-clean --default-branch=stable \
		--repo=repo --install build-dir $(MANIFEST)

flatpak-bundle: flatpak
	flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
		repo child-time-keeper.flatpak $(APP_ID) stable

flatpark-payload:
	$(UV) run --frozen python tools/flatpark_payload.py

# The folder to submit as registry/$(OLD_APP_ID) in a flatpark/flatpark PR, pinned
# to the tree on the GitHub release of the current version (PAYLOAD_URL can
# point elsewhere, for example file:// to test before the release exists).
FLATPARK_DIR = build-flatpark/registry/$(OLD_APP_ID)
VERSION      = $$(sed -n 's/^__version__ = "\(.*\)"/\1/p' child_time_keeper/__init__.py)
PAYLOAD_URL ?= https://github.com/niccokunzmann/restricted-screen-time/releases/download/v$(VERSION)/child-time-keeper-$(VERSION)-flatpark-x86_64.tar.xz

flatpark-registry:
	rm -rf $(FLATPARK_DIR) && mkdir -p $(FLATPARK_DIR)
	curl -fsSL -o build-flatpark/published.tar.xz "$(PAYLOAD_URL)"
	cp packaging/flatpark/flatpark.yml packaging/flatpark/apply_extra.sh packaging/flatpark/child-time-keeper-wrapper \
		packaging/flatpark/resolve-update.sh $(FLATPARK_DIR)/
	cp packaging/linux/$(APP_ID).svg $(FLATPARK_DIR)/$(OLD_APP_ID).svg
	sed "s/$(APP_ID)/$(OLD_APP_ID)/g" packaging/linux/$(APP_ID).desktop > $(FLATPARK_DIR)/$(OLD_APP_ID).desktop
	sed "s/$(APP_ID)/$(OLD_APP_ID)/g" packaging/linux/$(APP_ID).metainfo.xml > build-flatpark/metainfo.xml
	python3 tools/flatpark_metainfo.py build-flatpark/metainfo.xml $(FLATPARK_DIR)/$(OLD_APP_ID).metainfo.xml
	sed -e "s|@URL@|$(PAYLOAD_URL)|" \
		-e "s|@SHA256@|$$(sha256sum build-flatpark/published.tar.xz | cut -d' ' -f1)|" \
		-e "s|@SIZE@|$$(stat -c %s build-flatpark/published.tar.xz)|" \
		packaging/flatpark/$(OLD_APP_ID).yml > $(FLATPARK_DIR)/$(OLD_APP_ID).yml
	@echo $(FLATPARK_DIR)

flatpak-run:
	flatpak run $(APP_ID)

site:
	python3 packaging/pages/prepare_site.py --repo repo
	$(HUGO) --source website

site-serve:
	python3 packaging/pages/prepare_site.py --repo repo
	$(HUGO) server --source website --baseURL http://localhost:1313/

ICON := packaging/linux/$(APP_ID).svg
icons:
	rsvg-convert -w 32 -h 32 $(ICON) -o website/static/favicon-32.png
	rsvg-convert -w 192 -h 192 $(ICON) -o website/static/favicon-192.png
	# iOS fills transparent areas black and rounds the corners itself.
	rsvg-convert -w 180 -h 180 --background-color='#1b1d24' $(ICON) -o website/static/apple-touch-icon.png

gpg-key:
	@./tools/make_gpg_key.sh

# ------------------------------------------------------------------ native install
# Installs a private Python + venv under $(APPDIR), so it does not depend on the
# distribution's Python. The autostart entry goes to $(SYSCONFDIR)/xdg/autostart,
# which a normal user cannot delete.

install:
	@command -v $(UV) >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/"; exit 1; }
	install -d $(APPDIR)
	UV_PYTHON_INSTALL_DIR=$(APPDIR)/python $(UV) venv --clear --managed-python \
		--python $(PYTHON_VER) $(APPDIR)/venv
	$(UV) export --frozen --no-dev --no-emit-project --no-hashes --no-header > $(APPDIR)/requirements.txt
	$(UV) pip install --python $(APPDIR)/venv/bin/python -r $(APPDIR)/requirements.txt
	rm -rf $(APPDIR)/child_time_keeper
	cp -r child_time_keeper $(APPDIR)/
	find $(APPDIR)/child_time_keeper -name __pycache__ -prune -exec rm -rf {} +
	chmod -R a+rX $(APPDIR)
	install -Dm755 packaging/linux/child-time-keeper.sh $(PREFIX)/bin/child-time-keeper
	rm -f $(PREFIX)/share/applications/$(OLD_APP_ID).desktop \
		$(PREFIX)/share/icons/hicolor/scalable/apps/$(OLD_APP_ID).svg \
		$(SYSCONFDIR)/xdg/autostart/$(OLD_APP_ID).desktop
	install -Dm644 packaging/linux/$(APP_ID).desktop -t $(PREFIX)/share/applications
	install -Dm644 packaging/linux/$(APP_ID).svg -t $(PREFIX)/share/icons/hicolor/scalable/apps
	install -Dm644 packaging/linux/$(APP_ID).desktop $(SYSCONFDIR)/xdg/autostart/$(APP_ID).desktop
	sed -i 's|^Exec=.*|Exec=$(PREFIX)/bin/child-time-keeper|' \
		$(SYSCONFDIR)/xdg/autostart/$(APP_ID).desktop $(PREFIX)/share/applications/$(APP_ID).desktop
	@echo "Installed. Recording voice messages needs PortAudio (e.g. apt install libportaudio2)."

uninstall:
	rm -rf $(APPDIR)
	rm -f $(PREFIX)/bin/child-time-keeper \
		$(PREFIX)/share/applications/$(APP_ID).desktop \
		$(PREFIX)/share/icons/hicolor/scalable/apps/$(APP_ID).svg \
		$(SYSCONFDIR)/xdg/autostart/$(APP_ID).desktop \
		$(PREFIX)/share/applications/$(OLD_APP_ID).desktop \
		$(PREFIX)/share/icons/hicolor/scalable/apps/$(OLD_APP_ID).svg \
		$(SYSCONFDIR)/xdg/autostart/$(OLD_APP_ID).desktop

clean:
	rm -rf build-dir .flatpak-builder repo dist build child-time-keeper.flatpak \
		website/public website/generated
