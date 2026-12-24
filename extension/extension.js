import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Mtk from 'gi://Mtk';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Ornament, PopupMenuItem, PopupSubMenuMenuItem} from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {QuickMenuToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';

const TITLE = 'Desktop Pet';
const DEFAULT_PET = 'rottweiler';
const config = name => GLib.build_filenamev([GLib.get_user_config_dir(), name]);
// Present while the pets are switched off, so the choice survives a logout.
const OFF = config('rottie-off');
// The chosen pets, one name per line.
const CHOICE = config('rottie-pet');

// The pets are X11 programs. On Wayland they cannot see the pointer or other windows by themselves, so this tells them.
// GNOME 50 and later have no other session, and may drop the question.
const WAYLAND = Meta.is_wayland_compositor?.() ?? true;
const FEED_MS = 50;
const STANDABLE = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG, Meta.WindowType.UTILITY];

// 'maine-coon' -> 'Maine Coon'
const label = pet => pet.split('-').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');

const Indicator = GObject.registerClass(class RottieIndicator extends SystemIndicator {
    constructor(gicon) {
        super();
        this.icon = this._addIndicator();
        this.icon.gicon = gicon;
    }
});

export default class RottieExtension extends Extension {
    enable() {
        const gicon = Gio.icon_new_for_string(`${this.path}/paw-symbolic.svg`);
        this._running = new Map(); // pet name -> its process
        this._toggle = new QuickMenuToggle({title: TITLE, gicon});
        this._toggle.connect('clicked', () => this._set(!this._toggle.checked));
        this._toggle.menu.setHeader(gicon, TITLE);
        this._toggle.menu.connect('open-state-changed', (_menu, open) => open && this._fillMenu());
        this._indicator = new Indicator(gicon);
        this._fillMenu();
        this._indicator.quickSettingsItems.push(this._toggle);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
        if (!GLib.file_test(OFF, GLib.FileTest.EXISTS))
            this._startAll();
    }

    // Also runs when the screen locks; the saved choices are left alone.
    disable() {
        this._stopAll();
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = null;
        this._toggle.destroy();
        this._indicator.destroy();
        this._toggle = this._indicator = this._running = this._items = this._categories = null;
    }

    _installed() {
        const pets = [];
        try {
            const files = Gio.File.new_for_path(`${this.path}/pets`)
                .enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
            for (let f = files.next_file(null); f; f = files.next_file(null)) {
                if (f.get_name().endsWith('.pet'))
                    pets.push(f.get_name().slice(0, -4));
            }
        } catch (e) {
            if (!e.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
                logError(e);
        }
        return pets.sort();
    }

    // The installed pets in groups, [title, pets], as listed in pets/categories.txt; unlisted ones come last.
    _groups() {
        const left = new Set(this._installed()), groups = [];
        try {
            const text = new TextDecoder().decode(GLib.file_get_contents(`${this.path}/pets/categories.txt`)[1]);
            for (const line of text.split('\n')) {
                const colon = line.indexOf(':');
                const pets = line.slice(colon + 1).trim().split(/\s+/).filter(p => left.delete(p));
                if (colon > 0 && pets.length)
                    groups.push([line.slice(0, colon).trim(), pets]);
                else
                    pets.forEach(p => left.add(p));
            }
        } catch {
            // no groups: one plain list
        }
        if (left.size)
            groups.push([groups.length ? 'More' : '', [...left].sort()]);
        return groups;
    }

    // The saved pets that are installed, else the default; empty when no pet files exist.
    _chosen() {
        const pets = this._installed();
        let saved = [];
        try {
            saved = new TextDecoder().decode(GLib.file_get_contents(CHOICE)[1]).split('\n').map(l => l.trim());
        } catch {
            // nothing chosen yet
        }
        const chosen = pets.filter(p => saved.includes(p));
        return chosen.length ? chosen : pets.filter((p, i) => p === DEFAULT_PET || (i === 0 && !pets.includes(DEFAULT_PET)));
    }

    _choose(pets) {
        GLib.file_set_contents(CHOICE, `${pets.join('\n')}\n`);
    }

    _fillMenu() {
        this._toggle.menu.removeAll();
        this._items = new Map();
        this._categories = new Map(); // title -> [its row, its pets]
        for (const [title, pets] of this._groups()) {
            // A category opens to show its pets; without categories they are listed directly.
            let menu = this._toggle.menu;
            if (title) {
                const row = new PopupSubMenuMenuItem(title);
                menu.addMenuItem(row);
                this._categories.set(title, [row, pets]);
                menu = row.menu;
            }
            for (const pet of pets) {
                const item = new PopupMenuItem(label(pet));
                // Replacing activate() instead of listening to it keeps the menu open, to tick several.
                item.activate = () => this._tick(pet);
                this._items.set(pet, item);
                menu.addMenuItem(item);
            }
        }
        this._toggle.menuEnabled = this._items.size > 0;
        this._show();
    }

    // Brings switch, paw, subtitle and check marks in line with what is running.
    _show() {
        const on = this._running.size > 0, pets = on ? [...this._running.keys()] : this._chosen();
        this._toggle.checked = on;
        // The paw always shows, so the switch is easy to find; dimmed means off.
        this._indicator.icon.opacity = on ? 255 : 110;
        this._toggle.subtitle = pets.length > 1 ? `${pets.length} pets` : pets.map(label)[0] ?? null;
        for (const [pet, item] of this._items)
            item.setOrnament(this._running.has(pet) ? Ornament.CHECK : Ornament.NONE);
        // A closed category still tells who is out: 'Pets (2)'
        for (const [title, [row, members]] of this._categories) {
            const out = members.filter(p => this._running.has(p)).length;
            row.label.text = out ? `${title} (${out})` : title;
        }
    }

    _tick(pet) {
        if (this._running.has(pet)) {
            this._stop(pet);
            this._left(pet);
        } else {
            GLib.unlink(OFF);
            this._start(pet);
            if (this._running.has(pet))
                this._choose([...this._running.keys()]);
        }
        this._show();
    }

    // One pet was sent away. The last one is remembered, so the switch can bring it back.
    _left(pet) {
        if (!this._running.size)
            GLib.file_set_contents(OFF, '');
        this._choose(this._running.size ? [...this._running.keys()] : [pet]);
    }

    _set(on) {
        if (on) {
            GLib.unlink(OFF);
            this._startAll();
        } else {
            GLib.file_set_contents(OFF, '');
            this._stopAll();
        }
    }

    _startAll() {
        this._chosen().forEach(pet => this._start(pet));
        this._show();
    }

    _start(pet) {
        let proc;
        try {
            proc = Gio.Subprocess.new([`${this.path}/rottie`, '--join', ...WAYLAND ? ['--feed'] : [], '--pet', pet],
                WAYLAND ? Gio.SubprocessFlags.STDIN_PIPE : Gio.SubprocessFlags.NONE);
        } catch (e) {
            Main.notifyError('The desktop pet could not start', e.message);
            return;
        }
        this._running.set(pet, proc);
        if (WAYLAND) {
            proc.told = [];
            this._timer ??= GLib.timeout_add(GLib.PRIORITY_DEFAULT_IDLE, FEED_MS, () => this._feed());
        }
        proc.wait_async(null, () => {
            if (this._running?.get(pet) !== proc)
                return; // stopped by us
            this._running.delete(pet);
            if (proc.get_if_exited() && proc.get_exit_status() === 0)
                this._left(pet); // Quit from the pet's own menu
            this._show();
        });
    }

    // What x11.c reads with --feed: pointer, whether the focused window is full screen, and windows from the top down.
    _feed() {
        if (!this._running?.size) {
            this._timer = null;
            return GLib.SOURCE_REMOVE;
        }
        const [x, y] = global.get_pointer(), space = global.workspace_manager.get_active_workspace();
        const all = global.get_window_actors().map(a => a.meta_window);
        // With scaled screens X11 programs may count in other pixels than the shell; any X11 window can convert.
        const x11 = all.find(w => w?.get_client_type() === Meta.WindowClientType.X11 && w.stage_to_protocol_rect);
        const convert = r => x11?.stage_to_protocol_rect(r) ?? r;
        const pointer = convert(new Mtk.Rectangle({x: Math.round(x), y: Math.round(y), width: 1, height: 1}));
        const windows = all.filter(w => w && STANDABLE.includes(w.get_window_type()) && w.located_on_workspace(space) && w.showing_on_its_workspace())
            .reverse().slice(0, 64).map(w => {
                const r = convert(w.get_frame_rect());
                return [w.get_stable_sequence(), r.x, r.y, r.width, r.height].join();
            });
        const lines = [`c ${pointer.x} ${pointer.y}\n`, `f ${global.display.focus_window?.is_fullscreen() ? 1 : 0}\n`, `w ${windows.join(';')}\n`];
        for (const proc of this._running.values()) {
            const news = lines.filter((line, i) => line !== proc.told[i]);
            if (proc.writing || !news.length)
                continue; // a pet that is slow to read misses a few updates instead of holding up the shell
            proc.told = lines;
            proc.writing = true;
            proc.get_stdin_pipe().write_bytes_async(new GLib.Bytes(new TextEncoder().encode(news.join(''))), GLib.PRIORITY_DEFAULT, null, (pipe, res) => {
                try {
                    pipe.write_bytes_finish(res);
                    proc.writing = false;
                } catch {
                    // the pet is gone; wait_async() tidies up
                }
            });
        }
        return GLib.SOURCE_CONTINUE;
    }

    _stop(pet) {
        const proc = this._running.get(pet);
        this._running.delete(pet);
        proc.send_signal(15);
    }

    _stopAll() {
        [...this._running.keys()].forEach(pet => this._stop(pet));
        this._show();
    }
}
