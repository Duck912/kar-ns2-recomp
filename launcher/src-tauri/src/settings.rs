// SPDX-License-Identifier: GPL-3.0-or-later
//! Reads and edits the runtime's ini files in the run folder: nxrt.ini (the settings of the Kirby Air Riders recomp runtime) and
//! controls.ini (the play-mode file the game writes on its first start). The key schema lives in the frontend; this side moves
//! `section.key` values in and out with the careful line editor in ini.rs, so comments and unknown keys survive.

use crate::ini::Ini;
use crate::setup::Paths;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

pub const GAME_INI: &str = "nxrt.ini";
pub const CONTROLS_INI: &str = "controls.ini";

#[derive(Serialize)]
pub struct SettingsDump {
    pub game_dir: String,
    pub game_exists: bool,
    pub controls_exists: bool,
    pub game: HashMap<String, String>,
    pub controls: HashMap<String, String>,
}

#[derive(Deserialize)]
pub struct Edit {
    /// "game" (nxrt.ini) or "controls" (controls.ini)
    pub file: String,
    pub section: String,
    pub key: String,
    pub value: String,
}

fn load(path: &Path) -> Option<Ini> {
    let bytes = fs::read(path).ok()?;
    Some(Ini::parse(&String::from_utf8_lossy(&bytes)))
}

fn map_of(ini: &Option<Ini>) -> HashMap<String, String> {
    ini.as_ref().map(|i| i.all().into_iter().collect()).unwrap_or_default()
}

fn file_for(dir: &Path, which: &str) -> Result<PathBuf, String> {
    match which {
        "game" => Ok(dir.join(GAME_INI)),
        "controls" => Ok(dir.join(CONTROLS_INI)),
        other => Err(format!("unknown settings file '{other}'")),
    }
}

pub fn read(dir: &Path) -> SettingsDump {
    let game = load(&dir.join(GAME_INI));
    let controls = load(&dir.join(CONTROLS_INI));
    SettingsDump {
        game_dir: crate::dump::fwd(dir),
        game_exists: game.is_some(),
        controls_exists: controls.is_some(),
        game: map_of(&game),
        controls: map_of(&controls),
    }
}

pub fn write_atomic(path: &Path, text: &str) -> Result<(), String> {
    if let Some(d) = path.parent() {
        fs::create_dir_all(d).map_err(|e| format!("cannot create {}: {}", d.display(), e))?;
    }
    let tmp = PathBuf::from(format!("{}.tmp", path.display()));
    fs::write(&tmp, text).map_err(|e| format!("cannot write {}: {}", tmp.display(), e))?;
    fs::rename(&tmp, path).map_err(|e| {
        let _ = fs::remove_file(&tmp);
        format!("cannot replace {}: {}", path.display(), e)
    })
}

/// Applies edits grouped per file. controls.ini is never created here: the game writes it with its factory bindings on first run.
pub fn apply(dir: &Path, edits: &[Edit]) -> Result<(), String> {
    for which in ["game", "controls"] {
        let mine: Vec<&Edit> = edits.iter().filter(|e| e.file == which).collect();
        if mine.is_empty() {
            continue;
        }
        let path = file_for(dir, which)?;
        let mut ini = match load(&path) {
            Some(i) => i,
            None if which == "game" => Ini::empty(),
            None => return Err(format!("{CONTROLS_INI} does not exist yet. Start the game once so it creates it.")),
        };
        for e in mine {
            ini.set(&e.section, &e.key, &e.value);
            // "Resolution" also has to size the window. [am] resolution is only what the console reports to the game
            // (am.cpp), while the window is created before any settings file is read, from [gfx] window_width/height
            // (xc2_boot.cpp). Measured 2026-11-18: with [am] alone the window stayed 1280x720.
            if which == "game" && e.section == "am" && e.key == "resolution" {
                let v = e.value.trim();
                let (w, h) = match v.split_once(['x', 'X']) {
                    Some((w, h)) => (w.trim().parse::<u32>().ok(), h.trim().parse::<u32>().ok()),
                    None => (None, None),
                };
                match (w, h) {
                    (Some(w), Some(h)) if w >= 320 && h >= 240 => {
                        ini.set("gfx", "window_width", &w.to_string());
                        ini.set("gfx", "window_height", &h.to_string());
                    }
                    _ => {
                        // Empty (auto) or unparsable: 0 means "the display's own size" to the runtime (xc2_boot.cpp),
                        // which is what the picture wants: the game composes at 2160p docked whatever the window is, so a
                        // fixed 1280x720 window here presented that composite at 720p (HANDOVER 220).
                        ini.set("gfx", "window_width", "0");
                        ini.set("gfx", "window_height", "0");
                    }
                }
            }
        }
        write_atomic(&path, &ini.to_text())?;
    }
    Ok(())
}

/// The ini values setup owns: where the game code, the romfs, the dumped add-on content, the mods, the shader cache and the texture
/// cache are. With no dlc/ in the dump, [aoc] dir is empty: no add-on content.
fn owned(p: &Paths) -> Vec<(&'static str, &'static str, String)> {
    vec![
        ("fs", "exefs", crate::dump::game_path(&p.plain_exefs())),
        ("fs", "main", String::new()),
        ("fs", "romfs", crate::dump::game_path(&p.romfs)),
        ("fs", "mods", crate::dump::game_path(&p.mods())),
        ("aoc", "dir", p.dlc.as_deref().map(crate::dump::game_path).unwrap_or_default()),
        ("nvn", "shader_cache", crate::dump::game_path(&p.spirv())),
        ("nvn", "bc7_cache", crate::dump::game_path(&p.bc7())),
    ]
}

pub fn play_paths_ok(dir: &Path, p: &Paths) -> bool {
    let Some(ini) = load(&dir.join(GAME_INI)) else { return false };
    owned(p).iter().all(|(s, k, v)| ini.get(s, k).unwrap_or_default().replace('\\', "/") == *v)
}

/// The shipped language tables (`locales\*.ini`), from the package next to the launcher or from the checkout.
fn locale_sources(p: &Paths) -> Vec<PathBuf> {
    let mut out = Vec::new();
    if let Some(tools) = &p.package {
        if let Some(root) = tools.parent() {
            out.push(root.join("locales"));
        }
    }
    out.push(p.repo.join("locales"));
    out
}

/// Copies the language tables the package ships into the run folder, where fefw_rt.dll reads them (`locales\<lang>.ini` next to
/// the DLL). A table already there is left alone: it may be the player's own translation of that language. Only `.ini` files are
/// copied, and only the ones the run folder does not have yet.
pub fn install_locales(dir: &Path, p: &Paths) {
    let target = dir.join("locales");
    for src in locale_sources(p) {
        let Ok(rd) = fs::read_dir(&src) else { continue };
        for e in rd.flatten() {
            let from = e.path();
            let is_ini = from.extension().and_then(|x| x.to_str()).is_some_and(|x| x.eq_ignore_ascii_case("ini"));
            if !is_ini || !from.is_file() {
                continue;
            }
            let Some(name) = from.file_name() else { continue };
            let to = target.join(name);
            if to.exists() {
                continue; // the player's copy, or one this already put there
            }
            let _ = fs::create_dir_all(&target);
            if let Err(e) = fs::copy(&from, &to) {
                eprintln!("[locales] could not copy {} to {}: {e}", from.display(), to.display());
            }
        }
    }
}

/// Kirby's own keys, written whenever one is missing or empty (a value the player or the F1 page set is never changed). They
/// are not only for a new file: the launcher's Options step writes [nvnhle] keys before setup runs, so nxrt.ini already
/// exists when setup gets here.
///   [kar] fps = 60                 above 60 the CPU/GPU frame overlap causes GPU resets for now; the runtime's default is 60 too
///   [nvnhle] upscaler = console    the game's own NDSR network drawn by real DLSS (AMD FSR 3.1 stands in without the files)
///   [nvnhle] vsync = fifo          NVN-HLE's own default would be mailbox
///   [play] capture_mouse = false   Kirby has no mouse controls: the pointer is never locked to the window
const KAR_DEFAULTS: [(&str, &str, &str); 4] =
    [("kar", "fps", "60"), ("nvnhle", "upscaler", "console"), ("nvnhle", "vsync", "fifo"), ("play", "capture_mouse", "false")];

/// The output a fresh install starts at: Automatic, an empty [am] resolution (the runtime takes the display's own height,
/// xc2_boot.cpp kar_resolve_settings), and a window of 0x0 (the display's size, capped at 1440p in windowed mode). A fixed
/// 2560x1440 default zoomed the picture in on 1080p displays.
pub const DEFAULT_RESOLUTION: &str = "";

/// Writes nxrt.ini's paths (kept: every other key, and a save folder the player chose). Used by setup and before every Play.
pub fn ensure_play_paths(dir: &Path, p: &Paths) -> Result<(), String> {
    let path = dir.join(GAME_INI);
    let new = !path.exists();
    let mut ini = load(&path).unwrap_or_else(|| {
        Ini::parse("; nxrt.ini: settings of the Kirby Air Riders recomp runtime. The launcher writes the [fs] and [aoc] paths and the keys the settings page owns; every other line is left as it is.\n")
    });
    let mut changed = new;
    let _ = fs::create_dir_all(p.mods());
    install_locales(dir, p);
    for (s, k, v) in owned(p) {
        if ini.get(s, k).unwrap_or_default().replace('\\', "/") != v {
            ini.set(s, k, &v);
            changed = true;
        }
    }
    if ini.get("fs", "save_dir").unwrap_or_default().trim().is_empty() {
        let _ = fs::create_dir_all(dir.join("save"));
        ini.set("fs", "save_dir", "save"); // relative to the run folder
        changed = true;
    }
    // The game follows the console's language, so this must be a Switch code (or "auto" to follow Windows).
    // Written whenever it is missing; the settings page edits it afterwards.
    if ini.get("system", "language").unwrap_or_default().trim().is_empty() {
        ini.set("system", "language", "auto");
        changed = true;
    }
    // "off" is no longer offered (Kirby's 3D picture needs an upscaling pass; without one it comes out washed out): an install
    // that chose it with an older launcher or F1 page goes back to Console.
    if ini.get("nvnhle", "upscaler").unwrap_or_default().trim().eq_ignore_ascii_case("off") {
        ini.set("nvnhle", "upscaler", "console");
        changed = true;
    }
    for (s, k, v) in KAR_DEFAULTS {
        if ini.get(s, k).unwrap_or_default().trim().is_empty() {
            ini.set(s, k, v);
            changed = true;
        }
    }
    // Automatic output when no output was ever chosen (only an absent key: a size the player picked is kept). The window
    // follows the display too (0x0), as the resolution edit in apply() does for Automatic, unless it already has a size.
    if ini.get("am", "resolution").is_none() {
        ini.set("am", "resolution", DEFAULT_RESOLUTION);
        if ini.get("gfx", "window_width").is_none() && ini.get("gfx", "window_height").is_none() {
            ini.set("gfx", "window_width", "0");
            ini.set("gfx", "window_height", "0");
        }
        changed = true;
    }
    if new {
        // A file nothing else created: docked, and logs next to the executable. The render scale is left to the game's own
        // dynamic choice (F1: Render scale); the runtime renderer's own upscaler, frame pacing and present mode do not reach
        // NVN-HLE and are not written.
        ini.set("log", "path", "nxrt.log");
        ini.set("am", "operation_mode", "docked");
    }
    if changed {
        write_atomic(&path, &ini.to_text())?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("fefw-loc-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    fn paths_with(repo: &Path, game: &Path) -> Paths {
        Paths {
            repo: repo.to_path_buf(),
            exefs: repo.join("exefs"),
            romfs: repo.join("romfs"),
            dlc: None,
            game_dir: game.to_path_buf(),
            package: None,
            no_streamline: false,
        }
    }

    #[test]
    fn the_resolution_edit_also_sizes_the_window() {
        let dir = tmp("res");
        fs::write(dir.join(GAME_INI), "[fs]\nromfs = romfs\n").unwrap();
        let edit = |v: &str| Edit {
            file: "game".into(),
            section: "am".into(),
            key: "resolution".into(),
            value: v.into(),
        };
        apply(&dir, &[edit("1920x1080")]).unwrap();
        let ini = load(&dir.join(GAME_INI)).unwrap();
        // the console reports this to the game, and the window is created at this size before any file is read
        assert_eq!(ini.get("am", "resolution").as_deref(), Some("1920x1080"));
        assert_eq!(ini.get("gfx", "window_width").as_deref(), Some("1920"));
        assert_eq!(ini.get("gfx", "window_height").as_deref(), Some("1080"));

        // empty (auto) hands the window to the runtime's "the display's own size" (0), not to a fixed 720p window
        apply(&dir, &[edit("")]).unwrap();
        let ini = load(&dir.join(GAME_INI)).unwrap();
        assert_eq!(ini.get("gfx", "window_width").as_deref(), Some("0"));
        assert_eq!(ini.get("gfx", "window_height").as_deref(), Some("0"));
    }

    #[test]
    fn install_locales_copies_the_shipped_tables_only_once() {
        let repo = tmp("repo");
        let game = tmp("game");
        fs::create_dir_all(repo.join("locales")).unwrap();
        fs::write(repo.join("locales").join("zh.ini"), "shipped zh").unwrap();
        fs::write(repo.join("locales").join("README.md"), "docs").unwrap();
        let p = paths_with(&repo, &game);

        install_locales(&game, &p);
        assert_eq!(fs::read_to_string(game.join("locales").join("zh.ini")).unwrap(), "shipped zh");
        assert!(!game.join("locales").join("README.md").exists(), "only the tables are copied");

        // the player's own copy is never replaced by a later run
        fs::write(game.join("locales").join("zh.ini"), "the player's own").unwrap();
        install_locales(&game, &p);
        assert_eq!(fs::read_to_string(game.join("locales").join("zh.ini")).unwrap(), "the player's own");
    }

    #[test]
    fn ensure_play_paths_writes_the_kirby_baseline_on_a_new_ini() {
        let repo = tmp("base-repo");
        let game = tmp("base-game");
        let p = paths_with(&repo, &game);
        ensure_play_paths(&game, &p).unwrap();
        let ini = load(&game.join(GAME_INI)).unwrap();
        assert_eq!(ini.get("am", "operation_mode").as_deref(), Some("docked"));
        assert_eq!(ini.get("am", "resolution").as_deref(), Some(""));
        assert_eq!(ini.get("gfx", "window_width").as_deref(), Some("0"));
        assert_eq!(ini.get("gfx", "window_height").as_deref(), Some("0"));
        assert_eq!(ini.get("kar", "fps").as_deref(), Some("60"));
        assert_eq!(ini.get("nvnhle", "upscaler").as_deref(), Some("console"));
        assert_eq!(ini.get("nvnhle", "vsync").as_deref(), Some("fifo"));
        assert_eq!(ini.get("play", "capture_mouse").as_deref(), Some("false"));
        assert_eq!(ini.get("system", "language").as_deref(), Some("auto"));
        // XC2-era keys that do nothing for Kirby on NVN-HLE are no longer written
        assert_eq!(ini.get("xc2", "fps"), None);
        assert_eq!(ini.get("dlss", "frame_gen"), None);
        assert_eq!(ini.get("gfx", "present_mode"), None);
    }

    #[test]
    fn ensure_play_paths_adds_kirby_keys_to_an_existing_ini_without_overriding_choices() {
        let repo = tmp("kar-repo");
        let game = tmp("kar-game");
        let p = paths_with(&repo, &game);
        // what the Options step leaves before setup runs, plus a frame rate the player chose in F1
        fs::write(game.join(GAME_INI), "[nvnhle]\nupscaler = dlss\nvsync = mailbox\n\n[kar]\nfps = 30\n").unwrap();
        ensure_play_paths(&game, &p).unwrap();
        let ini = load(&game.join(GAME_INI)).unwrap();
        assert_eq!(ini.get("nvnhle", "vsync").as_deref(), Some("mailbox"));
        assert_eq!(ini.get("kar", "fps").as_deref(), Some("30"));
        assert_eq!(ini.get("play", "capture_mouse").as_deref(), Some("false"));
        assert_eq!(ini.get("nvnhle", "upscaler").as_deref(), Some("dlss"));
        // no output chosen yet: Automatic, the window with it
        assert_eq!(ini.get("am", "resolution").as_deref(), Some(""));
        assert_eq!(ini.get("gfx", "window_width").as_deref(), Some("0"));

        // a size the player chose is theirs: kept
        fs::write(game.join(GAME_INI), "[am]\nresolution = 1920x1080\n\n[gfx]\nwindow_width = 1920\nwindow_height = 1080\n").unwrap();
        ensure_play_paths(&game, &p).unwrap();
        let ini = load(&game.join(GAME_INI)).unwrap();
        assert_eq!(ini.get("am", "resolution").as_deref(), Some("1920x1080"));
        assert_eq!(ini.get("gfx", "window_width").as_deref(), Some("1920"));
    }

    #[test]
    fn ensure_play_paths_moves_upscaler_off_to_console() {
        let repo = tmp("off-repo");
        let game = tmp("off-game");
        let p = paths_with(&repo, &game);
        fs::write(game.join(GAME_INI), "[nvnhle]
upscaler = Off
vsync = mailbox
").unwrap();
        ensure_play_paths(&game, &p).unwrap();
        let ini = load(&game.join(GAME_INI)).unwrap();
        assert_eq!(ini.get("nvnhle", "upscaler").as_deref(), Some("console"));
        assert_eq!(ini.get("nvnhle", "vsync").as_deref(), Some("mailbox"));
    }
}
