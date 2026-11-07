"""The HTML pages ``pyctures run`` serves and ``pyctures build`` writes."""
import base64
import html
import json
import os
import re
from pathlib import Path

WEB = Path(__file__).resolve().parent / "web"
RUNTIME = Path(__file__).resolve().parent / "__init__.py"

# Published path inside the ``pyctures/`` asset folder -> file in the package.
ASSETS = {
    "pyctures.js": WEB / "pyctures.js",
    "pyctures.py": RUNTIME,
    "three/three.module.min.js": WEB / "three" / "three.module.min.js",
    "three/three.core.min.js": WEB / "three" / "three.core.min.js",
    "three/OrbitControls.js": WEB / "three" / "OrbitControls.js",
    "three/LICENSE": WEB / "three" / "LICENSE",
    # Model loading (load_model): pictures.js's three/models.js and the three.js loaders it imports, brought here by
    # scripts/sync_libraries.py. A page loads them only for a scene that names one.
    "three/models.js": WEB / "three" / "models.js",
    "three/GLTFLoader.js": WEB / "three" / "GLTFLoader.js",
    "three/OBJLoader.js": WEB / "three" / "OBJLoader.js",
    "three/STLLoader.js": WEB / "three" / "STLLoader.js",
    "three/BufferGeometryUtils.js": WEB / "three" / "BufferGeometryUtils.js",
    "three/meshopt_decoder.module.js": WEB / "three" / "meshopt_decoder.module.js",
    "three/RoomEnvironment.js": WEB / "three" / "RoomEnvironment.js",
    # Sound (`from synths import *`) and on-screen controls (`from pydials import *`): copies, written
    # elsewhere and brought here by scripts/sync_libraries.py. A page loads them only for a scene that uses them.
    "synths/synths.js": WEB / "synths" / "synths.js",
    "synths/synths_core.wasm": WEB / "synths" / "synths_core.wasm",
    "synths/synths-worklet.js": WEB / "synths" / "synths-worklet.js",
    "synths/synths-midi.js": WEB / "synths" / "synths-midi.js",     # MIDI: fetched only by a scene that uses it
    "synths/synths.py": WEB / "synths" / "synths.py",
    "synths/LICENSE": WEB / "synths" / "LICENSE",
    "dials/dials.js": WEB / "dials" / "dials.js",
    "dials/pydials.py": WEB / "dials" / "pydials.py",
    "dials/LICENSE": WEB / "dials" / "LICENSE",
    # Scenes (`class Title(Scene)`): Pyctures' own, loaded only for a file that names a scene.
    "scenes/scenes.js": WEB / "scenes" / "scenes.js",
    "scenes/pyscenes.py": WEB / "scenes" / "pyscenes.py",
    # A scene run one frame at a time for a recorder: loaded only by mount(el, { stepped }).
    "stepped/stepped.js": WEB / "stepped" / "stepped.js",
    # Sheet music (`from pynotation import *`): a copy, loaded only for a scene that imports it.
    "notation/notation.js": WEB / "notation" / "notation.js",
    "notation/pynotation.py": WEB / "notation" / "pynotation.py",
    "notation/LICENSE": WEB / "notation" / "LICENSE",
    "notation/LICENSE-GLYPHS": WEB / "notation" / "LICENSE-GLYPHS",
    # Effects (`from pyvisualfx import *`): a copy, loaded only for a scene that imports it.
    "visualfx/visualfx.js": WEB / "visualfx" / "visualfx.js",
    "visualfx/pyvisualfx.py": WEB / "visualfx" / "pyvisualfx.py",
    "visualfx/LICENSE": WEB / "visualfx" / "LICENSE",
    # The sound button (`sound_button()`): Pyctures' own, loaded only for a file that names it.
    "manners/manners.js": WEB / "manners" / "manners.js",
    "manners/pymanners.py": WEB / "manners" / "pymanners.py",
    # say(): the computer talks. say.js is pictures.js's own, brought here by scripts/sync_libraries.py; loaded only for a file that calls it.
    "voice/say.js": WEB / "voice" / "say.js",
    "voice/pysay.py": WEB / "voice" / "pysay.py",
    # Kinetic text (word_slam() and the rest): kinetic.js is pictures.js's own, brought here by scripts/sync_libraries.py; loaded only for a file that names one.
    "kinetic/kinetic.js": WEB / "kinetic" / "kinetic.js",
    "kinetic/pykinetic.py": WEB / "kinetic" / "pykinetic.py",
    # The code-along (code_along()): codealong.js is pictures.js's own, brought here by scripts/sync_libraries.py; loaded only for a file that names it (with the kinetic text it takes its look from).
    "codealong/codealong.js": WEB / "codealong" / "codealong.js",
    "codealong/pycodealong.py": WEB / "codealong" / "pycodealong.py",
}

# The libraries a scene asks for by importing them: the name it imports -> (its folder, the page's half,
# the Python half). The browser half has the same table (pyctures.js, LIBRARIES).
LIBRARIES = {
    "synths": ("synths", "synths.js", "synths.py"),
    "pydials": ("dials", "dials.js", "pydials.py"),
    "pyscenes": ("scenes", "scenes.js", "pyscenes.py"),
    "pynotation": ("notation", "notation.js", "pynotation.py"),
    "pyvisualfx": ("visualfx", "visualfx.js", "pyvisualfx.py"),
    "pymanners": ("manners", "manners.js", "pymanners.py"),
    "pysay": ("voice", "say.js", "pysay.py"),
    "pykinetic": ("kinetic", "kinetic.js", "pykinetic.py"),
    "pycodealong": ("codealong", "codealong.js", "pycodealong.py"),
}

# Scenes are not imported: a file that names one is given them (the same words as pyctures.js and the Python half).
USES_SCENES = re.compile(r"(?:^|[^.\w])(?:Scene\b|(?:scene|go|next_scene|config|section)[ \t]*\()", re.M)

# Nor is the sound button: a file that names sound_button, sound_is_on or ask_about_sound is given it.
USES_MANNERS = re.compile(r"sound_button|sound_is_on|ask_about_sound")

# Nor is say(): a file that calls it, or speaking(), voice_level() or mouth(), is given the voice.
USES_SAY = re.compile(r"(?:^|[^.\w])(?:say|say_at|voices|speaker|speaking|voice_level|voice_shape|mouth)[ \t]*\(", re.M)

# Nor is kinetic text: a file that names one of its functions (or house_style) is given it.
USES_KINETIC = re.compile(r"(?:^|[^.\w])(?:word_slam|letter_wave|letter_bounce|typewriter_text|glitch_text|mask_reveal|scale_pop|ticker_text|count_up|highlight_sweep|kinetic_\w+|code_along\w*|house_style|seeded_random)\b", re.M)

# Nor is the code-along: a file that names code_along or code_along_stage_at is given it (and, for its look, the kinetic text: USES_KINETIC has it too).
USES_CODEALONG = re.compile(r"(?:^|[^.\w])code_along\w*", re.M)


def uses_library(source, name):
    """Whether a scene imports a library (the same test the browser half makes)."""
    if name == "pyscenes":
        return USES_SCENES.search(source) is not None
    if name == "pymanners":
        return USES_MANNERS.search(source) is not None
    if name == "pysay":
        return USES_SAY.search(source) is not None
    if name == "pykinetic":
        return USES_KINETIC.search(source) is not None
    if name == "pycodealong":
        return USES_CODEALONG.search(source) is not None
    # (A scene with sheet music has the sound too: its music is played through it, and lit by its clock.)
    names = "synths|pynotation" if name == "synths" else name
    return re.search(r"^[ \t]*(?:from|import)[ \t]+(?:%s)\b" % names, source, re.M) is not None


def scene_page(title, src, script, server=False, output="console", files=()):
    """A page that is one scene, filling the window."""
    attrs = ' data-pyctures-src="%s" data-pyctures-fullpage' % html.escape(src)
    if output == "panel":
        attrs += ' data-pyctures-output="panel"'
    if files:
        attrs += ' data-pyctures-files="%s"' % html.escape(",".join(files))
    meta = '<meta name="pyctures-server" content="ws">\n' if server else ""
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{meta}<title>{title}</title>
<style>
html,body{{margin:0;height:100%;overflow:hidden;background:#0b0b0f}}
#scene{{position:fixed;inset:0}}
</style>
</head>
<body>
<div id="scene"{attrs}></div>
<script type="module" src="{script}"></script>
</body>
</html>
""".format(meta=meta, title=html.escape(title), attrs=attrs, script=html.escape(script))


def _json_for_html(value):
    """JSON that is safe inside a <script> element."""
    return (json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _script_for_html(js):
    """JavaScript source that is safe inside a <script> element."""
    return js.replace("</script", "<\\/script").replace("<!--", "<\\!--")


def library_for_page(name):
    """One library as a single-file page carries it: the page's half, the Python half, and for sound the engine."""
    folder, js, py = LIBRARIES[name]
    packed = {
        "js": ASSETS["%s/%s" % (folder, js)].read_text(encoding="utf-8"),
        "py": ASSETS["%s/%s" % (folder, py)].read_text(encoding="utf-8"),
    }
    engine = ASSETS.get("%s/%s_core.wasm" % (folder, folder))
    if engine is not None:
        packed["wasm"] = base64.b64encode(engine.read_bytes()).decode("ascii")
    return packed


def single_page(title, name, source, files=None, three=False, libraries=()):
    """One self-contained HTML file: the scene, the Python half, the browser
    half (whose worker it carries inside), and three.js only when the scene
    uses it, and sound and dials only when it imports them (``libraries``:
    names from LIBRARIES). Python itself (Pyodide) still loads from its CDN.

    ``files``: {path: bytes} the scene opens or imports, and the images it
    loads by a relative path (the browser half points those loads at the
    packed copy).
    """
    files = files or {}
    data = {
        "runtime": RUNTIME.read_text(encoding="utf-8"),
        "sources": {name: source},
        "files": {k: base64.b64encode(v).decode("ascii") for k, v in files.items()},
    }
    if three:
        data["three"] = {
            "core": (WEB / "three" / "three.core.min.js").read_text(encoding="utf-8"),
            "module": (WEB / "three" / "three.module.min.js").read_text(encoding="utf-8"),
            "orbit": (WEB / "three" / "OrbitControls.js").read_text(encoding="utf-8"),
        }
    for library in libraries:
        data[LIBRARIES[library][0]] = library_for_page(library)
    # MIDI's own file goes in only with a scene that uses MIDI (a folder has it beside synths.js, fetched on first use).
    texts = [source] + [v.decode("utf-8", "replace") for k, v in files.items() if k.endswith(".py")]
    if "synths" in libraries and any(re.search(r"midi", t, re.I) for t in texts):
        data["synths"]["midi"] = ASSETS["synths/synths-midi.js"].read_text(encoding="utf-8")
    attrs = ' data-pyctures-src="%s" data-pyctures-fullpage' % html.escape(name)
    if files:
        attrs += ' data-pyctures-files="%s"' % html.escape(",".join(files))
    licence = ("<!-- Made with Pyctures (MIT). Includes three.js (MIT, three.js authors). "
               "Loads Pyodide (MPL 2.0) from its CDN. -->\n" if three else
               "<!-- Made with Pyctures (MIT). Loads Pyodide (MPL 2.0) from its CDN. -->\n")
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
{licence}<style>
html,body{{margin:0;height:100%;overflow:hidden;background:#0b0b0f}}
#scene{{position:fixed;inset:0}}
</style>
</head>
<body>
<div id="scene"{attrs}></div>
<script type="application/json" id="pyctures-inline">{data}</script>
<script type="module">
{script}
</script>
</body>
</html>
""".format(title=html.escape(title), licence=licence, attrs=attrs, data=_json_for_html(data),
           script=_script_for_html((WEB / "pyctures.js").read_text(encoding="utf-8")))


# A relative path to an image: no scheme, not absolute, an image extension.
# The browser half (pyctures.js, IMAGE_PATH) makes the same test.
IMAGE_PATH = re.compile(r"^(?![a-z][a-z0-9+.-]*:|/)(?:\./)?[^\s\"'<>?#]+\.(png|jpe?g|gif|webp|svg|bmp|avif)$",
                        re.I)
_LITERAL = re.compile(r"""(['"])((?:\\.|(?!\1)[^\\\n])*)\1""")


def is_relative_image_path(s):
    return len(s) < 300 and IMAGE_PATH.match(s) is not None


def image_paths_in_source(source):
    """Relative image paths named by string literals in a scene, as written
    (``"./a.png"`` stays ``./a.png``). Paths built at run time cannot be seen."""
    found = []
    for m in _LITERAL.finditer(source):
        if is_relative_image_path(m.group(2)) and m.group(2) not in found:
            found.append(m.group(2))
    return found


# A relative path to a sound file: what load_sample("sounds/kick.wav") and play_song("tune.mod") name.
SOUND_PATH = re.compile(r"^(?![a-z][a-z0-9+.-]*:|/)(?:\./)?[^\s\"'<>?#]+\.(wav|mp3|ogg|oga|m4a|aac|flac|mod|xm)$", re.I)


def sound_paths_in_source(source):
    """Relative sound file paths named by string literals in a scene, as written."""
    found = []
    for m in _LITERAL.finditer(source):
        if len(m.group(2)) < 300 and SOUND_PATH.match(m.group(2)) and m.group(2) not in found:
            found.append(m.group(2))
    return found


def packed_key(path):
    """The key an image is packed under: as written, without a leading ``./``."""
    return re.sub(r"^(\./)+", "", path)


def uses_three(source):
    """Whether a scene uses three.js (the same test the browser half makes)."""
    return re.search(r"\bTHREE\b|\baddons\b|\bload_model\b|\bloadModel\b", source) is not None


def scene_list_page(title, scenes):
    """A plain list of the scenes in a folder: (link, name) pairs."""
    items = "\n".join('<li><a href="%s">%s</a></li>' % (html.escape(link), html.escape(name))
                      for link, name in scenes)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{font:16px/1.6 system-ui,sans-serif;margin:0;padding:24px 16px;background:#0b0b0f;color:#e5e7eb}}
main{{max-width:640px;margin:0 auto}} a{{color:#7cc4ff}}
</style>
</head>
<body><main>
<h1>{title}</h1>
<ul>
{items}
</ul>
</main></body>
</html>
""".format(title=html.escape(title), items=items or "<li>No .py files here.</li>")


def inject_server_meta(text):
    """Mark a page served by ``pyctures run`` so its scenes use your Python."""
    tag = '<meta name="pyctures-server" content="ws">'
    low = text.lower()
    i = low.find("<head>")
    if i >= 0:
        return text[:i + 6] + "\n" + tag + text[i + 6:]
    return tag + "\n" + text


SKIP_DIRS = {".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".mypy_cache",
             ".pytest_cache", ".idea", ".vscode"}


def walk(root):
    """Every file under root, skipping hidden folders and environments."""
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for f in files:
            if not f.startswith("."):
                yield Path(folder) / f
