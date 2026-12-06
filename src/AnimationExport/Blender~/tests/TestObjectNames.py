"""Blender background: several characters in one scene export under their own object names."""
import bpy
from collections import Counter
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import character_animation_export as addon
from character_animation_export import core, names
from io_scene_fbx import export_fbx_bin as native, parse_fbx

OUT = Path(tempfile.mkdtemp(prefix='CharacterObjectNames-'))
addon.register()
checks = []


def check(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh(name, parent):
    data = bpy.data.meshes.new(name)
    data.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    obj = link(bpy.data.objects.new(name, data))
    obj.parent = parent
    return obj


def strip(owner, action, track):
    owner.animation_data.action = None
    owner.animation_data.nla_tracks.new().strips.new(track, 1, action)


def character(size, props=('Bottle', 'Bottle')):
    armature = bpy.data.armatures.new('Armature')
    rig = link(bpy.data.objects.new('Armature', armature))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    root = armature.edit_bones.new('Root'); root.tail = (0, 0, 1)
    hand = armature.edit_bones.new('Armature'); hand.head = (0, 0, 1); hand.tail = (0, 0, 2); hand.parent = root
    bpy.ops.object.mode_set(mode='OBJECT')
    body = mesh('Body', rig)
    body.vertex_groups.new(name='Root').add([0, 1, 2], 1, 'REPLACE')
    body.modifiers.new('Armature', 'ARMATURE').object = rig
    body.shape_key_add(name='Basis')
    smile = body.shape_key_add(name='Smile'); smile.data[0].co.z = 1
    lid = mesh('Lid', rig)
    extras = [mesh(name, rig) for name in props]
    for frame, value in ((1, 0), (10, size)):
        rig.pose.bones['Root'].location.x = value; rig.pose.bones['Root'].keyframe_insert('location', frame=frame)
        lid.location.y = value; lid.keyframe_insert('location', frame=frame)
        smile.value = value / 10; smile.keyframe_insert('value', frame=frame)
    strip(rig, rig.animation_data.action, 'Clip')
    return dict(rig=rig, body=body, lid=lid, extras=extras)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def profile_for(rig, label, layout='SEPARATE', lightweight=False, folder=None):
    selector = bpy.context.scene.character_animation_export
    selector.rig = rig
    profile = addon.settings_for(bpy.context.scene)
    root = OUT/'Project/Assets'/(folder or label)
    (OUT/'Project/ProjectSettings').mkdir(parents=True, exist_ok=True)
    profile.output_folder = str(root)
    profile.delivery = 'DIRECT'
    profile.export_layout = layout
    profile.lightweight = lightweight
    bpy.context.view_layer.update()
    addon.refresh(profile)
    return profile, root


def read(path):
    tree, _version = parse_fbx.parse(str(path))
    table = {e.id: e.elems for e in tree.elems}
    records = {e.props[0]: e for e in table[b'Objects']}
    text = lambda e: e.props[1].split(b'\x00\x01')[0].decode()
    models = sorted(text(e) for e in records.values() if e.id == b'Model' and e.props[2] != b'LimbNode')
    nodes = {c.props[1]: c.props[2] for c in table[b'Connections'] if c.props[0] == b'OP'}
    curves = [e for e in records.values() if e.id == b'AnimationCurve']
    samples = sorted(bytes(memoryview(next(x for x in e.elems if x.id == b'KeyValueFloat').props[0])) for e in curves)
    dangling = [u for u, e in records.items() if e.id in (b'AnimationCurve', b'AnimationCurveNode') and nodes.get(u) not in records]
    return models, samples, dangling


def state():
    return ([(o.name, o.data.name if o.data else '') for o in bpy.data.objects],
            [(a.name, [s.identifier for s in a.slots]) for a in bpy.data.actions])


CLEAN = ['Armature', 'Body', 'Bottle', 'Bottle.001', 'Lid']
for layout, lightweight in (('SEPARATE', False), ('SEPARATE', True), ('COMBINED', False)):
    label = layout + ('Light' if lightweight else '')
    fresh()
    character(1, props=())
    second = character(5)
    second['extras'][0].name = 'Bottle'
    check(second['rig'].name == 'Armature.001' and second['body'].name == 'Body.001', label + ' scene has Blender suffixes')
    before = state()
    with_names = names.plan
    names.plan = lambda *args: ({}, [])
    profile, root = profile_for(second['rig'], label + 'Plain', layout, lightweight)
    addon.export_direct(bpy.context, profile)
    plain = read(next(root.glob('*.fbx')))
    names.plan = with_names
    shutil.rmtree(root)
    profile, root = profile_for(second['rig'], label, layout, lightweight)
    check(addon._name_preview(profile) == ('Exports as: Armature', 'CHECKMARK'), label + ' preview promises the exported name')
    manifest = addon.export_direct(bpy.context, profile)
    path = next(root.glob('*.fbx'))
    models, samples, dangling = read(path)
    check(plain[0] != CLEAN and models == CLEAN, f'{label} exports own names {models}')
    check(samples == plain[1] and samples, label + ' animation samples unchanged')
    check(not dangling and not plain[2], label + ' every curve stays connected')
    check(state() == before, label + ' Blender names unchanged')
    check(manifest['characterName'] == 'Armature.001', label + ' profile identity keeps the Blender name')
    rows = [row for row in manifest['clips'] if row.get('objectPaths')]
    check('Armature/Lid' in rows[0]['objectPaths'], label + ' manifest paths match the FBX')
    ids = [row['id'] for row in manifest['clips']]
    again = addon.export_direct(bpy.context, profile)
    check([row['id'] for row in again['clips']] == ids and read(path)[0] == CLEAN, label + ' re-export is stable')
    for obj in [o for o in bpy.data.objects if o.name in ('Armature', 'Body', 'Lid')]:
        bpy.data.objects.remove(obj)
    addon.export_direct(bpy.context, profile)
    check(read(path)[0] == CLEAN, label + ' names survive deleting the other character')
    original = native.fbx_data_from_scene
    digest = core.digest(path)
    check(names.verify(path, {}) is None, label + ' empty mapping needs no check')
    for fail in ('cancel', 'error', 'verify'):
        verify = names.verify
        try:
            if fail == 'cancel':
                steps = addon.export_package_steps(bpy.context, profile, direct=True)
                next(steps)
                check(native.fbx_data_from_scene is original, label + ' no hook survives a yield')
                steps.close()
            elif fail == 'error':
                def broken(scene, depsgraph, settings):
                    raise RuntimeError('broken')
                native.fbx_data_from_scene = broken
                addon.export_direct(bpy.context, profile)
            else:
                names.verify = lambda path, mapping: verify(path, {second['rig']: 'NotThere'})
                addon.export_direct(bpy.context, profile)
        except (RuntimeError, ValueError):
            pass
        else:
            check(fail == 'cancel', label + ' ' + fail + ' rejected')
        finally:
            if fail == 'error':
                check(native.fbx_data_from_scene is broken, label + ' hook removed after an error')
            native.fbx_data_from_scene = original
            names.verify = verify
        check(core.digest(path) == digest and not addon._busy, f'{label} {fail} preserves the published file')

fresh()
lone = character(3)
lone['rig'].name = 'Armature.001'
profile, root = profile_for(lone['rig'], 'Lone')
manifest = addon.export_direct(bpy.context, profile)
check(read(next(root.glob('*.fbx')))[0] == ['Armature.001', 'Body', 'Bottle', 'Bottle.001', 'Lid'], 'a lone authored suffix is kept')
check('rename the rig' in addon._name_preview(profile)[0], 'a kept suffix explains itself before export')
check(any('Armature.001' in text for text in manifest['warnings']), 'a kept rig suffix is reported')

fresh()
character(1, props=())
kept = character(2, props=())
names_plan = names.plan
names.plan = lambda *args: ({}, [])
profile, root = profile_for(kept['rig'], 'Earlier')
addon.export_direct(bpy.context, profile)
names.plan = names_plan
meta = root/core.metadata_file(profile.profile_id)
data = json.loads(meta.read_text()); data.pop('objectNames'); meta.write_text(json.dumps(data))
addon.export_direct(bpy.context, profile)
check(read(next(root.glob('*.fbx')))[0] == ['Armature', 'Body.001', 'Lid.001'], 'already published mesh and prop names are kept; the rig is corrected')

fresh()
character(1, props=())
clash = character(2, props=())
inner = link(bpy.data.objects.new('Armature', bpy.data.armatures.new('Armature')))
inner.parent = clash['rig']
profile, root = profile_for(clash['rig'], 'Clash')
manifest = addon.export_direct(bpy.context, profile)
check('rename' not in manifest['warnings'][0], 'an ambiguous name does not advise an impossible rename')
check('Armature.001' in read(next(root.glob('*.fbx')))[0] and manifest['warnings'], 'an ambiguous rig name is kept and reported')

fresh()
link(bpy.data.objects.new('Can', None))
props = OUT/'Props.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(props))
fresh()
authored = character(1, props=('Finger', 'Finger'))
rig_two = link(bpy.data.objects.new('Armature.001', authored['rig'].data)); rig_two.animation_data_create()
library = OUT/'Library.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(library))
for model, expected in (('Armature', 'Armature'), ('Armature.001', 'Armature.001')):
    fresh()
    character(1, props=('Finger', 'Finger'))
    with bpy.data.libraries.load(str(library), link=True) as (source, target):
        target.objects = [n for n in source.objects if n == model] if model == 'Armature.001' else list(source.objects)
    overrides = {}
    for obj in [o for o in target.objects if o.name != 'Armature.001' or model == 'Armature.001']:
        local = obj.override_create(remap_local_usages=False)
        overrides[obj.name] = local
        link(local)
    rig = overrides[model]
    included = list(overrides.values())
    mapping, _warnings = names.plan(included, rig, bpy.data.objects, {})
    check({o.override_library.reference.name: names.exported(o, mapping) for o in included} == {n: n for n in overrides},
          f'library overrides export their model names ({expected})')
    check(names.display_name(rig) == f'Library ({rig.name})', 'an override is labelled by its model file')
    selector = bpy.context.scene.character_animation_export
    bpy.context.view_layer.update()
    check(bpy.ops.cae.choose_rig(rig_uid=str(rig.session_uid)) == {'FINISHED'} and selector.rig == rig, 'the character menu selects that rig')
    check(addon.settings_for(bpy.context.scene).combined_name.endswith('Library_Animations'), 'default file name uses the character')
    if model == 'Armature.001':
        check('the name in its model file' in addon._name_preview(addon.settings_for(bpy.context.scene))[0], 'an authored suffix is explained')
    linked = [o for o in bpy.data.objects if o.library]
    mapping, _warnings = names.plan(linked, linked[0], bpy.data.objects, {})
    check(all(names.exported(o, mapping) == o.name and o in mapping for o in linked), 'linked objects export their model names')
    link(bpy.data.objects.new('Can', None))
    with bpy.data.libraries.load(str(props), link=True) as (source, target):
        target.objects = ['Can']
    can = link(target.objects[0].override_create(remap_local_usages=False))
    everything = included + [can]
    published = dict(characterName=rig.name, clips=[dict(objectPaths=[f'{rig.name}/{o.name}' for o in everything])])
    mapping, _warnings = names.plan(everything, rig, bpy.data.objects, published)
    check(model != 'Armature' or all(o.name != o.override_library.reference.name for o in included), 'the scene gave the overrides suffixes')
    check(all(names.exported(o, mapping) == o.override_library.reference.name for o in included),
          'model-file names win over published suffixes')
    check(can.name == 'Can.001' and names.exported(can, mapping) == 'Can.001', 'a published prop from another library keeps its name')

print('OBJECT_NAMES_TEST_REPORT', json.dumps(dict(blender=bpy.app.version_string, passed=len(checks), output=str(OUT))))
