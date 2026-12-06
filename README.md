# Character Animation Export

**Folder → Combined FBX → Check clips → Export.**

Export Blender character animations into Unity, including facial and animated prop motion. NLA strips supply the clip ranges automatically.

## Install

Download and extract the [**0.4.4 bundle**](https://github.com/Uncleared/character-animation-export/releases/download/v0.4.4/CharacterAnimationExport-Prototype-0.4.4.zip).

- **Blender:** Preferences → Add-ons → Install from Disk. Install the inner **CharacterAnimationExport-0.4.4.zip** and enable it.
- **Unity:** Assets → Import Package → Custom Package. Install **CharacterAnimationExport-Unity-0.4.4.unitypackage**.

**Already on 0.4.1 or later?** Only update the Blender add-on for this fix. The Unity importer is unchanged.

**Upgrading from 0.3 or older? Update both packages together.** Combined and Lightweight are supported on Blender 5.0 and 5.2.

0.4.4 keeps face and body names from the character's model file after earlier exports. 0.4.3 exports several characters from one scene under their own names. 0.4.2 lets separate clips return to earlier names. 0.4.1 fixed repeated animation processing after unrelated prefab/scene saves; a startup check after opening Unity or recompiling scripts is still normal.

## Export one combined FBX

1. In Blender’s 3D View, press **N → Animation Export**.
2. Pick your **Folder** inside the Unity project’s **Assets** folder.
3. Choose **Combined FBX**, set **File Name** once, check the clips, and press **Export**.

![Combined FBX controls in Blender](docs/images/blender-combined.png)

Save the blend to remember your choices. After that, just press **Export**. Add, move or resize NLA strips normally; no manual start/end ranges or Unity clip cutting. Body, facial animation and props share one FBX with geometry included once.

Unchecking or removing a clip asks once before removing it from the combined FBX. Surviving clips keep their references and events; rechecking the same clip restores its saved events/settings. Deliberately removed clips need their game references updated.

To use an alternate take **without changing a published clip’s identity**, uncheck the alternate, open **Settings**, and use the original clip’s **link button → Replace Source**. Renaming a source strip also keeps its published identity.

Changing layout or File Name creates separate outputs; update game references when switching.

## Several characters in one scene

Blender can't give two objects the same name, so extra characters become **Armature.001**, **Armature.002** and so on. Unity finds bones, faces and props by name, and needs each rig to be called **Armature**. The exporter (0.4.3 or later) corrects this in the FBX automatically. **Don't rename anything by hand**; names in your blend never change.

1. Pick the character in the menu at the top of the panel, such as **Hero (Armature.001)**.
2. Check the line below it: **Exports as: Armature**.
3. Export as usual, then repeat for the next character. Each one remembers its own folder, clips and settings.

Meshes and props follow the same rules, so **Body.001** becomes **Body**.

| Object | Name in the FBX |
| --- | --- |
| Library override or linked object | Its name in the model file |
| Appended or copied object, such as **Armature.001** | **Armature**, if an object outside this character's export is called **Armature** |
| Rig really named **Armature.001** in its model | Kept, because the Unity model uses that name |
| Numbered mesh or prop you already exported | Kept, so existing Unity references still work |
| Two objects in one export that would share a name | Kept |

If the panel says **Kept**, it gives the reason. When no other **Armature** is in the file and Unity expects that name, rename the rig in Blender.

Appending a model whose rig is really named **Armature.001** looks the same as a Blender rename. Link or override that model instead, so the exporter can read its real name.

**Already exported a rig as Armature.001?** If **Exports as** now shows **Armature**, re-exporting changes the paths in that FBX. Events and clip references stay; check custom masks and props in Unity afterwards.

## Changing a separate clip's name

A new name creates a new FBX, and the old file stays so existing game references keep working. Going back to one of the clip's earlier names reconnects it to that file automatically. If the name last belonged to a different animation, **Export** asks first, because references and events on that file will apply to the new animation. **Settings → Export Name** shows what will happen before you export.

## Smaller separate FBXs

Choose **Separate FBXs → Lightweight → Export**. To convert existing separate exports, keep the same **Folder**. Events and clip references stay attached. Uncheck **Lightweight** and export to restore full geometry.

Lightweight keeps body, facial and prop animation with small mesh carriers. **Use the full character prefab for rendering and preview**; drag it into Unity’s preview or the event editor’s **Preview Model**. Keep display-model assets separate from animation exports.

Only checked clips update. Unchecked files stay as they are; a brief hint identifies remaining Full or Lightweight files. Combined export still includes geometry once.

Measured on 200 generated character clips: **1.58 GB → 0.80 GB (49.1% smaller)**. [Size comparison](docs/BENCHMARKS.md).

## Unity setup, once per character

Select the export folder → **Assets → Animation Import Settings**. Choose **Generic**, or **Humanoid** and its matching **Source Avatar**.

Future exports import automatically with **Bake Rotation/Y/XZ**, **full prop masks**, **Original Facing** and **Original XZ Origin** enabled by default. Native custom masks and per-clip overrides are preserved. Use the imported clips in your existing animation system.

**Animation Import Settings** also defaults to **Optimal** compression with **0.01 Rotation Error**, **0.01 Position Error** and **0.5 Scale Error**. **Loop Idle Clips** enables Loop Time for Idle names, ignoring case (including `StandingIdle` and `Idle.001`). Use **Clip Overrides → Override Loop / Loop Time** for exceptions such as a one-shot `IdleToSit`. Turning either automation off keeps its current values and allows native Unity editing. Loop Pose stays as authored.

Compression uses Unity's native compressor and can change interpolation between baked frames. Choose **Off** when you need uncompressed curves.

**Upgrading from 0.3:** existing folders also receive these compression and Idle-loop defaults on installation. Differing settings cause a reimport and replace native compression/Idle-loop choices. Disable **Set Compression** or **Loop Idle Clips** before making native edits you want to keep.

## Events

Continue using Unity’s native **FBX → Animations → Events**. Updates preserve event seconds and payloads. Shortening past an event warns and retains its previous data for correction. Moving a whole strip does not shift its local event times; retiming the gesture itself may require reviewing its cues.

The optional **AnimationEventEditor-0.4.4.unitypackage** provides **Tools → Animation Event Editor**, independently of this exporter. Its preview supports pan, orbit, zoom and frame stepping, and remembers your chosen prefab when switching clips. [Preview controls](docs/EVENTS.md).

## When experimenting

- **Save As:** use **Keep Existing Outputs** to continue, or **New Character Export** for a different character. These buttons appear when needed.
- **Layered tracks:** overlaps are baked as authored and reported; mute an alternate track if you do not want it included. Push Down or unlink an active rig action before NLA export.
- **Props outside the rig:** choose their collection under **Settings → Objects and Props**.
- **Handing files over:** copy the whole output folder. Its automatic support data stays beside the FBX; there is no JSON workflow to manage.
- **Moving the export folder:** move the whole folder in Unity's Project window, then choose its new location in Blender. This preserves references and events. Choosing an empty folder in Blender creates new assets; existing game references keep using the old files.
- **Cancel or export failure:** previous files and Unity metadata are preserved.

[Verification and limits](docs/VALIDATION.md) · [Maintenance](docs/MAINTAINING.md) · [Changelog](CHANGELOG.md) · [Report a bug](https://github.com/Uncleared/character-animation-export/issues/new/choose)

Existing 0.1 libraries remain under **Tools → Legacy → Character Animation Library**. [Legacy guide](docs/LEGACY-0.1.md).

The screenshot uses the supplied generated example. Both Unity tools are Editor-only. No open-source license has been selected.
