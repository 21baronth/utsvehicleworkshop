UTS VEHICLE WORKSHOP 0.3.2   |   Windows   |   Experimental

START
Extract the ZIP and run Launch.cmd. Tested with Python 3.14 and Tk. PNG/JPG texture support uses Pillow (python -m pip install -U Pillow). Select UnderTheSandREDUX/Content/Paks/UnderTheSandREDUX-WindowsNoEditor.pak at startup. Only the original Steam game archive is required. No game assets are included.

UPGRADING TO 0.3.2
Re-export your project to restore visible damage on custom windshields. The exporter maps the original crack texture across the fitted glass, even on models without UVs. Keep the same VW ID and shortcut.

UPGRADING TO 0.3.1
New exports attach all four tires to their rims and the rims to the vehicle so they stay mounted across saves. Rebuild older PAKs with the same VW ID and shortcut. Back up your save and test with a newly spawned vehicle. This update does not repair loose wheels already recorded in a save.

FIRST BUILD
1. The stock Hamster supplies the four-door layout, interaction logic, suspension and collision. Opening an older project resets sockets and extra boxes. Check the fit and save a new copy.
2. Parts lets you start with any existing shell, export a reference OBJ or import your own model. Select each of the eight parts separately. Doors, hood, hatch and windshield use local pivot coordinates and the donor's interaction logic. Exclude separate panels, wheels and service items from the body. Each import fits independently to its reference bounds. Correct the orientation, scale and offsets and press Apply part before switching parts. Whole-part mode discards original details on that part. The paint mode retains non-paint sections. Parts with no paint section default to whole-part mode.
3. Drag to orbit. Scroll to zoom. In Sockets or Boxes right-drag a marker in the view plane. Use the numeric fields for precise placement, then click Move socket or Update box. Dimensions are full extents in cm. The boxes are body collision only. Original convex hulls and component collision remain. Driver and engine mounting points can be moved. The program retains the standard engine attachment rules and factory engine. It does not implement a custom engine whitelist.
4. Tune adjusts wheelbase, track, height, drive layout, springs, damping, travel, brakes, steering, gear torque, gear speed thresholds and mass override. Mechanical changes may be superseded by game scripts or other mods. Check wheel clearance, seating, doors and panel fit in game.
5. Build generates an independent class, vehicle tag, door items, meshes and materials. Keep the permanent VW ID unchanged when revising a project. Generate a fresh ID for a different vehicle. Save project records local source paths and settings. Keep the original mesh files and texture accessible.
6. Export outside Paks. Close the game, back up saves, then copy the generated _P.pak to UnderTheSandREDUX/Content/Paks. On foot in an open area, press Ctrl plus the selected function key (F7 by default). The shortcut skips spawning if an instance of that class exists. No automatic world spawn or trader registration is added.
7. Test on a disposable save. Check startup, original vehicles, spawn, steering, lights, attachment and removal, driving and saving/reloading. Avoid removing a package referenced by an active save. Restore a pre-test save when uninstalling.

PROFILES
Installed mods is for this PC. It layers the spawn and windshield edits over recognized uncompressed v8 patch PAKs in numeric priority order. Keep the same mod stack. Each new Workshop export needs a different key and must be built after the prior exports are installed. To update a lower layer, move that package and later Workshop packages outside Paks and rebuild in order. Duplicate Workshop IDs and reserved Workshop keys are checked in this profile only. Other mods can bind the same key.
Clean game builds directly from stock and ignores all installed mods. Use it for an unmodified game. Neither profile replaces any existing car class, but both override BP_Hero, Vehicle_DemoBase and _ITEM_Windshield_parent. Independently built patches touching those Blueprints can conflict. Rebuild after changing the game or mods. UTTAF compatibility is based on the installed packages, not a guarantee of compatibility with future releases.

IMPORT
Use triangulated static models with baked transforms. Up to 100,000 triangles per part, preferably much fewer for interactive preview. OBJ supports negative indices and UVs. GLB 2.0 supports embedded dense triangle geometry and node transforms. Binary FBX reads baked mesh geometry and common polygon UV arrays, ignoring scene hierarchy and material assignments. No rigging, animations, sparse accessors or compressed GLB geometry. Separate combined models in a modeling tool before import.
For OBJ usemtl or GLB material names, use paint, glass, headlight, indicator, reverse or brake where supported. Use lighting materials only on the body. A single external PNG or JPEG can be shared by all UV-mapped imported parts. Embedded textures and MTL files are ignored. The preview approximates texture colors per triangle. The export encodes the UV texture as a separate DXT1 atlas with mipmaps. Windshield retains the template material. Preview axes, panel offsets and markers are alignment aids, not a game physics simulation.

VERIFICATION
The archive writer reopens the PAK, checks its index, payloads, class tag, vehicle asset imports, mesh decoding and spawn reference. Actual spawn, save persistence, game handling and compatibility still require gameplay tests.
