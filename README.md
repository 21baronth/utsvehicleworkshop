# UTS Vehicle Workshop

Build independent vehicle mods for UNDER the SAND using a dedicated class and VW ID. Includes the browser editor and Windows desktop v0.3.2. Experimental. Test on a backup save.

## Version 0.3.2

Re-export your project to restore visible damage on custom windshields. The exporter maps the original crack texture across the fitted glass, even on models without UVs. Keep the same VW ID and shortcut.

## Version 0.3.1

New exports attach all four tires to their rims and the rims to the vehicle so they stay mounted across saves. Rebuild older PAKs with the same VW ID and shortcut. Back up your save and test with a newly spawned vehicle. This update does not repair loose wheels already recorded in a save.

## Browser

[Open Vehicle Workshop](https://21baronth.github.io/utsvehicleworkshop/)

Serve the dist directory over HTTPS or run `python -m http.server 8080 --directory dist` and open http://localhost:8080. The first preview loads Pyodide 0.29.4 from jsDelivr. Game archives are processed in the browser. The web project format embeds your custom meshes and texture but excludes game PAKs.

## Desktop

Run desktop/Launch.cmd on Windows with Python 3.14 and Tk. Install Pillow for optional textures. [Download the desktop ZIP](dist/UTS_Vehicle_Workshop_0.3.2.zip). See [detailed instructions](desktop/README.txt).

## Build inputs

Select the game's original `UnderTheSandREDUX/Content/Paks/UnderTheSandREDUX-WindowsNoEditor.pak`. The editor reads the stock Hamster directly. No external vehicle mod is needed. No game files are bundled.

Import an OBJ into **Body**. Choose **Replace whole part** to replace all body geometry or **Replace paint** to retain stock trim. Doors, hood, hatch and windshield are separate interactive parts. Unchanged parts keep their stock meshes. Adjust scale, orientation, sockets, extra collision boxes and tuning. Stock convex collision remains in place. Older projects retain meshes and tuning but reset sockets and boxes to the new base.

**Clean game** is the default. For installed builds include all active patches in the web editor. The output overrides BP_Hero, Vehicle_DemoBase and _ITEM_Windshield_parent. Rebuild in installation order if the mod stack changes.

Select parts individually. Apply transforms before exporting triangulated OBJ, GLB or binary FBX. Choose a unique ID and shortcut, save your project, then export. Copy the generated PAK beside your game archives with the game closed. Press Ctrl + F7 on foot by default. Gameplay and save persistence require testing.
