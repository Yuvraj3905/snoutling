import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Ornament, PopupMenuItem} from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {QuickMenuToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';

const TITLE = 'Desktop Pet';
const DEFAULT_PET = 'rottweiler';
const config = name => GLib.build_filenamev([GLib.get_user_config_dir(), name]);
// Present while the pet is switched off, so the choice survives a logout.
const OFF = config('rottie-off');
const CHOICE = config('rottie-pet');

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
        this._toggle = new QuickMenuToggle({title: TITLE, gicon});
        this._toggle.connect('clicked', () => this._set(!this._toggle.checked));
        this._toggle.menu.setHeader(gicon, TITLE);
        this._toggle.menu.connect('open-state-changed', (_menu, open) => open && this._refresh());
        this._refresh();
        this._indicator = new Indicator(gicon);
        // The paw always shows, so the switch is easy to find; dimmed means off.
        const dim = () => (this._indicator.icon.opacity = this._toggle.checked ? 255 : 110);
        this._toggle.connect('notify::checked', dim);
        dim();
        this._indicator.quickSettingsItems.push(this._toggle);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
        if (!GLib.file_test(OFF, GLib.FileTest.EXISTS))
            this._start();
    }

    // Also runs when the screen locks; the saved choices are left alone.
    disable() {
        this._stop();
        this._toggle.destroy();
        this._indicator.destroy();
        this._toggle = this._indicator = null;
    }

    _pets() {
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

    // The saved pet if it is installed, else the default; null when no pet files exist.
    _current(pets) {
        let saved = '';
        try {
            saved = new TextDecoder().decode(GLib.file_get_contents(CHOICE)[1]).trim();
        } catch {
            // nothing chosen yet
        }
        return [saved, DEFAULT_PET].find(p => pets.includes(p)) ?? pets[0] ?? null;
    }

    _refresh() {
        const pets = this._pets(), current = this._current(pets);
        this._toggle.menuEnabled = pets.length > 0;
        this._toggle.subtitle = current && label(current);
        this._toggle.menu.removeAll();
        for (const pet of pets) {
            const item = new PopupMenuItem(label(pet));
            item.setOrnament(pet === current ? Ornament.CHECK : Ornament.NONE);
            item.connect('activate', () => {
                GLib.file_set_contents(CHOICE, pet);
                this._stop();
                this._set(true);
            });
            this._toggle.menu.addMenuItem(item);
        }
    }

    _set(on) {
        if (on) {
            GLib.unlink(OFF);
            this._start();
        } else {
            GLib.file_set_contents(OFF, '');
            this._stop();
        }
    }

    _start() {
        this._refresh();
        const pet = this._current(this._pets());
        let proc;
        try {
            proc = Gio.Subprocess.new([`${this.path}/rottie`, ...pet ? ['--pet', pet] : []], Gio.SubprocessFlags.NONE);
        } catch (e) {
            Main.notifyError('The desktop pet could not start', e.message);
            return;
        }
        this._proc = proc;
        this._toggle.checked = true;
        proc.wait_async(null, () => {
            if (this._proc !== proc)
                return; // stopped by us
            this._proc = null;
            this._toggle.checked = false;
            if (proc.get_if_exited() && proc.get_exit_status() === 0)
                GLib.file_set_contents(OFF, ''); // Quit from the pet's own menu
        });
    }

    _stop() {
        const proc = this._proc;
        this._proc = null;
        proc?.send_signal(15);
        this._toggle.checked = false;
    }
}
