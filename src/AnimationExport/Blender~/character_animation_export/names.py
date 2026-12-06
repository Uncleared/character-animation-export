"""Write each character's own object names into its FBX without renaming Blender objects."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import re

from io_scene_fbx import export_fbx_bin as native, parse_fbx

_SUFFIX = re.compile(r'\.\d{3,}$')


def _collection_label(obj):
    for collection in obj.users_collection:
        name = base_name(collection.name)
        if name not in ('Collection', 'Scene Collection'):
            return name
    return ''


def character_label(rig):
    """Who this rig is, from its model file or else its collection; '' when neither says."""
    source = rig.override_library.reference if rig.override_library else rig
    if source and source.library:
        return Path(source.library.filepath.replace('\\', '/')).stem
    return _collection_label(rig)


def display_name(rig):
    label = character_label(rig)
    return f'{label} ({rig.name})' if label else rig.name


def base_name(name):
    return _SUFFIX.sub('', name)


def plan(included, rig, all_objects, previous):
    """Return ({object: exported name} for changed objects only, warnings).

    A numbered suffix is removed only with evidence that Blender added it: some
    models really are named Armature.001 or BeerCan.001 and Unity binds to that.
    """
    members = set(included)
    outside = {obj.name for obj in all_objects if obj not in members}
    family = Counter(base_name(obj.name) for obj in included)
    earlier = previous.get('objectNames', {})
    published = set()
    if previous.get('characterName') == rig.name:
        published = {path.rsplit('/', 1)[-1] for row in previous.get('clips', []) for path in row.get('objectPaths', [])}
    model = rig.override_library.reference.library if rig.override_library and rig.override_library.reference else None
    wanted = {}
    for obj in included:
        reference = obj.override_library.reference if obj.override_library else None
        if obj.library:
            wanted[obj] = obj.name
            continue
        base = base_name(obj.name)
        if reference:
            target = reference.name
        elif base != obj.name and family[base] == 1 and (base in outside or earlier.get(obj.name) == base):
            target = base
        else:
            continue
        # Unity already binds to this prop or mesh name, unless the character's model file names it.
        from_model = bool(reference and model and reference.library == model)
        if obj != rig and not from_model and obj.name in published and earlier.get(obj.name) != target:
            continue
        if target != obj.name:
            wanted[obj] = target
    while True:
        counts = Counter(wanted.get(obj, obj.name) for obj in included)
        clashes = [obj for obj, target in wanted.items() if counts[target] > 1]
        if not clashes:
            break
        for obj in clashes:
            del wanted[obj]
    warning = _rig_warning(rig, wanted, family)
    return wanted, [warning] if warning else []


def _rig_warning(rig, wanted, family):
    base = base_name(rig.name)
    reference = rig.override_library.reference if rig.override_library else None
    intended = reference.name if reference else base
    if rig in wanted or intended == rig.name:
        return ''
    if reference or family[base] > 1:
        return f"Kept '{rig.name}': it exports together with another '{intended}', and two can't share the name."
    return f"Kept '{rig.name}': no other '{base}' is in this file. If Unity expects '{base}', rename the rig."


def exported(obj, mapping):
    return mapping.get(obj, obj.name)


@contextmanager
def applied(mapping):
    """Name the native exporter's nodes. Never hold this across a generator yield."""
    if not mapping:
        yield
        return
    original = native.fbx_data_from_scene

    # check_compatibility inspects these parameter names.
    def named(scene, depsgraph, settings):
        data = original(scene, depsgraph, settings)
        for wrapper in data.objects:
            if wrapper._tag == 'OB' and wrapper.bdata in mapping:
                wrapper.name = mapping[wrapper.bdata]
        return data

    native.fbx_data_from_scene = named
    try:
        yield
    finally:
        native.fbx_data_from_scene = original


def verify(path, mapping):
    if not mapping:
        return
    tree, _version = parse_fbx.parse(str(path))
    objects = next(item for item in tree.elems if item.id == b'Objects')
    found = Counter(item.props[1].split(b'\x00\x01')[0].decode('utf-8') for item in objects.elems
                    if item.id == b'Model' and item.props[2] != b'LimbNode')
    missing = sorted(name for name in mapping.values() if not found[name])
    if missing:
        raise ValueError('The FBX is missing expected object names: ' + ', '.join(missing) + '. Previous output was preserved.')
